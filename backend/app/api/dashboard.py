from fastapi import APIRouter, Depends
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset
from ..security import READ_ROLES, require_roles

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def dashboard_summary(
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    total = db.scalar(select(func.count(Asset.id))) or 0
    assigned = db.scalar(select(func.count(Asset.id)).where(
        or_(
            Asset.assigned_employee_email.is_not(None),
            Asset.assigned_employee_name.is_not(None),
            func.lower(Asset.status).in_(["assigned", "in use", "in_use"]),
        )
    )) or 0
    available = db.scalar(select(func.count(Asset.id)).where(
        func.lower(Asset.status).in_(["stock", "available", "backup stock", "backup_stock"])
    )) or 0
    repair = db.scalar(select(func.count(Asset.id)).where(
        func.lower(Asset.status).in_(["repair", "under repair", "under_repair", "maintenance"])
    )) or 0

    def count_for(*values: str, printer_subcategory: bool = False) -> int:
        predicates = [func.lower(Asset.category).in_([v.lower() for v in values])]
        if printer_subcategory:
            predicates.append(func.lower(Asset.sub_category).like("%printer%"))
        return db.scalar(select(func.count(Asset.id)).where(or_(*predicates))) or 0

    categories = {
        "Laptop": count_for("Laptop"),
        "Desktop": count_for("Desktop"),
        "Tabs": count_for("Tablet", "Tabs"),
        "Printers": count_for("Printer/Scanner", "Printer", "Printers", "Scanner", printer_subcategory=True),
    }
    return {
        "total_assets": total,
        "assigned_assets": assigned,
        "available_stock": available,
        "under_repair": repair,
        "categories": categories,
    }
