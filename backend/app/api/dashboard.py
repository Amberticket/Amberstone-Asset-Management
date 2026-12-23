from fastapi import APIRouter, Depends
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Asset
from ..security import READ_ROLES, require_roles

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

# Laptop, Desktop and Phone require a non-blank manufacturer serial number.
# Tablets and Printers are explicit exceptions. Non-major/I-O categories are
# intentionally excluded from major-asset dashboard totals.
SERIAL_REQUIRED_CATEGORIES = ("laptop", "desktop", "phone")
SERIAL_EXEMPT_CATEGORIES = ("tablet", "tabs", "printer/scanner", "printer", "printers", "scanner")


def eligible_major_asset_filter():
    category = func.lower(func.trim(Asset.category))
    printer_subcategory = func.lower(func.trim(Asset.sub_category))
    serial_present = and_(
        Asset.serial_number.is_not(None),
        func.trim(Asset.serial_number) != "",
    )
    is_required_serial_category = and_(
        category.in_(SERIAL_REQUIRED_CATEGORIES),
        serial_present,
    )
    is_tablet = category.in_(("tablet", "tabs"))
    is_printer = or_(
        category.in_(("printer/scanner", "printer", "printers", "scanner")),
        printer_subcategory.like("%printer%"),
    )
    return or_(is_required_serial_category, is_tablet, is_printer)


def category_count(db: Session, categories: tuple[str, ...], *, printer_subcategory: bool = False) -> int:
    category_match = func.lower(func.trim(Asset.category)).in_(categories)
    if printer_subcategory:
        category_match = or_(
            category_match,
            func.lower(func.trim(Asset.sub_category)).like("%printer%"),
        )
    return db.scalar(
        select(func.count(Asset.id)).where(
            eligible_major_asset_filter(),
            category_match,
        )
    ) or 0


@router.get("/summary")
def dashboard_summary(
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    eligible = eligible_major_asset_filter()
    total = db.scalar(select(func.count(Asset.id)).where(eligible)) or 0

    assigned = db.scalar(
        select(func.count(Asset.id)).where(
            eligible,
            or_(
                Asset.assigned_employee_email.is_not(None),
                Asset.assigned_employee_name.is_not(None),
                func.lower(Asset.status).in_(("assigned", "in use", "in_use")),
            ),
        )
    ) or 0
    available = db.scalar(
        select(func.count(Asset.id)).where(
            eligible,
            func.lower(Asset.status).in_(("stock", "available", "backup stock", "backup_stock")),
        )
    ) or 0
    repair = db.scalar(
        select(func.count(Asset.id)).where(
            eligible,
            func.lower(Asset.status).in_(("repair", "under repair", "under_repair", "maintenance")),
        )
    ) or 0

    categories = {
        "Laptop": category_count(db, ("laptop",)),
        "Desktop": category_count(db, ("desktop",)),
        "Tabs": category_count(db, ("tablet", "tabs")),
        "Printers": category_count(
            db,
            ("printer/scanner", "printer", "printers", "scanner"),
            printer_subcategory=True,
        ),
        "Phone": category_count(db, ("phone",)),
    }
    status_aliases = {
        "Active": ("active", "assigned", "in use", "in_use"),
        "Stock": ("stock", "available"),
        "Backup stock": ("backup stock", "backup_stock"),
        "Fresh stock": ("fresh stock", "fresh_stock", "new stock", "new_stock"),
        "Repair": ("repair", "under repair", "under_repair", "maintenance"),
        "Scrap": ("scrap", "scrapped", "retired"),
    }
    status_counts = {
        label: db.scalar(
            select(func.count(Asset.id)).where(
                eligible,
                func.lower(func.trim(Asset.status)).in_(aliases),
            )
        ) or 0
        for label, aliases in status_aliases.items()
    }
    return {
        "total_assets": total,
        "assigned_assets": assigned,
        "available_stock": available,
        "under_repair": repair,
        "categories": categories,
        "status_counts": status_counts,
    }
