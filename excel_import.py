from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
import json
import logging
import os
import re
from typing import Any

import httpx
import jwt
from azure.identity import DefaultAzureCredential, ManagedIdentityCredential
from openpyxl import load_workbook

from ..config import get_settings


HEADER_MAP = {
    "device type": "category",
    "status": "status",
    "make": "make",
    "model": "model",
    "configuration": "specification",
    "serial number": "serial_number",
    "operating system": "operating_system",
    "encryption": "encryption",
    "device name": "device_name",
    "user": "assigned_employee_name",
    "user id": "assigned_employee_id",
    "site location": "location",
    "team/ designation": "department",
    "user email": "assigned_employee_email",
    "vendor name": "vendor_name",
    "purchased": "purchase_date",
    "expires": "warranty_expiry",
    "description": "notes",
    "asset id": "asset_code",
    "specification": "specification",
    "desktop name": "device_name",
    "physical location": "location",
    "team": "department",
    "purchase date": "purchase_date",
    "expiry date": "warranty_expiry",
}

LEGACY_ASSIGNMENT_HEADERS = ("1st assigned", "2nd assigned", "3rd assigned")
REDACTED_VALUE = "[REDACTED: possible credentials removed]"
CREDENTIAL_MARKERS = re.compile(
    r"(?i)\b(?:password|passw[o0]?r?d|passwd|pwd|passcode|pass|"
    r"recovery\s+(?:answer|code|key)|account\s+(?:login|password|info|credentials?)|"
    r"login\s+(?:pass(?:word)?|credential)|access\s+token|api\s+key|secret)\b"
)

logger = logging.getLogger(__name__)

SUPPORTED_CATEGORIES = {
    "laptop": "Laptop",
    "desktop": "Desktop",
    "tablet": "Tablet",
    "tabs": "Tablet",
    "printer": "Printer",
    "printers": "Printer",
    "printer/scanner": "Printer",
    "phone": "Phone",
}


def fetch_sharepoint_workbook() -> bytes:
    settings = get_settings()
    if not settings.sharepoint_drive_id or not settings.sharepoint_item_id:
        raise RuntimeError("SharePoint drive and workbook item IDs are not configured.")

    # Match the employee-directory endpoint: in Azure App Service, always use
    # the configured system-assigned managed identity, not an alternate credential.
    if os.getenv("WEBSITE_INSTANCE_ID"):
        credential = ManagedIdentityCredential(
            client_id=settings.azure_managed_identity_client_id or None
        )
    else:
        credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)

    try:
        token = credential.get_token("https://graph.microsoft.com/.default")
        claims = jwt.decode(
            token.token,
            options={"verify_signature": False, "verify_aud": False, "verify_exp": False},
        )
        logger.info(
            "SharePoint workbook Graph token diagnostics: oid=%s roles=%s audience=%s",
            claims.get("oid", "unknown"),
            claims.get("roles", []),
            claims.get("aud", "unknown"),
        )
        url = (
            "https://graph.microsoft.com/v1.0/drives/"
            f"{settings.sharepoint_drive_id}/items/{settings.sharepoint_item_id}/content"
        )
        response = httpx.get(
            url,
            headers={"Authorization": f"Bearer {token.token}"},
            timeout=90,
            follow_redirects=True,
        )
        if response.status_code != 200:
            try:
                graph_error = response.json().get("error", {})
            except (ValueError, AttributeError):
                graph_error = {}
            code = graph_error.get("code", "NonJsonResponse")
            message = str(graph_error.get("message", ""))[:300]
            request_id = (
                response.headers.get("request-id")
                or response.headers.get("client-request-id")
                or "not supplied"
            )
            logger.error(
                "SharePoint workbook download failed: status=%s code=%s request_id=%s final_host=%s",
                response.status_code, code, request_id, response.url.host,
            )
            raise RuntimeError(
                "Microsoft Graph workbook download failed. "
                f"HTTP {response.status_code}; Graph error: {code}; "
                f"request ID: {request_id}; response host: {response.url.host}; "
                f"message: {message}. Check managed identity Graph token roles and site read grant."
            )
        return response.content
    finally:
        credential.close()


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned or cleaned.startswith("#"):
            return None
        return cleaned
    return str(value).strip() or None


def _sanitize_cell(header: str, value: Any) -> Any:
    """Remove possible secrets before any workbook value is persisted."""
    if not isinstance(value, str):
        return value
    normalized_header = header.strip().lower()
    if any(marker in normalized_header for marker in ("password", "passwd", "secret", "token", "recovery answer")):
        return REDACTED_VALUE if value.strip() else value
    if CREDENTIAL_MARKERS.search(value):
        return REDACTED_VALUE
    return value


def _date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        raw = value.strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
            try:
                return datetime.strptime(raw, fmt).date()
            except ValueError:
                pass
    return None


