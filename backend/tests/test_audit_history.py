import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("ENTRA_TENANT_ID", "00000000-0000-0000-0000-000000000001")
os.environ.setdefault("ENTRA_API_AUDIENCE", "api://asset-management-tests")

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base
from app.models import AuditEvent
from app.api.lifecycle import audit_events
from app.security import READ_ROLES


def test_history_returns_before_after_snapshots_for_read_only_roles():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(AuditEvent(
            id="event-0001",
            actor_email="admin@example.com",
            action="employee.details_updated",
            entity_type="employee",
            entity_id="asset-0001",
            before_json='{"employee_name":"Old Name","employee_id":"EMP-007"}',
            after_json='{"employee_name":"New Name","employee_id":"EMP-007","asset_code":"LAP-0001"}',
        ))
        db.commit()

        result = audit_events(
            entity_id=None,
            entity_type="employee",
            action=None,
            actor=None,
            search="New Name",
            date_from=None,
            date_to=None,
            limit=200,
            offset=0,
            db=db,
            _user={"role": "hr_read_only"},
        )

        assert len(result) == 1
        assert result[0]["action"] == "employee.details_updated"
        assert result[0]["before"]["employee_name"] == "Old Name"
        assert result[0]["after"]["employee_name"] == "New Name"
        assert result[0]["after"]["asset_code"] == "LAP-0001"


def test_history_read_access_includes_hr_and_gm_but_not_write_roles():
    assert "hr_read_only" in READ_ROLES
    assert "gm_read_only" in READ_ROLES
    assert READ_ROLES == ("global_admin", "hr_read_only", "gm_read_only")
