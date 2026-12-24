from datetime import datetime, timezone
from json import dumps
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset, Assignment, AuditEvent, IODeviceAssignment
from ..schemas import AssetCreate, AssetRead, AssetUpdate, AssignmentCreate
from ..security import READ_ROLES, require_roles
from ..services.asset_ids import next_asset_code

router = APIRouter(prefix="/api/assets", tags=["assets"])


def snapshot(asset: Asset) -> dict:
    fields = (
        "asset_code", "name", "category", "sub_category", "make", "model",
        "serial_number", "desktop_name", "operating_system", "encryption", "specification", "status",
        "purchase_date", "warranty_expiry", "purchase_cost", "vendor_name",
        "location", "department", "assigned_employee_name",
        "assigned_employee_id", "assigned_employee_email", "notes",
    )
    return {field: getattr(asset, field) for field in fields}


def write_audit(db: Session, actor: str, action: str, asset: Asset, before: dict | None, after: dict | None) -> None:
    db.add(AuditEvent(
        id=str(uuid4()),
        actor_email=actor,
        action=action,
        entity_type="asset",
        entity_id=asset.id,
        before_json=dumps(before, default=str) if before is not None else None,
        after_json=dumps(after, default=str) if after is not None else None,
    ))


def employee_snapshot(asset: Asset) -> dict | None:
    if not any((asset.assigned_employee_name, asset.assigned_employee_id, asset.assigned_employee_email)):
        return None
    return {
        "employee_name": asset.assigned_employee_name,
        "employee_id": asset.assigned_employee_id,
        "employee_email": asset.assigned_employee_email,
        "department": asset.department,
        "asset_code": asset.asset_code,
    }


def write_employee_audit(db: Session, actor: str, action: str, asset: Asset, before: dict | None, after: dict | None) -> None:
    if before == after:
        return
    db.add(AuditEvent(
        id=str(uuid4()),
        actor_email=actor,
        action=action,
        entity_type="employee",
        entity_id=asset.id,
        before_json=dumps(before, default=str) if before is not None else None,
        after_json=dumps(after, default=str) if after is not None else None,
    ))


