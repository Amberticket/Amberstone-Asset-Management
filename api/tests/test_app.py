import os

os.environ.setdefault("ENTRA_TENANT_ID", "e3013cd3-9ae1-48db-b437-30ca88047a61")
os.environ.setdefault("PORTAL_ADMIN_ENTRA_OBJECT_ID", "8a6f17c5-331e-471f-bb27-9af443a5bcac")
os.environ.setdefault("SQL_SERVER", "amberstone-assets-sql.database.windows.net")
os.environ.setdefault("SQL_DATABASE", "amberstoneassetsdb")

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main
from app.main import app
from app.security import require_portal_admin

client = TestClient(app)


def test_liveness_does_not_require_database():
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_directory_sync_returns_counts_for_authorized_admin(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {
        "oid": "8a6f17c5-331e-471f-bb27-9af443a5bcac"
    }
    monkeypatch.setattr(
        main, "fetch_member_users",
        lambda: ([{"id": "employee-1"}, {"id": "employee-2"}], 3, 1),
    )
    monkeypatch.setattr(main, "upsert_employees", lambda users: (1, 1, 0))
    try:
        response = client.post("/api/admin/directory/sync")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["received"] == 3
    assert payload["member_users"] == 2
    assert payload["skipped_non_members"] == 1
    assert payload["skipped_incomplete"] == 0
    assert payload["inserted"] == 1
    assert payload["updated"] == 1
    assert payload["synced_at_utc"].endswith("+00:00")


def test_directory_sync_denies_non_admin(monkeypatch):
    def deny():
        raise HTTPException(status_code=403, detail="IT administrator access required")

    app.dependency_overrides[require_portal_admin] = deny
    monkeypatch.setattr(
        main, "fetch_member_users",
        lambda: (_ for _ in ()).throw(AssertionError("Graph must not be called")),
    )
    try:
        response = client.post("/api/admin/directory/sync")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)

    assert response.status_code == 403


def test_directory_sync_reports_upstream_failure(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {
        "oid": "8a6f17c5-331e-471f-bb27-9af443a5bcac"
    }
    monkeypatch.setattr(
        main, "fetch_member_users",
        lambda: (_ for _ in ()).throw(RuntimeError("Graph unavailable")),
    )
    monkeypatch.setattr(
        main, "upsert_employees",
        lambda users: (_ for _ in ()).throw(AssertionError("SQL must not run")),
    )
    try:
        response = client.post("/api/admin/directory/sync")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)

    assert response.status_code == 502
    assert response.json() == {"detail": "Directory synchronisation failed"}
