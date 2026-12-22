from datetime import datetime, timezone
from html import escape
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset, AuditEvent, IODevice, IODeviceAssignment
from ..schemas import IODeviceAssignmentCreate, IODeviceCreate, IODeviceRead, IODeviceUpdate
from ..security import READ_ROLES, require_roles
from ..services.asset_ids import next_asset_code

router = APIRouter(prefix="/api/io-devices", tags=["I/O devices"])


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def audit(db: Session, actor: str, action: str, device: IODevice, before: dict | None = None, after: dict | None = None) -> None:
    import json

    db.add(AuditEvent(
        id=str(uuid4()), actor_email=actor, action=action, entity_type="io_device", entity_id=device.id,
        before_json=json.dumps(before, default=str) if before is not None else None,
        after_json=json.dumps(after, default=str) if after is not None else None,
    ))


def device_snapshot(device: IODevice) -> dict:
    return {
        "asset_code": device.asset_code,
        "device_category": device.device_category,
        "make": device.make,
        "model": device.model,
        "connection_type": device.connection_type,
        "storage_capacity": device.storage_capacity,
        "status": device.status,
        "location": device.location,
        "department": device.department,
        "notes": device.notes,
    }


def audit_employee(db: Session, actor: str, action: str, device: IODevice, before: dict | None, after: dict | None) -> None:
    import json
    db.add(AuditEvent(
        id=str(uuid4()), actor_email=actor, action=action, entity_type="employee", entity_id=device.id,
        before_json=json.dumps(before, default=str) if before is not None else None,
        after_json=json.dumps(after, default=str) if after is not None else None,
    ))


