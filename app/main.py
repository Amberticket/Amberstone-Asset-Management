from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from .config import get_settings
from .database import (
    AssignmentRuleError,
    check_database,
    execute_assignment_procedure,
    upsert_employees,
)
from .graph import fetch_member_users
from .security import require_portal_admin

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
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ready", "database": True}


@app.post("/api/admin/directory/sync")
def sync_directory(_admin: dict = Depends(require_portal_admin)):
    try:
        users, received, skipped_non_members = fetch_member_users()
        inserted, updated, skipped_incomplete = upsert_employees(users)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Directory synchronisation failed") from exc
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
