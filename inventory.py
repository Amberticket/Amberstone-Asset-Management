from datetime import datetime, timezone
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset, AuditEvent, InventorySession, InventoryVerification
from ..security import READ_ROLES, require_roles

router = APIRouter(prefix="/api/inventory", tags=["physical inventory"])


def utc_now():
    return datetime.now(timezone.utc)


class InventorySessionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    location: str | None = Field(default=None, max_length=160)


class InventoryScanCreate(BaseModel):
    asset_code: str = Field(min_length=3, max_length=100)
    observed_location: str | None = Field(default=None, max_length=160)
    condition: Literal["good", "damaged", "missing_parts", "not_assessed"] = "not_assessed"
    notes: str | None = Field(default=None, max_length=2000)


def session_summary(db: Session, row: InventorySession):
    verified = db.query(func.count(InventoryVerification.id)).filter(
        InventoryVerification.session_id == row.id
    ).scalar() or 0
    expected_assets_query = select(Asset.id)
    if row.location:
        expected_assets_query = expected_assets_query.where(func.lower(func.trim(Asset.location)) == row.location.strip().lower())
    expected_asset_ids = set(db.scalars(expected_assets_query).all())
    expected = len(expected_asset_ids)
    seen_expected = set(db.scalars(
        select(InventoryVerification.asset_id).where(
            InventoryVerification.session_id == row.id,
            InventoryVerification.asset_id.in_(expected_asset_ids) if expected_asset_ids else False,
        )
    ).all()) if expected_asset_ids else set()
    return {
        "id": row.id,
        "name": row.name,
        "location": row.location,
        "status": row.status,
        "created_by": row.created_by,
        "created_at": row.created_at,
        "closed_at": row.closed_at,
        "verified_count": verified,
        "expected_count": expected,
        "not_seen_count": len(expected_asset_ids - seen_expected) if row.status == "closed" else None,
    }


@router.get("/sessions")
def list_inventory_sessions(
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    rows = db.scalars(select(InventorySession).order_by(InventorySession.created_at.desc()).limit(100)).all()
    return [session_summary(db, row) for row in rows]


@router.post("/sessions", status_code=201)
def create_inventory_session(
    payload: InventorySessionCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("admin")),
):
    row = InventorySession(
        id=str(uuid4()),
        name=payload.name.strip(),
        location=payload.location.strip() if payload.location and payload.location.strip() else None,
        status="open",
        created_by=user["email"],
    )
    db.add(row)
    db.add(AuditEvent(
        id=str(uuid4()), actor_email=user["email"], action="inventory.session_created",
        entity_type="inventory_session", entity_id=row.id,
        after_json=__import__("json").dumps({"name": row.name, "location": row.location, "status": row.status}),
    ))
    db.commit()
    db.refresh(row)
    return session_summary(db, row)


@router.get("/sessions/{session_id}")
def get_inventory_session(
    session_id: str,
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    row = db.get(InventorySession, session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Inventory session not found.")
    checks = db.scalars(
        select(InventoryVerification)
        .where(InventoryVerification.session_id == session_id)
        .order_by(InventoryVerification.verified_at.desc())
    ).all()
    result = session_summary(db, row)
    result["verifications"] = [{
        "id": item.id, "asset_id": item.asset_id, "asset_code": item.asset_code,
        "expected_location": item.expected_location, "observed_location": item.observed_location,
        "condition": item.condition, "notes": item.notes, "verified_by": item.verified_by,
        "verified_at": item.verified_at,
    } for item in checks]
    return result


@router.post("/sessions/{session_id}/scan", status_code=201)
def verify_inventory_asset(
    session_id: str,
    payload: InventoryScanCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("admin")),
):
    session = db.get(InventorySession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Inventory session not found.")
    if session.status != "open":
        raise HTTPException(status_code=409, detail="This inventory session is closed.")
    asset = db.scalar(select(Asset).where(func.upper(Asset.asset_code) == payload.asset_code.strip().upper()))
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset ID was not found in the registered asset database.")
    existing = db.scalar(select(InventoryVerification.id).where(
        InventoryVerification.session_id == session_id,
        InventoryVerification.asset_id == asset.id,
    ))
    if existing:
        raise HTTPException(status_code=409, detail=f"{asset.asset_code} has already been verified in this session.")
    row = InventoryVerification(
        id=str(uuid4()), session_id=session_id, asset_id=asset.id, asset_code=asset.asset_code,
        expected_location=asset.location, observed_location=payload.observed_location,
        condition=payload.condition, notes=payload.notes, verified_by=user["email"],
    )
    db.add(row)
    db.add(AuditEvent(
        id=str(uuid4()), actor_email=user["email"], action="inventory.asset_verified",
        entity_type="asset", entity_id=asset.id,
        before_json=__import__("json").dumps({"expected_location": asset.location}),
        after_json=__import__("json").dumps({"asset_code": asset.asset_code, "observed_location": payload.observed_location, "condition": payload.condition, "session_id": session_id}),
    ))
    db.commit()
    db.refresh(row)
    return {
        "id": row.id, "asset_code": row.asset_code, "expected_location": row.expected_location,
        "observed_location": row.observed_location, "condition": row.condition,
        "verified_by": row.verified_by, "verified_at": row.verified_at,
    }


@router.post("/sessions/{session_id}/close")
def close_inventory_session(
    session_id: str,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("admin")),
):
    row = db.get(InventorySession, session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Inventory session not found.")
    if row.status != "open":
        raise HTTPException(status_code=409, detail="This inventory session is already closed.")
    row.status = "closed"
    row.closed_at = utc_now()
    db.add(AuditEvent(
        id=str(uuid4()), actor_email=user["email"], action="inventory.session_closed",
        entity_type="inventory_session", entity_id=row.id,
        after_json=__import__("json").dumps({"status": row.status, "closed_at": row.closed_at}, default=str),
    ))
    db.commit()
    db.refresh(row)
    return session_summary(db, row)
