import asyncio
import logging
import os
import time

from azure.identity import DefaultAzureCredential, ManagedIdentityCredential
import jwt

from ..config import get_settings
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from ..security import require_roles

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin/users", tags=["employee directory"])

_DIRECTORY_CACHE_SECONDS = 300
_directory_cache: tuple[float, list[dict[str, str | None]]] | None = None
_directory_lock = asyncio.Lock()


def _map_graph_users(graph_users: list[dict]) -> list[dict[str, str | None]]:
    """Apply the same employee identity fallback used by the VMS directory."""
    people: list[dict[str, str | None]] = []
    for person in graph_users:
        if person.get("userType") == "Guest" or not person.get("accountEnabled", True):
            continue
        mail = (person.get("mail") or "").strip()
        upn = (person.get("userPrincipalName") or "").strip()
        company_email = next(
            (value for value in (mail, upn) if value.lower().endswith("@amberstoneproperties.in")),
            None,
        )
        email = company_email or mail or upn
        if not email:
            continue
        people.append({
            "id": person.get("id"),
            "name": person.get("displayName") or email,
            "email": email.lower(),
            "employee_id": person.get("employeeId"),
            "job_title": person.get("jobTitle"),
            "department": person.get("department"),
        })
    return people


def _graph_error(response: httpx.Response) -> tuple[str, str]:
    try:
        error = response.json().get("error", {})
    except (ValueError, AttributeError):
        error = {}
    code = str(error.get("code") or "UnknownGraphError")
    request_id = response.headers.get("request-id") or response.headers.get("client-request-id") or "not supplied"
    return code, request_id


async def _get_graph_page(client: httpx.AsyncClient, url: str, headers: dict[str, str], params: dict | None):
    for attempt in range(3):
        response = await client.get(url, headers=headers, params=params)
        if response.status_code not in (429, 503, 504) or attempt == 2:
            return response
        retry_after = response.headers.get("Retry-After", "")
        try:
            delay = min(max(int(retry_after), 1), 5)
        except ValueError:
            delay = attempt + 1
        await asyncio.sleep(delay)
    raise RuntimeError("Microsoft Graph retry loop ended unexpectedly.")


@router.get("")
async def list_microsoft_365_users(
    refresh: bool = Query(default=False, description="Bypass the short-lived directory cache and query Microsoft Graph."),
    _admin: dict[str, str] = Depends(require_roles("admin")),
):
    """List enabled tenant members for asset assignment; never creates portal accounts."""
    global _directory_cache
    now = time.monotonic()
    if not refresh and _directory_cache and now - _directory_cache[0] < _DIRECTORY_CACHE_SECONDS:
        return _directory_cache[1]

    async with _directory_lock:
        now = time.monotonic()
        if not refresh and _directory_cache and now - _directory_cache[0] < _DIRECTORY_CACHE_SECONDS:
            return _directory_cache[1]

        credential = None
        try:
            # In App Service, select the system-assigned managed identity explicitly.
            # DefaultAzureCredential can select another credential source when present.
            if os.getenv("WEBSITE_INSTANCE_ID"):
                settings = get_settings()
                credential = ManagedIdentityCredential(
                    client_id=settings.azure_managed_identity_client_id or None
                )
            else:
                credential = DefaultAzureCredential()
            token = await asyncio.to_thread(
                credential.get_token, "https://graph.microsoft.com/.default"
            )
            # Test credentials and non-JWT token providers may return opaque values.
            # Diagnostics must never prevent the Graph request itself.
            try:
                token_claims = jwt.decode(
                    token.token,
                    options={"verify_signature": False, "verify_aud": False, "verify_exp": False},
                )
            except jwt.PyJWTError:
                token_claims = {}
            graph_roles = token_claims.get("roles", [])
            graph_oid = token_claims.get("oid", "unknown")
            logger.info(
                "Graph app token identity diagnostics: oid=%s roles=%s audience=%s",
                graph_oid, graph_roles, token_claims.get("aud", "unknown"),
            )
            headers = {"Authorization": f"Bearer {token.token}"}
            url = "https://graph.microsoft.com/v1.0/users"
            params = {
                "$select": "id,displayName,mail,userPrincipalName,employeeId,jobTitle,department,userType,accountEnabled",
                "$filter": "accountEnabled eq true",
                "$top": "100",
            }
            graph_users: list[dict] = []
            timeout = httpx.Timeout(20.0, connect=10.0)
            limits = httpx.Limits(max_connections=5, max_keepalive_connections=2)
            async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
                while url:
                    response = await _get_graph_page(client, url, headers, params)
                    if response.status_code != 200:
                        code, request_id = _graph_error(response)
                        logger.error(
                            "Microsoft Graph directory request failed: status=%s code=%s request_id=%s",
                            response.status_code, code, request_id,
                        )
                        if response.status_code in (401, 403):
                            detail = (
                                "Microsoft Graph denied the Asset API managed identity. "
                                "Verify Microsoft Graph User.Read.All application permission "
                                "and admin consent for the amberstone-asset-api managed identity. "
                                f"Graph error: {code}; request ID: {request_id}. "
                                f"Token object ID: {graph_oid}; application roles: {graph_roles}."
                            )
                        elif response.status_code == 429:
                            detail = (
                                "Microsoft Graph is throttling the employee directory request. "
                                f"Please retry shortly. Graph request ID: {request_id}."
                            )
                        else:
                            detail = (
                                "Microsoft Graph could not return the employee directory. "
                                f"HTTP {response.status_code}; Graph error: {code}; request ID: {request_id}."
                            )
                        raise HTTPException(status_code=502, detail=detail)

                    page = response.json()
                    graph_users.extend(page.get("value", []))
                    next_url = page.get("@odata.nextLink")
                    if next_url and not next_url.startswith("https://graph.microsoft.com/"):
                        raise HTTPException(status_code=502, detail="Microsoft Graph returned an unexpected paging URL.")
                    url = next_url
                    params = None

            people = _map_graph_users(graph_users)
            people.sort(key=lambda item: (item["name"] or "").casefold())
            _directory_cache = (time.monotonic(), people)
            logger.info("Microsoft 365 employee directory refreshed successfully: employees=%s", len(people))
            return people
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("Microsoft Graph directory refresh failed: error_type=%s", type(exc).__name__)
            raise HTTPException(
                status_code=502,
                detail=(
                    "Unable to connect to Microsoft 365. Check the Asset API managed identity, "
                    "Graph User.Read.All application permission, and App Service outbound connectivity."
                ),
            ) from exc
        finally:
            if credential is not None:
                await asyncio.to_thread(credential.close)
