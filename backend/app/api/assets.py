from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset
from ..schemas import AssetCreate, AssetRead, AssetUpdate
from ..security import READ_ROLES, require_roles

router = APIRouter(prefix="/api/assets", tags=["assets"])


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
        query = query.where(Asset.category == category)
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
    db.commit()
    db.refresh(asset)
    return asset


@router.patch("/{asset_id}", response_model=AssetRead)
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    _user: dict[str, str] = Depends(require_roles("global_admin")),
    db: Session = Depends(get_db),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(asset, field, value)
    db.commit()
    db.refresh(asset)
    return asset
