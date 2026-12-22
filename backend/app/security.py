from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from .config import get_settings

bearer = HTTPBearer(auto_error=False)

ROLE_MAP = {
    "Asset.GlobalAdministrator": "global_admin",
    "Asset.HR.ReadOnly": "hr_read_only",
    "Asset.GM.ReadOnly": "gm_read_only",
}


@lru_cache
def jwks_client() -> PyJWKClient:
    settings = get_settings()
    return PyJWKClient(
        f"https://login.microsoftonline.com/{settings.entra_tenant_id}/discovery/v2.0/keys",
        cache_keys=True,
    )


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="A valid Microsoft Entra access token is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def current_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    settings = get_settings()
    try:
        signing_key = jwks_client().get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.entra_api_audience,
            issuer=f"https://login.microsoftonline.com/{settings.entra_tenant_id}/v2.0",
            options={"require": ["exp", "iat", "iss", "aud", "tid"]},
        )
        if claims.get("tid") != settings.entra_tenant_id:
            raise _unauthorized()
        return claims
    except HTTPException:
        raise
    except Exception:
        raise _unauthorized()


async def current_user(claims: dict[str, Any] = Depends(current_claims)) -> dict[str, str]:
    app_roles = claims.get("roles", [])
    matched = [ROLE_MAP[role] for role in app_roles if role in ROLE_MAP]
    if "global_admin" in matched:
        role = "global_admin"
    elif "hr_read_only" in matched:
        role = "hr_read_only"
    elif "gm_read_only" in matched:
        role = "gm_read_only"
    else:
        raise HTTPException(status_code=403, detail="Your account is not authorised for this portal.")

    return {
        "display_name": claims.get("name") or claims.get("preferred_username") or "Amberstone user",
        "email": claims.get("preferred_username") or claims.get("email") or "",
        "role": role,
    }


def require_roles(*allowed_roles: str):
    async def dependency(user: dict[str, str] = Depends(current_user)) -> dict[str, str]:
        if user["role"] not in allowed_roles:
            raise HTTPException(status_code=403, detail="You do not have permission to perform this action.")
        return user
    return dependency


READ_ROLES = ("global_admin", "hr_read_only", "gm_read_only")
WRITE_ROLES = ("global_admin",)
