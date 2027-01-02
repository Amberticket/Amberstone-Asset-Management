import os

os.environ.setdefault("ENTRA_TENANT_ID", "e3013cd3-9ae1-48db-b437-30ca88047a61")
os.environ.setdefault("PORTAL_ADMIN_ENTRA_OBJECT_ID", "8a6f17c5-331e-471f-bb27-9af443a5bcac")
os.environ.setdefault("SQL_SERVER", "amberstone-assets-sql.database.windows.net")
os.environ.setdefault("SQL_DATABASE", "amberstoneassetsdb")

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main
from app.main import app
from app.database import AssignmentRuleError
from app.security import require_portal_admin

client = TestClient(app)
ADMIN_OID = "8a6f17c5-331e-471f-bb27-9af443a5bcac"


def test_liveness_does_not_require_database():
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_directory_sync_returns_counts_for_authorized_admin(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    monkeypatch.setattr(main, "fetch_member_users",
        lambda: ([{"id": "employee-1"}, {"id": "employee-2"}], 3, 1))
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
    monkeypatch.setattr(main, "fetch_member_users",
        lambda: (_ for _ in ()).throw(AssertionError("Graph must not be called")))
    try:
        response = client.post("/api/admin/directory/sync")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 403


def test_directory_sync_reports_upstream_failure(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    monkeypatch.setattr(main, "fetch_member_users",
        lambda: (_ for _ in ()).throw(RuntimeError("Graph unavailable")))
    monkeypatch.setattr(main, "upsert_employees",
        lambda users: (_ for _ in ()).throw(AssertionError("SQL must not run")))
    try:
        response = client.post("/api/admin/directory/sync")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 502
    assert response.json() == {"detail": "Microsoft 365 directory unavailable"}


def test_issue_endpoint_uses_token_actor_and_calls_issue_procedure(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    calls = []
    monkeypatch.setattr(main, "execute_assignment_procedure",
        lambda procedure, parameters: calls.append((procedure, parameters)) or {"AssignmentId": 12})
    try:
        response = client.post("/api/assignments/issue",
            json={"assetId": 5, "employeeId": 8, "reason": "New joiner"})
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 200
    assert response.json() == {"AssignmentId": 12}
    assert calls[0][0] == "operations.usp_IssueAsset"
    assert calls[0][1][0:2] == (5, 8)
    assert str(calls[0][1][2]) == ADMIN_OID


def test_close_endpoint_uses_token_actor_and_calls_close_procedure(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    calls = []
    monkeypatch.setattr(main, "execute_assignment_procedure",
        lambda procedure, parameters: calls.append((procedure, parameters)) or {"AssignmentStatus": "CLOSED"})
    try:
        response = client.post("/api/assignments/23/close",
            json={"closureAction": "SURRENDER", "newAssetStatusCode": "SCRAP", "reason": "Beyond repair"})
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 200
    assert response.json() == {"AssignmentStatus": "CLOSED"}
    assert calls[0][0] == "operations.usp_CloseAssetAssignment"
    assert calls[0][1][0:3] == (23, "SURRENDER", "SCRAP")
    assert str(calls[0][1][3]) == ADMIN_OID


def test_assignment_endpoints_deny_non_admin(monkeypatch):
    def deny():
        raise HTTPException(status_code=403, detail="IT administrator access required")
    app.dependency_overrides[require_portal_admin] = deny
    monkeypatch.setattr(main, "execute_assignment_procedure",
        lambda *args: (_ for _ in ()).throw(AssertionError("SQL must not run")))
    try:
        issue = client.post("/api/assignments/issue", json={"assetId": 5, "employeeId": 8})
        close = client.post("/api/assignments/23/close",
            json={"closureAction": "RETURN", "newAssetStatusCode": "STOCK"})
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert issue.status_code == 403
    assert close.status_code == 403


def test_issue_endpoint_rejects_caller_supplied_actor():
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    try:
        response = client.post("/api/assignments/issue",
            json={"assetId": 5, "employeeId": 8, "actorEntraObjectId": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"})
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 422


def test_assignment_endpoint_rejects_invalid_status():
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    try:
        response = client.post("/api/assignments/23/close",
            json={"closureAction": "RETURN", "newAssetStatusCode": "ACTIVE"})
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 422


def test_assignment_rule_failure_returns_conflict(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    monkeypatch.setattr(main, "execute_assignment_procedure",
        lambda *args: (_ for _ in ()).throw(AssignmentRuleError("not issuable")))
    try:
        response = client.post("/api/assignments/issue", json={"assetId": 5, "employeeId": 8})
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 409


def test_assignment_infrastructure_failure_returns_service_unavailable(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    monkeypatch.setattr(main, "execute_assignment_procedure",
        lambda *args: (_ for _ in ()).throw(RuntimeError("SQL unavailable")))
    try:
        response = client.post("/api/assignments/issue", json={"assetId": 5, "employeeId": 8})
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 503


def test_read_endpoints_are_admin_only(monkeypatch):
    def deny():
        raise HTTPException(status_code=403, detail="IT administrator access required")
    app.dependency_overrides[require_portal_admin] = deny
    monkeypatch.setattr(main, "execute_read_query",
        lambda *args: (_ for _ in ()).throw(AssertionError("SQL must not run")))
    try:
        responses = [
            client.get("/api/employees"),
            client.get("/api/assets"),
            client.get("/api/assignments"),
            client.get("/api/assignments/1/history"),
        ]
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert [r.status_code for r in responses] == [403, 403, 403, 403]


def test_employee_lookup_uses_bound_search_and_paging(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    calls = []
    monkeypatch.setattr(main, "execute_read_query",
        lambda sql, params: calls.append((sql, params)) or [{"employeeId": 4}])
    try:
        response = client.get("/api/employees?search=Amber&enabled=true&limit=20&offset=10")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 200
    assert response.json()["items"] == [{"employeeId": 4}]
    sql, params = calls[0]
    assert "DisplayName LIKE ?" in sql
    assert params == ("%Amber%", "%Amber%", "%Amber%", 1, 10, 20)


def test_asset_lookup_filters_and_excludes_archived_by_default(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    calls = []
    monkeypatch.setattr(main, "execute_read_query",
        lambda sql, params: calls.append((sql, params)) or [])
    try:
        response = client.get("/api/assets?statusCode=FRESH_STOCK&categoryCode=LAP&limit=5")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 200
    sql, params = calls[0]
    assert "a.IsArchived = 0" in sql
    assert params == ("FRESH_STOCK", "LAP", 0, 5)


def test_assignment_history_list_filters_and_paginates(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    calls = []
    monkeypatch.setattr(main, "execute_read_query",
        lambda sql, params: calls.append((sql, params)) or [{"assignmentId": 12}])
    try:
        response = client.get("/api/assignments?employeeId=8&status=CLOSED&limit=10&offset=20")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 200
    assert response.json()["items"] == [{"assignmentId": 12}]
    assert calls[0][1] == (8, "CLOSED", 20, 10)


def test_assignment_history_detail_returns_events(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    calls = []
    def read(sql, params):
        calls.append((sql, params))
        return [{"assignmentId": 12}] if len(calls) == 1 else [{"eventType": "ISSUE"}]
    monkeypatch.setattr(main, "execute_read_query", read)
    try:
        response = client.get("/api/assignments/12/history")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 200
    assert response.json() == {"assignment": {"assignmentId": 12}, "events": [{"eventType": "ISSUE"}]}
    assert calls == [(calls[0][0], (12,)), (calls[1][0], (12,))]


def test_assignment_history_detail_returns_not_found(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    monkeypatch.setattr(main, "execute_read_query", lambda *args: [])
    try:
        response = client.get("/api/assignments/999/history")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 404


def test_read_endpoint_rejects_invalid_filters():
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    try:
        response = client.get("/api/assets?statusCode=UNKNOWN")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 422


def test_directory_sync_reports_database_failure_as_service_unavailable(monkeypatch):
    app.dependency_overrides[require_portal_admin] = lambda: {"oid": ADMIN_OID}
    monkeypatch.setattr(main, "fetch_member_users",
        lambda: ([{"id": "employee-1", "userType": "Member"}], 1, 0))
    monkeypatch.setattr(main, "upsert_employees",
        lambda users: (_ for _ in ()).throw(RuntimeError("SQL unavailable")))
    try:
        response = client.post("/api/admin/directory/sync")
    finally:
        app.dependency_overrides.pop(require_portal_admin, None)
    assert response.status_code == 503
    assert response.json() == {"detail": "Employee directory database temporarily unavailable"}
