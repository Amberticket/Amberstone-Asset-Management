from datetime import datetime, timezone
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .config import get_settings
from .database import check_database, upsert_employees
from .graph import fetch_member_users
from .security import require_portal_admin

settings = get_settings()
app = FastAPI(title="Amberstone Asset Management API", version="0.1.0",
              docs_url=None, redoc_url=None, openapi_url=None)
if settings.cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
        allow_credentials=True, allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"])

@app.get("/health/live")
def live():
    return {"status": "alive"}

@app.get("/health/ready")
def ready():
    try: check_database()
    except Exception as exc: raise HTTPException(status_code=503, detail="Database unavailable") from exc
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
