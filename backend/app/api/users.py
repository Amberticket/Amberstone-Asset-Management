import asyncio
import logging
import time

from azure.identity import DefaultAzureCredential
import httpx
from fastapi import APIRouter, Depends, HTTPException
from ..security import require_roles

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin/users", tags=["employee directory"])

# The employee directory changes infrequently; cache it to avoid a Graph call for
# every form mount and coalesce concurrent requests into one Graph lookup.
_DIRECTORY_CACHE_SECONDS = 300
_directory_cache: tuple[float, list[dict[str, str | None]]] | None = None
_directory_lock = asyncio.Lock()


@router.get("")
async def list_microsoft_365_users(_admin: dict[str, str] = Depends(require_roles("admin"))):
    """List enabled internal employees from Microsoft 365 for asset assignment."""
    global _directory_cache
    now = time.monotonic()
    if _directory_cache and now - _directory_cache[0] < _DIRECTORY_CACHE_SECONDS:
        return _directory_cache[1]

    async with _directory_lock:
        now = time.monotonic()
        if _directory_cache and now - _directory_cache[0] < _DIRECTORY_CACHE_SECONDS:
            return _directory_cache[1]
        try:
            token = DefaultAzureCredential().get_token("https://graph.microsoft.com/.default").token
            headers = {"Authorization": f"Bearer {token}"}
            url = "https://graph.microsoft.com/v1.0/users"
            params = {
                "$select": "id,displayName,mail,userPrincipalName,employeeId,jobTitle,department,userType,accountEnabled",
                "$filter": "accountEnabled eq true",
                "$top": "100",
            }
            people: list[dict[str, str | None]] = []
            timeout = httpx.Timeout(20.0, connect=10.0)
            limits = httpx.Limits(max_connections=5, max_keepalive_connections=2)
            async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
                while url:
                    response = await client.get(url, headers=headers, params=params)
                    if response.status_code != 200:
                        logger.error("Microsoft Graph directory query failed with HTTP %s", response.status_code)
                        raise HTTPException(
                            status_code=502,
                            detail="Microsoft 365 directory lookup failed. The Asset API managed identity needs Microsoft Graph User.Read.All application permission with admin consent.",
                        )
                    page = response.json()
                    for person in page.get("value", []):
                        if person.get("userType") == "Guest" or not person.get("accountEnabled", True):
                            continue
                        mail = (person.get("mail") or "").strip()
                        upn = (person.get("userPrincipalName") or "").strip()
                        email = next(
                            (value for value in (mail, upn) if value.lower().endswith("@amberstoneproperties.in")),
                            "",
                        )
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
                    url = page.get("@odata.nextLink")
                    params = None
            people.sort(key=lambda item: (item["name"] or "").lower())
            _directory_cache = (time.monotonic(), people)
            return people
        except HTTPException:
            raise
        except Exception as exc:
            logger.error("Microsoft Graph directory lookup failed (%s)", type(exc).__name__)
            raise HTTPException(
                status_code=502,
                detail="Unable to connect to Microsoft 365. Verify the Asset API managed identity and Graph permission.",
            ) from exc
