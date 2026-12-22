import os
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("ENTRA_TENANT_ID", "00000000-0000-0000-0000-000000000001")
os.environ.setdefault("ENTRA_API_AUDIENCE", "api://asset-management-tests")

from app.db import Base
from app.models import AuditEvent, IODevice
from app.api.io_devices import update_io_device
from app.schemas import IODeviceUpdate


def make_device(db: Session) -> IODevice:
    device = IODevice(
        id="io-device-0001",
        asset_code="KBD-0001",
        device_category="keyboard",
        model="K120",
        connection_type="Wired",
        status="stock",
    )
    db.add(device)
    db.commit()
    return device


def test_io_device_edit_records_before_and_after_audit():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        device = make_device(db)
        result = update_io_device(
            device_id=device.id,
            payload=IODeviceUpdate(model="K270", connection_type="Wireless"),
            db=db,
            user={"email": "admin@example.com"},
        )
        event = db.query(AuditEvent).filter_by(action="io_device.updated").one()
        assert result.model == "K270"
        assert event.actor_email == "admin@example.com"
        assert '"model": "K120"' in event.before_json
        assert '"model": "K270"' in event.after_json


def test_io_device_edit_rejects_fields_not_allowed_for_keyboard():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        device = make_device(db)
        with pytest.raises(HTTPException) as error:
            update_io_device(
                device_id=device.id,
                payload=IODeviceUpdate(make="Logitech"),
                db=db,
                user={"email": "admin@example.com"},
            )
        assert error.value.status_code == 422
