from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.assets import router as assets_router
from .api.dashboard import router as dashboard_router
from .api.io_devices import router as io_devices_router
from .api.imports import router as imports_router
from .api.intelligence import router as intelligence_router
from .api.powerbi import router as powerbi_router
from .api.lifecycle import router as lifecycle_router
from .api.inventory import router as inventory_router
from .api.public_assets import router as public_assets_router
from .api.reconciliation import router as reconciliation_router
from .config import get_settings
from .db import database_ready
from .security import READ_ROLES, current_user, require_roles
from .api.users import router as users_router

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(assets_router)
app.include_router(dashboard_router)
app.include_router(io_devices_router)
app.include_router(imports_router)
app.include_router(intelligence_router)
app.include_router(powerbi_router)
app.include_router(lifecycle_router)
app.include_router(inventory_router)
app.include_router(public_assets_router)
app.include_router(reconciliation_router)
app.include_router(users_router)


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/ready")
async def ready():
    ready_state = database_ready()
    return {
        "status": "ready" if ready_state else "not_ready",
        "database": ready_state,
    }


@app.get("/me")
async def me(user: dict[str, str] = Depends(current_user)):
    return user


@app.get("/api/access-check")
async def access_check(user: dict[str, str] = Depends(require_roles(*READ_ROLES))):
    return {"access": "read", "role": user["role"]}


@app.post("/api/admin/access-check")
async def admin_access_check(user: dict[str, str] = Depends(require_roles("admin"))):
    return {"access": "write", "role": user["role"]}
