from datetime import date, datetime
from json import dumps
from uuid import uuid4

from anyio import from_thread

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset, AuditEvent
from ..schemas import ExcelImportCommit
from ..security import require_roles
from ..services.directory_match import ASSIGNEE_FIELDS, match_assignees
from .users import list_microsoft_365_users
from ..services.asset_ids import next_asset_code, reserve_asset_code
from ..services.excel_import import fetch_sharepoint_workbook, preview_workbook, read_asset_rows

router = APIRouter(prefix="/api/admin/imports", tags=["Excel import"])


def audit_import(db: Session, actor: str, action: str, asset: Asset, before: dict | None, after: dict | None) -> None:
    db.add(AuditEvent(
        id=str(uuid4()),
        actor_email=actor,
        action=action,
        entity_type="asset",
        entity_id=asset.id,
        before_json=dumps(before, default=str) if before is not None else None,
        after_json=dumps(after, default=str) if after is not None else None,
    ))


def asset_snapshot(asset: Asset) -> dict:
    fields = (
        "asset_code", "name", "category", "sub_category", "make", "model",
        "serial_number", "desktop_name", "operating_system", "encryption",
        "specification", "status", "purchase_date", "warranty_expiry",
        "vendor_name", "location", "department", "assigned_employee_name",
        "assigned_employee_id", "assigned_employee_email", "notes",
        "source_key", "source_fingerprint",
    )
    return {field: getattr(asset, field) for field in fields}


def directory_people() -> list[dict]:
    return from_thread.run(list_microsoft_365_users, False, {})


@router.get("/excel/preview")
def excel_import_preview(
    _user: dict[str, str] = Depends(require_roles("admin")),
):
    try:
        workbook_bytes = fetch_sharepoint_workbook()
        return preview_workbook(workbook_bytes)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"SharePoint workbook preview failed: {exc}") from exc


