from datetime import datetime, timezone
from json import dumps
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset, AssetMovement, AuditEvent, Repair
from ..schemas import AssetMovementCreate, AssetMovementRead, RepairCreate, RepairRead, RepairUpdate
from ..security import READ_ROLES, require_roles

router = APIRouter(tags=["asset lifecycle"])


def now_utc():
    return datetime.now(timezone.utc)


def write_audit(db: Session, actor: str, action: str, entity_type: str, entity_id: str, before=None, after=None):
    db.add(AuditEvent(
        id=str(uuid4()),
        actor_email=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_json=dumps(before, default=str) if before is not None else None,
        after_json=dumps(after, default=str) if after is not None else None,
    ))


@router.get("/api/asset-movements", response_model=list[AssetMovementRead])
def list_movements(
    asset_id: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    query = select(AssetMovement)
    if asset_id:
        query = query.where(AssetMovement.asset_id == asset_id)
    return list(db.scalars(query.order_by(AssetMovement.moved_at.desc()).limit(limit)).all())


@router.post("/api/assets/{asset_id}/movements", response_model=AssetMovementRead, status_code=status.HTTP_201_CREATED)
def create_movement(
    asset_id: str,
    payload: AssetMovementCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    previous = asset.location
    movement = AssetMovement(
        id=str(uuid4()),
        asset_id=asset_id,
        from_location=previous,
        to_location=payload.to_location.strip(),
        moved_by=user["email"],
        reason=payload.reason,
    )
    asset.location = payload.to_location.strip()
    db.add(movement)
    write_audit(db, user["email"], "asset.location_changed", "asset", asset_id,
                {"location": previous}, {"location": asset.location})
    db.commit()
    db.refresh(movement)
    return movement


@router.get("/api/repairs", response_model=list[RepairRead])
def list_repairs(
    repair_status: str | None = Query(default=None, alias="status"),
    asset_id: str | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    query = select(Repair)
    if repair_status:
        query = query.where(Repair.status == repair_status)
    if asset_id:
        query = query.where(Repair.asset_id == asset_id)
    return list(db.scalars(query.order_by(Repair.opened_at.desc()).limit(limit)).all())


@router.post("/api/assets/{asset_id}/repairs", response_model=RepairRead, status_code=status.HTTP_201_CREATED)
def create_repair(
    asset_id: str,
    payload: RepairCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    repair = Repair(
        id=str(uuid4()),
        asset_id=asset_id,
        issue_description=payload.issue_description,
        vendor_name=payload.vendor_name,
        estimated_cost=payload.estimated_cost,
        notes=payload.notes,
        created_by=user["email"],
        status="open",
    )
    previous_status = asset.status
    asset.status = "repair"
    db.add(repair)
    write_audit(db, user["email"], "asset.status_changed", "asset", asset.id,
                {"status": previous_status}, {"status": asset.status, "asset_code": asset.asset_code})
    write_audit(db, user["email"], "asset.repair_opened", "repair", repair.id,
                None, {"asset_id": asset_id, "asset_code": asset.asset_code, "status": "open", "issue_description": repair.issue_description, "vendor_name": repair.vendor_name, "estimated_cost": repair.estimated_cost})
    db.commit()
    db.refresh(repair)
    return repair


@router.patch("/api/repairs/{repair_id}", response_model=RepairRead)
def update_repair(
    repair_id: str,
    payload: RepairUpdate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    repair = db.get(Repair, repair_id)
    if repair is None:
        raise HTTPException(status_code=404, detail="Repair record not found.")
    before = {
        "asset_id": repair.asset_id,
        "issue_description": repair.issue_description,
        "vendor_name": repair.vendor_name,
        "estimated_cost": repair.estimated_cost,
        "actual_cost": repair.actual_cost,
        "status": repair.status,
        "opened_at": repair.opened_at,
        "closed_at": repair.closed_at,
        "created_by": repair.created_by,
        "notes": repair.notes,
    }
    values = payload.model_dump(exclude_unset=True)
    for field, value in values.items():
        setattr(repair, field, value)
    if repair.status in ("completed", "cancelled"):
        repair.closed_at = now_utc()
        asset = db.get(Asset, repair.asset_id)
        other_open_repair = db.scalar(select(Repair.id).where(
            Repair.asset_id == repair.asset_id,
            Repair.id != repair.id,
            Repair.status.in_(("open", "in_progress")),
        ))
        if asset and asset.status.lower() == "repair" and other_open_repair is None:
            previous_asset_status = asset.status
            asset.status = "stock"
            write_audit(db, user["email"], "asset.status_changed", "asset", asset.id,
                        {"status": previous_asset_status, "asset_code": asset.asset_code},
                        {"status": asset.status, "asset_code": asset.asset_code})
    after = {
        "asset_id": repair.asset_id,
        "issue_description": repair.issue_description,
        "vendor_name": repair.vendor_name,
        "estimated_cost": repair.estimated_cost,
        "actual_cost": repair.actual_cost,
        "status": repair.status,
        "opened_at": repair.opened_at,
        "closed_at": repair.closed_at,
        "created_by": repair.created_by,
        "notes": repair.notes,
    }
    if before != after:
        write_audit(db, user["email"], "asset.repair_updated", "repair", repair.id, before, after)
    db.commit()
    db.refresh(repair)
    return repair


@router.get("/api/lifecycle/warranty")
def warranty_records(
    limit: int = Query(default=500, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    assets = db.scalars(
        select(Asset)
        .where(Asset.purchase_date.is_not(None) | Asset.warranty_expiry.is_not(None))
        .order_by(case((Asset.warranty_expiry.is_(None), 1), else_=0), Asset.warranty_expiry.asc())
        .limit(limit)
    ).all()
    return [{
        "id": asset.id,
        "asset_code": asset.asset_code,
        "category": asset.category,
        "make": asset.make,
        "model": asset.model,
        "serial_number": asset.serial_number,
        "purchase_date": asset.purchase_date,
        "warranty_expiry": asset.warranty_expiry,
        "vendor_name": asset.vendor_name,
    } for asset in assets]


@router.get("/api/audit-events")
def audit_events(
    entity_id: str | None = None,
    entity_type: str | None = None,
    action: str | None = None,
    actor: str | None = None,
    search: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    """Read-only, role-protected audit history with searchable before/after snapshots."""
    query = select(AuditEvent)
    if entity_id:
        query = query.where(AuditEvent.entity_id == entity_id)
    if entity_type:
        query = query.where(AuditEvent.entity_type == entity_type.strip().lower())
    if action:
        query = query.where(AuditEvent.action.ilike(f"%{action.strip()}%"))
    if actor:
        query = query.where(AuditEvent.actor_email.ilike(f"%{actor.strip()}%"))
    if date_from:
        query = query.where(AuditEvent.created_at >= date_from)
    if date_to:
        query = query.where(AuditEvent.created_at <= date_to)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            AuditEvent.actor_email.ilike(term)
            | AuditEvent.action.ilike(term)
            | AuditEvent.entity_id.ilike(term)
            | AuditEvent.before_json.ilike(term)
            | AuditEvent.after_json.ilike(term)
        )
    events = db.scalars(
        query.order_by(AuditEvent.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return [{
        "id": event.id,
        "actor_email": event.actor_email,
        "action": event.action,
        "entity_type": event.entity_type,
        "entity_id": event.entity_id,
        "before": __import__("json").loads(event.before_json) if event.before_json else None,
        "after": __import__("json").loads(event.after_json) if event.after_json else None,
        "created_at": event.created_at,
    } for event in events]
