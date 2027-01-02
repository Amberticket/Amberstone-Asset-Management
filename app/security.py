from functools import lru_cache
from typing import Any
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from .config import get_settings

bearer = HTTPBearer(auto_error=False)

@lru_cache
def _jwks_client(uri: str) -> PyJWKClient:
    return PyJWKClient(uri, cache_keys=True, lifespan=3600)

def authenticated_claims(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> dict[str, Any]:
    settings = get_settings()
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer token required")
    try:
        key = _jwks_client(settings.jwks_uri).get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(credentials.credentials, key.key, algorithms=["RS256"],
            audience=settings.api_audience, issuer=settings.issuer,
            options={"require": ["exp", "iat", "nbf", "oid", "tid", "scp"]})
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired access token") from exc
    if claims.get("tid") != settings.entra_tenant_id:
        raise HTTPException(status_code=401, detail="Invalid tenant")
    if settings.api_scope not in set(str(claims.get("scp", "")).split()):
        raise HTTPException(status_code=403, detail="Required API scope missing")
    return claims

def require_portal_admin(claims: dict[str, Any] = Depends(authenticated_claims)) -> dict[str, Any]:
    if str(claims.get("oid", "")).lower() != get_settings().portal_admin_entra_object_id.lower():
        raise HTTPException(status_code=403, detail="IT administrator access required")
    return claims
