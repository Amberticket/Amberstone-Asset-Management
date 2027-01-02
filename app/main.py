import logging
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from .config import get_settings
from .database import (
    AssignmentRuleError,
    check_database,
    execute_assignment_procedure,
    execute_read_query,
    upsert_employees,
)
from .graph import fetch_member_users
from .security import require_portal_admin

logger = logging.getLogger(__name__)

settings = get_settings()
app = FastAPI(title="Amberstone Asset Management API", version="0.1.0",
              docs_url=None, redoc_url=None, openapi_url=None)
if settings.cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
        allow_credentials=True, allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"])


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class IssueAssetRequest(StrictRequest):
    asset_id: int = Field(gt=0, alias="assetId")
    employee_id: int = Field(gt=0, alias="employeeId")
    reason: str | None = Field(default=None, max_length=2000)


class CloseAssignmentRequest(StrictRequest):
    closure_action: Literal["RETURN", "SURRENDER"] = Field(alias="closureAction")
    new_asset_status_code: Literal[
        "STOCK", "BACKUP_STOCK", "FRESH_STOCK", "REPAIR", "SCRAP"
    ] = Field(alias="newAssetStatusCode")
    reason: str | None = Field(default=None, max_length=2000)


def _actor_id(admin: dict) -> UUID:
    try:
        return UUID(str(admin["oid"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Invalid administrator identity") from exc


@app.get("/health/live")
def live():
    return {"status": "alive"}


@app.get("/health/ready")
def ready():
    try:
        check_database()
    except Exception as exc:
        logger.exception("Database readiness check failed (exception_type=%s)", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ready", "database": True}


@app.post("/api/admin/directory/sync")
def sync_directory(_admin: dict = Depends(require_portal_admin)):
    try:
        users, received, skipped_non_members = fetch_member_users()
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Microsoft 365 directory unavailable") from exc
    try:
        inserted, updated, skipped_incomplete = upsert_employees(users)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Employee directory database temporarily unavailable") from exc
    return {"status": "completed", "received": received, "member_users": len(users),
        "skipped_non_members": skipped_non_members, "skipped_incomplete": skipped_incomplete,
        "inserted": inserted, "updated": updated,
        "synced_at_utc": datetime.now(timezone.utc).isoformat()}


@app.post("/api/assignments/issue")
def issue_asset(
    request: IssueAssetRequest,
    admin: dict = Depends(require_portal_admin),
):
    actor_id = _actor_id(admin)
    try:
        return execute_assignment_procedure(
            "operations.usp_IssueAsset",
            (request.asset_id, request.employee_id, actor_id, request.reason),
        )
    except AssignmentRuleError as exc:
        raise HTTPException(
            status_code=409,
            detail="Asset could not be issued. Verify asset availability and employee eligibility.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Assignment service temporarily unavailable.",
        ) from exc


@app.post("/api/assignments/{assignment_id}/close")
def close_assignment(
    assignment_id: int,
    request: CloseAssignmentRequest,
    admin: dict = Depends(require_portal_admin),
):
    if assignment_id <= 0:
        raise HTTPException(status_code=422, detail="Assignment ID must be positive")

    actor_id = _actor_id(admin)
    try:
        return execute_assignment_procedure(
            "operations.usp_CloseAssetAssignment",
            (
                assignment_id,
                request.closure_action,
                request.new_asset_status_code,
                actor_id,
                request.reason,
            ),
        )
    except AssignmentRuleError as exc:
        raise HTTPException(
            status_code=409,
            detail="Assignment could not be closed. Verify assignment state and destination status.",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Assignment service temporarily unavailable.",
        ) from exc


@app.get("/api/employees")
def list_employees(
    search: str | None = Query(default=None, max_length=200),
    enabled: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=100000),
    _admin: dict = Depends(require_portal_admin),
):
    clauses = []
    parameters: list = []
    if search:
        clauses.append("(DisplayName LIKE ? OR UserPrincipalName LIKE ? OR WorkEmail LIKE ?)")
        term = f"%{search.strip()}%"
        parameters.extend([term, term, term])
    if enabled is not None:
        clauses.append("IsEnabled = ?")
        parameters.append(1 if enabled else 0)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = """
        SELECT EmployeeId AS employeeId, EntraObjectId AS entraObjectId,
               DisplayName AS displayName, UserPrincipalName AS userPrincipalName,
               WorkEmail AS workEmail, Department AS department,
               JobTitle AS jobTitle, OfficeLocation AS officeLocation,
               IsEnabled AS isEnabled
        FROM core.employees
    """ + where + " ORDER BY DisplayName, EmployeeId OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    parameters.extend([offset, limit])
    try:
        return {"items": execute_read_query(sql, tuple(parameters)), "limit": limit, "offset": offset}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Employee directory temporarily unavailable") from exc


@app.get("/api/assets")
def list_assets(
    search: str | None = Query(default=None, max_length=200),
    status_code: str | None = Query(default=None, alias="statusCode", pattern="^(ACTIVE|STOCK|BACKUP_STOCK|FRESH_STOCK|REPAIR|SCRAP)$"),
    category_code: str | None = Query(default=None, alias="categoryCode", pattern="^(LAP|DESK|TAB|PRN|PHN)$"),
    include_archived: bool = Query(default=False, alias="includeArchived"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=100000),
    _admin: dict = Depends(require_portal_admin),
):
    clauses = []
    parameters: list = []
    if not include_archived:
        clauses.append("a.IsArchived = 0")
    if search:
        clauses.append("(a.AssetCode LIKE ? OR a.Make LIKE ? OR a.Model LIKE ? OR a.SerialNumber LIKE ?)")
        term = f"%{search.strip()}%"
        parameters.extend([term, term, term, term])
    if status_code:
        clauses.append("s.StatusCode = ?")
        parameters.append(status_code)
    if category_code:
        clauses.append("c.CategoryCode = ?")
        parameters.append(category_code)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = """
        SELECT a.AssetId AS assetId, a.AssetCode AS assetCode,
               c.CategoryCode AS categoryCode, c.CategoryName AS categoryName,
               s.StatusCode AS statusCode, s.StatusName AS statusName,
               a.Make AS make, a.Model AS model, a.SerialNumber AS serialNumber,
               a.IsArchived AS isArchived
        FROM core.assets AS a
        INNER JOIN core.asset_categories AS c ON c.CategoryId = a.CategoryId
        INNER JOIN core.asset_statuses AS s ON s.StatusId = a.StatusId
    """ + where + " ORDER BY a.AssetCode OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    parameters.extend([offset, limit])
    try:
        return {"items": execute_read_query(sql, tuple(parameters)), "limit": limit, "offset": offset}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Asset register temporarily unavailable") from exc


@app.get("/api/assignments")
def list_assignments(
    employee_id: int | None = Query(default=None, gt=0, alias="employeeId"),
    asset_id: int | None = Query(default=None, gt=0, alias="assetId"),
    status: Literal["OPEN", "CLOSED"] | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0, le=100000),
    _admin: dict = Depends(require_portal_admin),
):
    clauses = []
    parameters: list = []
    if employee_id is not None:
        clauses.append("aa.EmployeeId = ?")
        parameters.append(employee_id)
    if asset_id is not None:
        clauses.append("aa.AssetId = ?")
        parameters.append(asset_id)
    if status:
        clauses.append("aa.AssignmentStatus = ?")
        parameters.append(status)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = """
        SELECT aa.AssignmentId AS assignmentId, aa.AssetId AS assetId,
               a.AssetCode AS assetCode, c.CategoryCode AS categoryCode,
               a.Make AS make, a.Model AS model, aa.EmployeeId AS employeeId,
               e.DisplayName AS employeeName, e.UserPrincipalName AS employeeUpn,
               aa.AssignmentStatus AS assignmentStatus, aa.IssuedAtUtc AS issuedAtUtc,
               aa.IssuedByEntraObjectId AS issuedByEntraObjectId,
               aa.ClosedAtUtc AS closedAtUtc, aa.ClosedByEntraObjectId AS closedByEntraObjectId,
               aa.ClosureAction AS closureAction, aa.ClosureReason AS closureReason
        FROM operations.asset_assignments AS aa
        INNER JOIN core.assets AS a ON a.AssetId = aa.AssetId
        INNER JOIN core.asset_categories AS c ON c.CategoryId = a.CategoryId
        INNER JOIN core.employees AS e ON e.EmployeeId = aa.EmployeeId
    """ + where + " ORDER BY aa.IssuedAtUtc DESC, aa.AssignmentId DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
    parameters.extend([offset, limit])
    try:
        return {"items": execute_read_query(sql, tuple(parameters)), "limit": limit, "offset": offset}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Assignment history temporarily unavailable") from exc


@app.get("/api/assignments/{assignment_id}/history")
def get_assignment_history(
    assignment_id: int,
    _admin: dict = Depends(require_portal_admin),
):
    if assignment_id <= 0:
        raise HTTPException(status_code=422, detail="Assignment ID must be positive")
    assignment_sql = """
        SELECT aa.AssignmentId AS assignmentId, aa.AssetId AS assetId,
               a.AssetCode AS assetCode, aa.EmployeeId AS employeeId,
               e.DisplayName AS employeeName, e.UserPrincipalName AS employeeUpn,
               aa.AssignmentStatus AS assignmentStatus, aa.IssuedAtUtc AS issuedAtUtc,
               aa.IssuedByEntraObjectId AS issuedByEntraObjectId,
               aa.ClosedAtUtc AS closedAtUtc, aa.ClosedByEntraObjectId AS closedByEntraObjectId,
               aa.ClosureAction AS closureAction, aa.ClosureReason AS closureReason
        FROM operations.asset_assignments AS aa
        INNER JOIN core.assets AS a ON a.AssetId = aa.AssetId
        INNER JOIN core.employees AS e ON e.EmployeeId = aa.EmployeeId
        WHERE aa.AssignmentId = ?
    """
    events_sql = """
        SELECT AssignmentEventId AS eventId, EventType AS eventType,
               EventAtUtc AS eventAtUtc, ActorEntraObjectId AS actorEntraObjectId,
               PreviousAssetStatusId AS previousAssetStatusId,
               NewAssetStatusId AS newAssetStatusId, Reason AS reason
        FROM operations.assignment_events
        WHERE AssignmentId = ?
        ORDER BY EventAtUtc, AssignmentEventId
    """
    try:
        assignments = execute_read_query(assignment_sql, (assignment_id,))
        if not assignments:
            raise HTTPException(status_code=404, detail="Assignment not found")
        events = execute_read_query(events_sql, (assignment_id,))
        return {"assignment": assignments[0], "events": events}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Assignment history temporarily unavailable") from exc
