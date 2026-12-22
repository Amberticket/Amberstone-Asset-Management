from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset
from ..security import require_roles

router = APIRouter(prefix="/api/reconciliation", tags=["reconciliation"])

SERIAL_REQUIRED = ("laptop", "desktop", "phone")


@router.get("/alerts")
def reconciliation_alerts(
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles("global_admin")),
):
    alerts: list[dict] = []
    category = func.lower(func.trim(Asset.category))
    missing = db.scalars(
        select(Asset).where(
            category.in_(SERIAL_REQUIRED),
            or_(
                Asset.serial_number.is_(None),
                func.trim(Asset.serial_number) == "",
            ),
        ).order_by(Asset.asset_code)
    ).all()

    for asset in missing:
        alerts.append({
            "alert_id": f"missing-serial:{asset.id}",
            "alert_type": "missing_serial_number",
            "severity": "high",
            "asset_id": asset.id,
            "asset_code": asset.asset_code,
            "category": asset.category,
            "make": asset.make,
            "model": asset.model,
            "source_key": asset.source_key,
            "message": "A serial number is required for this asset category.",
        })

    duplicate_groups = db.execute(
        select(
            func.upper(func.trim(Asset.serial_number)).label("serial_key"),
            func.count(Asset.id).label("record_count"),
        )
        .where(
            Asset.serial_number.is_not(None),
            func.trim(Asset.serial_number) != "",
            category.in_(("laptop", "desktop", "phone", "tablet", "tabs", "printer", "printers", "printer/scanner", "scanner")),
        )
        .group_by(func.upper(func.trim(Asset.serial_number)))
        .having(func.count(Asset.id) > 1)
    ).all()

    duplicate_keys = [row.serial_key for row in duplicate_groups]
    counts = {row.serial_key: int(row.record_count) for row in duplicate_groups}
    if duplicate_keys:
        duplicates = db.scalars(
            select(Asset).where(
                func.upper(func.trim(Asset.serial_number)).in_(duplicate_keys)
            ).order_by(Asset.asset_code)
        ).all()
        for asset in duplicates:
            serial_key = asset.serial_number.strip().upper()
            alerts.append({
                "alert_id": f"duplicate-serial:{asset.id}",
                "alert_type": "duplicate_serial_number",
                "severity": "high",
                "asset_id": asset.id,
                "asset_code": asset.asset_code,
                "category": asset.category,
                "make": asset.make,
                "model": asset.model,
                "source_key": asset.source_key,
                "duplicate_count": counts.get(serial_key, 0),
                "message": "This serial number is recorded against more than one major asset.",
            })

    return {
        "total_alerts": len(alerts),
        "alerts": alerts,
    }
