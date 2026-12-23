import logging
import os
from functools import lru_cache
from typing import Any
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from .config import get_settings

logger = logging.getLogger(__name__)
bearer = HTTPBearer(auto_error=False)

@lru_cache
def jwks_client(token_version: str) -> PyJWKClient:
    settings = get_settings()
    endpoint = "discovery/keys" if token_version == "1.0" else "discovery/v2.0/keys"
    return PyJWKClient(f"https://login.microsoftonline.com/{settings.entra_tenant_id}/{endpoint}", cache_keys=True)

def _unauthorized() -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="A valid Microsoft Entra access token is required.", headers={"WWW-Authenticate": "Bearer"})

def _token_profile(token: str) -> tuple[str, str, str]:
    settings = get_settings()
    unverified = jwt.decode(token, options={"verify_signature": False, "verify_exp": False, "verify_aud": False})
    version = unverified.get("ver")
    configured = settings.entra_api_audience.rstrip("/")
    audience_v1 = configured if configured.startswith("api://") else f"api://{configured}"
    audience_v2 = configured.removeprefix("api://")
    if version == "1.0":
        return f"https://sts.windows.net/{settings.entra_tenant_id}/", audience_v1, "1.0"
    if version == "2.0":
        return f"https://login.microsoftonline.com/{settings.entra_tenant_id}/v2.0", audience_v2, "2.0"
    raise _unauthorized()

async def current_claims(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    settings = get_settings()
    try:
        issuer, audience, version = _token_profile(credentials.credentials)
        key = jwks_client(version).get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(credentials.credentials, key.key, algorithms=["RS256"], audience=audience, issuer=issuer, options={"require": ["exp", "iat", "iss", "aud", "tid"]})
        if claims.get("tid") != settings.entra_tenant_id:
            raise _unauthorized()
        if "access_as_user" not in claims.get("scp", "").split():
            raise HTTPException(status_code=403, detail="The delegated Asset Portal API permission is missing.")
        return claims
    except HTTPException:
        raise
    except jwt.PyJWTError as error:
        logger.warning("Microsoft Entra token validation failed (%s).", type(error).__name__)
        raise _unauthorized()
    except Exception as error:
        logger.error("Microsoft Entra authentication failed (%s).", type(error).__name__)
        raise _unauthorized()

ADMIN_EMAIL = os.getenv("ASSET_ADMIN_EMAIL", "Prajwal.m@amberstoneproperties.in").strip().lower()

async def current_user(claims: dict[str, Any] = Depends(current_claims)) -> dict[str, str]:
    email = (claims.get("preferred_username") or claims.get("upn") or claims.get("email") or claims.get("unique_name") or "").strip().lower()
    if not email or email != ADMIN_EMAIL:
        raise HTTPException(status_code=403, detail="This Microsoft 365 account has not yet been granted Asset Portal access.")
    return {"display_name": claims.get("name") or email, "email": email, "role": "admin"}

def require_roles(*allowed_roles: str):
    async def dependency(user: dict[str, str] = Depends(current_user)) -> dict[str, str]:
        if "admin" not in allowed_roles or user["role"] != "admin":
            raise HTTPException(status_code=403, detail="You do not have permission to perform this action.")
        return user
    return dependency

READ_ROLES = ("admin",)
WRITE_ROLES = ("admin",)
