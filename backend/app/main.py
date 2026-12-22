from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .security import READ_ROLES, current_user, require_roles

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/ready")
async def ready():
    # Database readiness will be added with the SQL repository layer.
    return {"status": "not_ready", "database": False, "reason": "Database connection is not configured."}


@app.get("/me")
async def me(user: dict[str, str] = Depends(current_user)):
    return user


@app.get("/api/access-check")
async def access_check(user: dict[str, str] = Depends(require_roles(*READ_ROLES))):
    return {"access": "read", "role": user["role"]}


@app.post("/api/admin/access-check")
async def admin_access_check(user: dict[str, str] = Depends(require_roles("global_admin"))):
    # This route is a security smoke-test endpoint, not a business operation.
    return {"access": "write", "role": user["role"]}