@router.get("", response_model=list[AssetRead])
def list_assets(
    category: str | None = None,
    asset_status: str | None = Query(default=None, alias="status"),
    search: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    query = select(Asset)
    if category:
        category_key = category.strip().lower()
        if category_key == "tabs":
            query = query.where(func.lower(Asset.category).in_(["tablet", "tabs"]))
        elif category_key == "printers":
            query = query.where(or_(
                func.lower(Asset.category).in_(["printer/scanner", "printer", "printers", "scanner"]),
                func.lower(Asset.sub_category).like("%printer%"),
            ))
        else:
            query = query.where(func.lower(Asset.category) == category_key)
    if asset_status:
        status_key = asset_status.strip().lower()
        status_aliases = {
            "active": ("active", "assigned", "in use", "in_use"),
            "stock": ("stock", "available"),
            "backup stock": ("backup stock", "backup_stock"),
            "fresh stock": ("fresh stock", "fresh_stock", "new stock", "new_stock"),
            "repair": ("repair", "under repair", "under_repair", "maintenance"),
            "scrap": ("scrap", "scrapped", "retired"),
        }
        query = query.where(func.lower(func.trim(Asset.status)).in_(status_aliases.get(status_key, (status_key,))))
    if search:
        term = f"%{search.strip()}%"
        query = query.where(or_(
            Asset.asset_code.ilike(term),
            Asset.name.ilike(term),
            Asset.serial_number.ilike(term),
            Asset.desktop_name.ilike(term),
            Asset.make.ilike(term),
            Asset.model.ilike(term),
            Asset.assigned_employee_name.ilike(term),
        ))
    return list(db.scalars(query.order_by(Asset.asset_code).offset(offset).limit(limit)).all())


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(
    asset_id: str,
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    return asset


@router.get("/{asset_id}/assignments")
def list_asset_assignments(
    asset_id: str,
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    """Return the complete retained assignment, return and surrender history for one asset."""
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    rows = db.scalars(
        select(Assignment)
        .where(Assignment.asset_id == asset_id)
        .order_by(Assignment.assigned_at.desc())
    ).all()
    return [{
        "id": row.id,
        "asset_id": row.asset_id,
        "asset_code": asset.asset_code,
        "employee_name": row.employee_name,
        "employee_id": row.employee_id,
        "employee_email": row.employee_email,
        "department": row.department,
        "assigned_at": row.assigned_at,
        "returned_at": row.returned_at,
        "status": row.status,
        "assigned_by": row.assigned_by,
        "returned_by": row.returned_by,
        "notes": row.notes,
    } for row in rows]


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    user: dict[str, str] = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if payload.asset_code:
        raise HTTPException(status_code=422, detail="Asset IDs are generated automatically and cannot be supplied.")
    try:
        asset_code = next_asset_code(db, payload.category)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    asset = Asset(
        id=str(uuid4()),
        asset_code=asset_code,
        **payload.model_dump(exclude={"asset_code"}),
    )
    db.add(asset)
    write_audit(db, user["email"], "asset.created", asset, None, snapshot(asset))
    db.commit()
    db.refresh(asset)
    return asset


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    user: dict[str, str] = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    changes = payload.model_dump(exclude_unset=True)
    if "serial_number" in changes and asset.category.strip().lower() in ("laptop", "desktop", "phone") and not (changes["serial_number"] or "").strip():
        raise HTTPException(status_code=422, detail="A manufacturer serial number is required for this asset category.")
    before = snapshot(asset)
    employee_before = employee_snapshot(asset)
    for field, value in changes.items():
        setattr(asset, field, value)
    after = snapshot(asset)
    if before != after:
        write_audit(db, user["email"], "asset.updated", asset, before, after)
    write_employee_audit(db, user["email"], "employee.details_updated", asset, employee_before, employee_snapshot(asset))
    db.commit()
    db.refresh(asset)
    return asset


def utc_now():
    return datetime.now(timezone.utc)


@router.post("/{asset_id}/assign", status_code=status.HTTP_201_CREATED)
def assign_asset(
    asset_id: str,
    payload: AssignmentCreate,
    user: dict[str, str] = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    active = db.scalar(select(Assignment).where(
        Assignment.asset_id == asset_id,
        Assignment.status == "active",
    ))
    if active:
        raise HTTPException(status_code=409, detail="This asset already has an active assignment.")

    linked_io_assignments = db.scalars(select(IODeviceAssignment).where(
        IODeviceAssignment.major_asset_id == asset_id,
        IODeviceAssignment.status == "active",
    )).all()
    for io_assignment in linked_io_assignments:
        if io_assignment.employee_email and payload.employee_email:
            if io_assignment.employee_email.strip().lower() != payload.employee_email.strip().lower():
                raise HTTPException(status_code=409, detail="The major asset employee must match its linked I/O device assignments.")
        if io_assignment.employee_name.strip().casefold() != payload.employee_name.strip().casefold():
            raise HTTPException(status_code=409, detail="The major asset employee must match its linked I/O device assignments.")

    before = snapshot(asset)
    assignment = Assignment(
        id=str(uuid4()),
        asset_id=asset_id,
        employee_name=payload.employee_name,
        employee_id=payload.employee_id,
        employee_email=payload.employee_email,
        department=payload.department,
        assigned_by=user["email"],
        notes=payload.notes,
        status="active",
    )
    asset.assigned_employee_name = payload.employee_name
    asset.assigned_employee_id = payload.employee_id
    asset.assigned_employee_email = payload.employee_email
    asset.department = payload.department or asset.department
    asset.status = "active"
    db.add(assignment)
    write_audit(db, user["email"], "asset.assigned", asset, before, snapshot(asset))
    write_employee_audit(db, user["email"], "employee.asset_assigned", asset, None, employee_snapshot(asset))
    db.commit()
    return {"assignment_id": assignment.id, "asset_code": asset.asset_code, "status": "assigned"}


def close_assignment(
    asset_id: str,
    outcome: str,
    user: dict[str, str],
    db: Session,
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    assignment = db.scalar(select(Assignment).where(
        Assignment.asset_id == asset_id,
        Assignment.status == "active",
    ).order_by(Assignment.assigned_at.desc()))
    if assignment is None:
        raise HTTPException(status_code=409, detail="This asset has no active assignment.")

    before = snapshot(asset)
    assignment.status = outcome
    assignment.returned_at = utc_now()
    assignment.returned_by = user["email"]
    asset.assigned_employee_name = None
    asset.assigned_employee_id = None
    asset.assigned_employee_email = None
    asset.status = "stock"
    write_audit(db, user["email"], f"asset.{outcome}", asset, before, snapshot(asset))
    write_employee_audit(db, user["email"], f"employee.asset_{outcome}", asset, employee_snapshot(asset), None)
    db.commit()
    return {"asset_code": asset.asset_code, "status": outcome}


@router.post("/{asset_id}/return")
def return_asset(
    asset_id: str,
    user: dict[str, str] = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return close_assignment(asset_id, "returned", user, db)


@router.post("/{asset_id}/surrender")
def surrender_asset(
    asset_id: str,
    user: dict[str, str] = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return close_assignment(asset_id, "surrendered", user, db)