@router.get("", response_model=list[IODeviceRead])
def list_io_devices(
    device_category: str | None = None,
    device_status: str | None = Query(default=None, alias="status"),
    search: str | None = None,
    location: str | None = None,
    department: str | None = None,
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    query = select(IODevice)
    if device_category:
        query = query.where(IODevice.device_category == device_category.strip().lower())
    if device_status:
        query = query.where(func.lower(IODevice.status) == device_status.strip().lower())
    if location:
        query = query.where(IODevice.location.ilike(f"%{location.strip()}%"))
    if department:
        query = query.where(IODevice.department.ilike(f"%{department.strip()}%"))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(or_(
            IODevice.asset_code.ilike(term),
            IODevice.device_category.ilike(term),
            IODevice.make.ilike(term),
            IODevice.model.ilike(term),
            IODevice.location.ilike(term),
            IODevice.department.ilike(term),
        ))
    return list(db.scalars(query.order_by(IODevice.device_category, IODevice.asset_code)).all())


@router.post("", response_model=IODeviceRead, status_code=status.HTTP_201_CREATED)
def create_io_device(
    payload: IODeviceCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    asset_code = next_asset_code(db, payload.device_category)
    device = IODevice(
        id=str(uuid4()),
        asset_code=asset_code,
        **payload.model_dump(),
    )
    db.add(device)
    audit(db, user["email"], "io_device.created", device, after=device_snapshot(device))
    db.commit()
    db.refresh(device)
    return device


@router.patch("/{device_id}", response_model=IODeviceRead)
def update_io_device(
    device_id: str,
    payload: IODeviceUpdate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    device = db.get(IODevice, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="I/O device not found.")
    before = device_snapshot(device)
    changes = payload.model_dump(exclude_unset=True)
    candidate = {**before, **changes}
    if device.device_category in ("keyboard", "mouse"):
        if candidate.get("connection_type") not in ("Wired", "Wireless"):
            raise HTTPException(status_code=422, detail="Keyboard and Mouse require Type: Wired or Wireless.")
        if candidate.get("make") is not None or candidate.get("storage_capacity") is not None:
            raise HTTPException(status_code=422, detail="Keyboard and Mouse only accept Model and Type as device-specific fields.")
    else:
        if not candidate.get("make") or not str(candidate["make"]).strip():
            raise HTTPException(status_code=422, detail="Pendrive and Harddisk require Make.")
        if not candidate.get("storage_capacity") or not str(candidate["storage_capacity"]).strip():
            raise HTTPException(status_code=422, detail="Pendrive and Harddisk require Storage capacity.")
        if candidate.get("connection_type") is not None:
            raise HTTPException(status_code=422, detail="Pendrive and Harddisk do not use a Wired/Wireless Type field.")
    for field, value in changes.items():
        setattr(device, field, value)
    after = device_snapshot(device)
    if before != after:
        audit(db, user["email"], "io_device.updated", device, before=before, after=after)
    db.commit()
    db.refresh(device)
    return device


@router.post("/{device_id}/assign", status_code=status.HTTP_201_CREATED)
def assign_io_device(
    device_id: str,
    payload: IODeviceAssignmentCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    device = db.get(IODevice, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="I/O device not found.")
    before_device = device_snapshot(device)
    active = db.scalar(select(IODeviceAssignment).where(
        IODeviceAssignment.io_device_id == device_id,
        IODeviceAssignment.status == "active",
    ))
    if active:
        raise HTTPException(status_code=409, detail="This I/O device already has an active assignment.")
    linked_asset_id = None
    if payload.major_asset_code:
        major_asset = db.scalar(select(Asset).where(Asset.asset_code == payload.major_asset_code.strip()))
        if major_asset is None:
            raise HTTPException(status_code=404, detail="Linked major Asset ID not found.")
        linked_asset_id = major_asset.id
        if major_asset.assigned_employee_email and payload.employee_email:
            if major_asset.assigned_employee_email.strip().lower() != payload.employee_email.strip().lower():
                raise HTTPException(status_code=409, detail="The I/O device employee must match the linked major asset assignment.")
        if major_asset.assigned_employee_name:
            if major_asset.assigned_employee_name.strip().casefold() != payload.employee_name.strip().casefold():
                raise HTTPException(status_code=409, detail="The I/O device employee must match the linked major asset assignment.")
        device.location = device.location or major_asset.location
        device.department = payload.department or major_asset.department

    assignment = IODeviceAssignment(
        id=str(uuid4()),
        io_device_id=device_id,
        major_asset_id=linked_asset_id,
        employee_name=payload.employee_name,
        employee_id=payload.employee_id,
        employee_email=payload.employee_email,
        department=payload.department,
        assigned_by=user["email"],
        notes=payload.notes,
    )
    device.status = "assigned"
    db.add(assignment)
    employee_after = {
        "employee_name": payload.employee_name,
        "employee_id": payload.employee_id,
        "employee_email": payload.employee_email,
        "major_asset_id": linked_asset_id,
    }
    audit(db, user["email"], "io_device.assigned", device, before=before_device, after=device_snapshot(device))
    audit_employee(db, user["email"], "employee.io_device_assigned", device, None, employee_after)
    db.commit()
    return {"assignment_id": assignment.id, "asset_id": device.asset_code, "status": "assigned"}


@router.post("/{device_id}/return")
def return_io_device(
    device_id: str,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    device = db.get(IODevice, device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="I/O device not found.")
    assignment = db.scalar(select(IODeviceAssignment).where(
        IODeviceAssignment.io_device_id == device_id,
        IODeviceAssignment.status == "active",
    ).order_by(IODeviceAssignment.assigned_at.desc()))
    if assignment is None:
        raise HTTPException(status_code=409, detail="This I/O device has no active assignment.")
    before_device = device_snapshot(device)
    assignment.status = "returned"
    assignment.returned_at = utc_now()
    assignment.returned_by = user["email"]
    device.status = "stock"
    employee_before = {
        "assignment_id": assignment.id,
        "employee_name": assignment.employee_name,
        "employee_id": assignment.employee_id,
        "employee_email": assignment.employee_email,
        "major_asset_id": assignment.major_asset_id,
    }
    audit(db, user["email"], "io_device.returned", device, before=before_device, after=device_snapshot(device))
    audit_employee(db, user["email"], "employee.io_device_returned", device, employee_before, None)
    db.commit()
    return {"asset_id": device.asset_code, "status": "returned"}


@router.get("/print/asset/{major_asset_id}", response_class=HTMLResponse)
def print_asset_form(
    major_asset_id: str,
    form_type: str = Query(pattern="^(assign|return|surrender)$"),
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    asset = db.get(Asset, major_asset_id)
    if asset is None:
        asset = db.scalar(select(Asset).where(Asset.asset_code == major_asset_id))
    if asset is None:
        raise HTTPException(status_code=404, detail="Major asset not found.")

    assignments = db.execute(
        select(IODeviceAssignment, IODevice)
        .join(IODevice, IODevice.id == IODeviceAssignment.io_device_id)
        .where(
            IODeviceAssignment.major_asset_id == asset.id,
            IODeviceAssignment.status == "active",
        )
        .order_by(IODevice.device_category, IODevice.asset_code)
    ).all()

    def cell(value: str | None) -> str:
        return escape(value or "—")

    device_rows = ""
    for assignment, device in assignments:
        device_details = " · ".join(
            value for value in (
                device.make,
                device.model,
                device.connection_type,
                device.storage_capacity,
            ) if value
        )
        device_rows += (
            "<tr>"
            f"<td>{cell(device.asset_code)}</td>"
            f"<td>{cell(device.device_category.title())}</td>"
            f"<td>{cell(device_details)}</td>"
            "</tr>"
        )
    if not device_rows:
        device_rows = '<tr><td colspan="3">No I/O devices linked to this asset.</td></tr>'

    heading = {"assign": "Asset Assignment Form", "return": "Asset Return Form", "surrender": "Asset Surrender Form"}[form_type]
    return HTMLResponse(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{heading} · {cell(asset.asset_code)}</title>
<style>
body{{font:14px Inter,Arial,sans-serif;color:#142643;margin:30px}}header{{border-bottom:3px solid #D4B871;padding-bottom:15px}}
h1{{font-size:22px}}h2{{font-size:16px;margin-top:28px}}.meta{{display:grid;grid-template-columns:1fr 1fr;gap:10px 24px;margin:20px 0}}
.meta div{{padding:8px 0;border-bottom:1px solid #eee}}.meta b{{display:block;color:#7b8491;font-size:11px;margin-bottom:4px}}
table{{width:100%;border-collapse:collapse;margin-top:12px}}th,td{{padding:10px;border:1px solid #ddd;text-align:left}}th{{background:#f7f3e9;font-size:11px}}
.signatures{{display:grid;grid-template-columns:1fr 1fr;gap:50px;margin-top:70px}}.signatures div{{border-top:1px solid #142643;padding-top:8px}}
@media print{{body{{margin:15mm}}button{{display:none}}}}
</style></head><body>
<header><strong>AMBERSTONE PROPERTIES</strong><h1>{heading}</h1></header>
<section class="meta">
<div><b>Asset ID</b>{cell(asset.asset_code)}</div><div><b>Category</b>{cell(asset.category)}</div>
<div><b>Make / Model</b>{cell(" ".join(v for v in (asset.make, asset.model) if v))}</div>
<div><b>Serial Number</b>{cell(asset.serial_number)}</div>
<div><b>Employee</b>{cell(asset.assigned_employee_name)}</div><div><b>Employee ID</b>{cell(asset.assigned_employee_id)}</div>
<div><b>Department</b>{cell(asset.department)}</div><div><b>Location</b>{cell(asset.location)}</div>
</section>
<h2>Linked I/O Devices</h2>
<table><thead><tr><th>I/O Asset ID</th><th>Device</th><th>Details</th></tr></thead><tbody>{device_rows}</tbody></table>
<div class="signatures"><div>Employee acknowledgement / signature</div><div>Amberstone IT / authorised representative</div></div>
<script>window.addEventListener("load",()=>window.print())</script>
</body></html>""")


