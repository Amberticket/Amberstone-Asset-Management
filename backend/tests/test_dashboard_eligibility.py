import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("ENTRA_TENANT_ID", "00000000-0000-0000-0000-000000000001")
os.environ.setdefault("ENTRA_API_AUDIENCE", "api://asset-management-tests")

from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from app.db import Base
from app.models import Asset
from app.api.dashboard import eligible_major_asset_filter


def make_asset(code: str, category: str, serial: str | None) -> Asset:
    return Asset(
        id=code,
        asset_code=code,
        name=code,
        category=category,
        serial_number=serial,
        status="stock",
    )


def test_major_asset_counting_serial_rules():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([
            make_asset("LAP-0001", "Laptop", "SN-LAP"),
            make_asset("LAP-0002", "Laptop", None),
            make_asset("DESK-0001", "Desktop", "   "),
            make_asset("PHN-0001", "Phone", "SN-PHN"),
            make_asset("PHN-0002", "Phone", None),
            make_asset("TAB-0001", "Tablet", None),
            make_asset("PRN-0001", "Printer", None),
            make_asset("KBD-0001", "Keyboard", None),
        ])
        db.commit()

        total = db.scalar(select(func.count(Asset.id)).where(eligible_major_asset_filter()))
        assert total == 4
        eligible_codes = set(db.scalars(
            select(Asset.asset_code).where(eligible_major_asset_filter())
        ).all())
        assert eligible_codes == {"LAP-0001", "PHN-0001", "TAB-0001", "PRN-0001"}


def test_public_qr_html_contains_only_static_asset_fields():
    from app.api.public_assets import public_asset_html

    page = public_asset_html({
        "asset_code": "LAP-0001",
        "category": "Laptop",
        "make": "Dell",
        "model": "Latitude 5440",
        "serial_number": "SN-123",
        "specification": "16 GB RAM",
        "status": "Assigned",
        "assigned_employee_name": "Private Employee",
        "assigned_employee_email": "private@example.com",
    })
    assert "LAP-0001" in page
    assert "Dell" in page
    assert "SN-123" in page
    assert "16 GB RAM" in page
    assert "Assigned" not in page
    assert "Private Employee" not in page
    assert "private@example.com" not in page
    assert "Status" not in page


def test_asset_id_counters_are_category_specific_and_increment():
    from app.models import AssetIdSequence
    from app.services.asset_ids import next_asset_code

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([
            AssetIdSequence(prefix="LAP", last_value=0),
            AssetIdSequence(prefix="DESK", last_value=0),
            AssetIdSequence(prefix="PHN", last_value=0),
        ])
        db.commit()

        assert next_asset_code(db, "Laptop") == "LAP-0001"
        assert next_asset_code(db, "Laptop") == "LAP-0002"
        assert next_asset_code(db, "Desktop") == "DESK-0001"
        assert next_asset_code(db, "Phone") == "PHN-0001"
        db.commit()