@router.get("/excel/reconciliation")
def excel_reconciliation(
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles("admin")),
):
    """Compare SharePoint workbook rows with imported source records without changing either."""
    try:
        workbook_bytes = fetch_sharepoint_workbook()
        preview = preview_workbook(workbook_bytes)
        rows, digest = read_asset_rows(workbook_bytes)
        valid_rows = [row for row in rows if "unsupported_category" not in row]
        source_keys = {row["source_key"] for row in valid_rows}
        fields = (
            "category", "status", "make", "model", "serial_number", "desktop_name",
            "operating_system", "encryption", "specification", "assigned_employee_name",
            "assigned_employee_id", "assigned_employee_email", "location", "department",
            "vendor_name", "purchase_date", "warranty_expiry", "notes",
        )
        unmatched = match_assignees(valid_rows, directory_people())
        new_rows = []
        changed_rows = []
        unchanged = 0
        for row in valid_rows:
            existing = db.scalar(select(Asset).where(Asset.source_key == row["source_key"]))
            if existing is None:
                new_rows.append({
                    "row_number": row["row_number"],
                    "source_key": row["source_key"],
                    "category": row["category"],
                    "make": row["make"],
                    "model": row["model"],
                    "serial_number": row["serial_number"],
                    "status": row["status"],
                    "reason": "No imported source record matches this workbook row.",
                })
                continue
            differences = {}
            for field in fields:
                if row.get("unmatched_assignee") and field in ASSIGNEE_FIELDS:
                    continue
                source_value = row.get(field)
                current_value = getattr(existing, field)
                if isinstance(source_value, (date, datetime)):
                    source_value = source_value.isoformat()
                if isinstance(current_value, (date, datetime)):
                    current_value = current_value.isoformat()
                if source_value != current_value:
                    differences[field] = {"workbook": source_value, "portal": current_value}
            if differences:
                changed_rows.append({
                    "row_number": row["row_number"],
                    "asset_code": existing.asset_code,
                    "source_key": row["source_key"],
                    "differences": differences,
                })
            else:
                unchanged += 1

        existing_source_assets = db.scalars(
            select(Asset).where(Asset.source_key.is_not(None))
        ).all()
        absent_from_workbook = [
            {"asset_code": asset.asset_code, "source_key": asset.source_key}
            for asset in existing_source_assets if asset.source_key not in source_keys
        ]
        return {
            "workbook_sha256": digest,
            "workbook_rows": len(valid_rows),
            "new_rows": new_rows,
            "changed_rows": changed_rows,
            "unchanged_rows": unchanged,
            "portal_source_rows_absent_from_workbook": absent_from_workbook,
            "unsupported_category_rows": preview["unsupported_category_rows"],
            "missing_required_serial_rows": preview["missing_required_serial_rows"],
            "duplicate_serial_groups": preview["duplicate_serial_groups"],
            "unmatched_assignee_rows": unmatched,
            "read_only": True,
            "changes_committed": False,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Excel reconciliation failed: {exc}") from exc


@router.post("/excel/commit")
def excel_import_commit(
    payload: ExcelImportCommit,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("admin")),
):
    try:
        workbook_bytes = fetch_sharepoint_workbook()
        preview = preview_workbook(workbook_bytes)
        if preview["workbook_sha256"] != payload.expected_workbook_sha256:
            raise HTTPException(status_code=409, detail="The SharePoint workbook changed after preview. Run preview again.")
        if preview["asset_rows"] != payload.expected_asset_rows:
            raise HTTPException(status_code=409, detail="The workbook asset row count changed after preview. Run preview again.")

        # User-approved import policy: retain source rows with missing or duplicate
        # manufacturer serials, but never silently drop them. They remain visible in
        # reconciliation alerts after import. Unsupported categories are still blocked.
        missing_serial_rows = preview["missing_required_serial_rows"]
        duplicate_groups = preview["duplicate_serial_groups"]
        unsupported_rows = preview["unsupported_category_rows"]
        if unsupported_rows:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Import blocked because source categories are not mapped: "
                    + ", ".join(str(item["row_number"]) for item in unsupported_rows)
                    + ". Map these categories before importing; no records were changed."
                ),
            )
        import_warnings = {
            "missing_required_serial_rows": missing_serial_rows,
            "duplicate_serial_groups": duplicate_groups,
            "warning_count": len(missing_serial_rows) + sum(len(group["row_numbers"]) for group in duplicate_groups),
        }

        rows, digest = read_asset_rows(workbook_bytes)
        valid_rows = [row for row in rows if "unsupported_category" not in row]
        unmatched = match_assignees(valid_rows, directory_people())
        import_warnings["unmatched_assignee_rows"] = unmatched
        import_warnings["warning_count"] += len(unmatched)
        created = updated = unchanged = 0

        for row in valid_rows:
            source_key = row["source_key"]
            existing = db.scalar(select(Asset).where(Asset.source_key == source_key))
            if existing is not None and existing.category.strip().lower() != row["category"].strip().lower():
                raise HTTPException(
                    status_code=409,
                    detail=f"Excel category changed for existing Asset ID {existing.asset_code}. Resolve this category change before importing.",
                )
            if existing is not None and existing.source_fingerprint == row["source_fingerprint"]:
                unchanged += 1
                continue

            values = {key: value for key, value in row.items() if key not in ("row_number", "unmatched_assignee", "asset_code")}
            if row.get("unmatched_assignee"):
                # Never assign to someone outside the directory, or clear a current assignment.
                for field in ASSIGNEE_FIELDS:
                    values.pop(field, None)
            if existing is not None:
                before = asset_snapshot(existing)
                for field, value in values.items():
                    if field != "source_key":
                        setattr(existing, field, value)
                audit_import(db, user["email"], "asset.excel_source_updated", existing, before, asset_snapshot(existing))
                employee_fields = ("assigned_employee_name", "assigned_employee_id", "assigned_employee_email", "department")
                employee_before = {key: before.get(key) for key in employee_fields}
                employee_after = {key: getattr(existing, key) for key in employee_fields}
                if employee_before != employee_after and (any(employee_before.values()) or any(employee_after.values())):
                    db.add(AuditEvent(id=str(uuid4()), actor_email=user["email"], action="employee.excel_source_updated", entity_type="employee", entity_id=existing.id, before_json=dumps(employee_before, default=str), after_json=dumps(employee_after, default=str)))
                updated += 1
            else:
                asset_code = row.get("asset_code")
                if asset_code:
                    reserve_asset_code(db, asset_code)
                else:
                    asset_code = next_asset_code(db, row["category"])
                asset = Asset(
                    id=str(uuid4()),
                    asset_code=asset_code,
                    **values,
                )
                db.add(asset)
                audit_import(db, user["email"], "asset.excel_source_created", asset, None, asset_snapshot(asset))
                if any((asset.assigned_employee_name, asset.assigned_employee_id, asset.assigned_employee_email)):
                    employee_after = {key: getattr(asset, key) for key in ("assigned_employee_name", "assigned_employee_id", "assigned_employee_email", "department")}
                    db.add(AuditEvent(id=str(uuid4()), actor_email=user["email"], action="employee.excel_source_created", entity_type="employee", entity_id=asset.id, before_json=None, after_json=dumps(employee_after, default=str)))
                created += 1

        import_event_id = str(uuid4())
        db.add(AuditEvent(
            id=import_event_id,
            actor_email=user["email"],
            action="excel.import_completed",
            entity_type="excel_import",
            entity_id=import_event_id,
            before_json=None,
            after_json=dumps({
                "workbook_sha256": digest,
                "asset_rows": len(valid_rows),
                "created": created,
                "updated": updated,
                "unchanged": unchanged,
                "unsupported_category_rows": len(rows) - len(valid_rows),
                "reconciliation_warnings": import_warnings,
            }),
        ))
        db.commit()
        return {
            "status": "completed",
            "workbook_sha256": digest,
            "asset_rows": len(valid_rows),
            "created": created,
            "updated": updated,
            "unchanged": unchanged,
            "unsupported_category_rows": len(rows) - len(valid_rows),
            "reconciliation_warnings": import_warnings,
            "existing_assets_deleted": 0,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=f"Excel import failed; no changes were committed: {exc}") from exc
