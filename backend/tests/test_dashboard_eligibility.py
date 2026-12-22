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


def test_io_device_fields_follow_the_approved_category_rules():
    import pytest
    from pydantic import ValidationError
    from app.schemas import IODeviceCreate

    keyboard = IODeviceCreate(device_category="keyboard", model="KB216", connection_type="Wired")
    assert keyboard.model == "KB216"
    assert keyboard.connection_type == "Wired"
    assert keyboard.make is None
    assert keyboard.storage_capacity is None

    pendrive = IODeviceCreate(
        device_category="pendrive",
        model="Ultra",
        make="SanDisk",
        storage_capacity="64 GB",
    )
    assert pendrive.make == "SanDisk"
    assert pendrive.storage_capacity == "64 GB"

    with pytest.raises(ValidationError):
        IODeviceCreate(device_category="mouse", model="MS116", connection_type="Wired", make="Dell")
    with pytest.raises(ValidationError):
        IODeviceCreate(device_category="harddisk", model="Expansion", make="Seagate")


def test_io_device_asset_id_prefixes_are_independent():
    from app.models import AssetIdSequence
    from app.services.asset_ids import next_asset_code

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([
            AssetIdSequence(prefix="KBD", last_value=0),
            AssetIdSequence(prefix="MOU", last_value=0),
            AssetIdSequence(prefix="PEN", last_value=0),
            AssetIdSequence(prefix="HDD", last_value=0),
        ])
        db.commit()
        assert next_asset_code(db, "keyboard") == "KBD-0001"
        assert next_asset_code(db, "mouse") == "MOU-0001"
        assert next_asset_code(db, "pendrive") == "PEN-0001"
        assert next_asset_code(db, "harddisk") == "HDD-0001"
        db.commit()


def test_public_io_device_page_fields_are_static_only():
    from app.api.public_assets import public_asset_html

    page = public_asset_html({
        "asset_code": "KBD-0001",
        "category": "Keyboard",
        "make": None,
        "model": "KB216",
        "serial_number": None,
        "connection_type": "Wired",
        "storage_capacity": None,
        "specification": None,
    })
    assert "KBD-0001" in page
    assert "Keyboard" in page
    assert "KB216" in page
    assert "Wired" in page
    assert "Serial Number" not in page
    assert "Status" not in page
    assert "Assigned" not in page


def test_reconciliation_alerts_only_flag_required_missing_serials_and_duplicates():
    from app.api.reconciliation import reconciliation_alerts

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([
            make_asset("LAP-0001", "Laptop", None),
            make_asset("DESK-0001", "Desktop", "DUP-001"),
            make_asset("PHN-0001", "Phone", "DUP-001"),
            make_asset("TAB-0001", "Tablet", None),
            make_asset("PRN-0001", "Printer", None),
        ])
        db.commit()

        result = reconciliation_alerts(db, {"role": "global_admin"})
        alerts = result["alerts"]
        assert result["total_alerts"] == 3
        assert {item["alert_type"] for item in alerts} == {
            "missing_serial_number",
            "duplicate_serial_number",
        }
        assert "TAB-0001" not in {item["asset_code"] for item in alerts}
        assert "PRN-0001" not in {item["asset_code"] for item in alerts}