def read_asset_rows(workbook_bytes: bytes) -> tuple[list[dict[str, Any]], str]:
    digest = sha256(workbook_bytes).hexdigest()
    workbook = load_workbook(BytesIO(workbook_bytes), read_only=True, data_only=True)
    try:
        worksheet = workbook["Sheet1"] if "Sheet1" in workbook.sheetnames else workbook.active
        header_values = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True))
        headers = [str(value).strip().lower() if value is not None else "" for value in header_values]
        rows: list[dict[str, Any]] = []

        for row_number, values in enumerate(
            worksheet.iter_rows(min_row=2, values_only=True),
            start=2,
        ):
            if not any(value is not None and str(value).strip() for value in values):
                continue

            raw_row = {
                headers[index]: _sanitize_cell(headers[index], value)
                for index, value in enumerate(values)
                if index < len(headers) and headers[index]
            }
            mapped: dict[str, Any] = {}
            for source_header, target_field in HEADER_MAP.items():
                if source_header in raw_row:
                    mapped[target_field] = raw_row[source_header]

            raw_category = _text(mapped.get("category"))
            category = SUPPORTED_CATEGORIES.get((raw_category or "").lower())
            if category is None:
                rows.append({
                    "row_number": row_number,
                    "unsupported_category": raw_category,
                    "raw_row": raw_row,
                })
                continue

            legacy_history = [
                {"source_column": header, "employee": _text(raw_row.get(header))}
                for header in LEGACY_ASSIGNMENT_HEADERS
                if _text(raw_row.get(header))
            ]
            description = _text(mapped.get("notes"))
            notes_parts = [description] if description else []
            if legacy_history:
                notes_parts.append(
                    "Legacy assignment history (dates not present in source): "
                    + "; ".join(
                        f"{item['source_column'].title()}: {item['employee']}"
                        for item in legacy_history
                    )
                )
            safe_notes = " | ".join(notes_parts) or None

            normalized = {
                # Match on Asset ID when present, so sorting or inserting rows is safe.
                "source_key": f"id:{_text(mapped.get('asset_code'))}" if _text(mapped.get("asset_code")) else f"{worksheet.title}:{row_number}",
                "asset_code": _text(mapped.get("asset_code")),
                "category": category,
                "status": _text(mapped.get("status")) or "Stock",
                "make": _text(mapped.get("make")),
                "model": _text(mapped.get("model")),
                "serial_number": _text(mapped.get("serial_number")),
                "desktop_name": _text(mapped.get("device_name")),
                "operating_system": _text(mapped.get("operating_system")),
                "encryption": _text(mapped.get("encryption")),
                "specification": _text(mapped.get("specification")),
                "assigned_employee_name": _text(mapped.get("assigned_employee_name")),
                "assigned_employee_id": _text(mapped.get("assigned_employee_id")),
                "assigned_employee_email": _text(mapped.get("assigned_employee_email")),
                "location": _text(mapped.get("location")),
                "department": _text(mapped.get("department")),
                "vendor_name": _text(mapped.get("vendor_name")),
                "purchase_date": _date(mapped.get("purchase_date")),
                "warranty_expiry": _date(mapped.get("warranty_expiry")),
                "notes": safe_notes,
                "name": (
                    _text(mapped.get("device_name"))
                    or " ".join(part for part in (
                        _text(mapped.get("make")),
                        _text(mapped.get("model")),
                    ) if part)
                    or category
                ),
                "source_raw_json": json.dumps(raw_row, ensure_ascii=False, default=str),
            }
            fingerprint_payload = {
                key: value.isoformat() if isinstance(value, date) else value
                for key, value in normalized.items()
                if key not in ("source_raw_json", "source_key")
            }
            normalized["source_fingerprint"] = sha256(
                json.dumps(fingerprint_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            normalized["row_number"] = row_number
            rows.append(normalized)

        return rows, digest
    finally:
        workbook.close()


def preview_workbook(workbook_bytes: bytes) -> dict[str, Any]:
    rows, digest = read_asset_rows(workbook_bytes)
    valid_rows = [row for row in rows if "unsupported_category" not in row]
    category_counts = Counter(row["category"] for row in valid_rows)
    missing_serial = [
        row for row in valid_rows
        if row["category"] in ("Laptop", "Desktop", "Phone") and not row["serial_number"]
    ]
    serial_groups: dict[str, list[int]] = defaultdict(list)
    for row in valid_rows:
        serial = row["serial_number"]
        if serial:
            serial_groups[serial.strip().upper()].append(row["row_number"])
    duplicate_groups = {
        serial: row_numbers
        for serial, row_numbers in serial_groups.items()
        if len(row_numbers) > 1
    }
    unsupported = [
        {"row_number": row["row_number"], "category": row["unsupported_category"]}
        for row in rows if "unsupported_category" in row
    ]
    redacted_description_rows = [
        row["row_number"] for row in valid_rows
        if REDACTED_VALUE in (row.get("notes") or "")
    ]
    legacy_history_rows = [
        row["row_number"] for row in valid_rows
        if any(f'"{header}"' in row["source_raw_json"] and
               json.loads(row["source_raw_json"]).get(header)
               for header in LEGACY_ASSIGNMENT_HEADERS)
    ]
    return {
        "workbook_sha256": digest,
        "asset_rows": len(valid_rows),
        "category_counts": dict(category_counts),
        "missing_required_serial_count": len(missing_serial),
        "missing_required_serial_rows": [
            {"row_number": row["row_number"], "category": row["category"], "make": row["make"], "model": row["model"]}
            for row in missing_serial
        ],
        "duplicate_serial_groups": [
            {"serial_number": serial, "row_numbers": row_numbers, "count": len(row_numbers)}
            for serial, row_numbers in duplicate_groups.items()
        ],
        "redacted_description_rows": redacted_description_rows,
        "legacy_assignment_history_rows": legacy_history_rows,
        "unsupported_category_rows": unsupported,
        "will_not_delete_existing_assets": True,
        "source_workbook_is_read_only": True,
    }
