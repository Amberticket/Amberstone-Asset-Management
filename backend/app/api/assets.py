from json import dumps
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset, AuditEvent
from ..schemas import AssetCreate, AssetRead, AssetUpdate
from ..security import READ_ROLES, require_roles

router = APIRouter(prefix="/api/assets", tags=["assets"])


def snapshot(asset: Asset) -> dict:
    fields = (
        "asset_code", "name", "category", "sub_category", "make", "model",
        "serial_number", "desktop_name", "specification", "status",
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
        query = query.where(Asset.status == asset_status)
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


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    user: dict[str, str] = Depends(require_roles("global_admin")),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(Asset).where(Asset.asset_code == payload.asset_code))
    if existing:
        raise HTTPException(status_code=409, detail="Asset code already exists.")
    asset = Asset(id=str(uuid4()), **payload.model_dump())
    db.add(asset)
    write_audit(db, user["email"], "asset.created", asset, None, snapshot(asset))
    db.commit()
    db.refresh(asset)
    return asset


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    user: dict[str, str] = Depends(require_roles("global_admin")),
    db: Session = Depends(get_db),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    before = snapshot(asset)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(asset, field, value)
    write_audit(db, user["email"], "asset.updated", asset, before, snapshot(asset))
    db.commit()
    db.refresh(asset)
    return asset
