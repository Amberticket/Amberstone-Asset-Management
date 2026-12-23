import logging
from azure.identity import DefaultAzureCredential
import httpx
from fastapi import APIRouter, Depends, HTTPException
from ..security import require_roles

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin/users", tags=["employee directory"])


@router.get("")
async def list_microsoft_365_users(_admin: dict[str, str] = Depends(require_roles("admin"))):
    """List enabled internal employees from Microsoft 365 for asset assignment."""
    try:
        token = DefaultAzureCredential().get_token("https://graph.microsoft.com/.default").token
        headers = {"Authorization": f"Bearer {token}"}
        url = "https://graph.microsoft.com/v1.0/users"
        params = {
            "$select": "id,displayName,mail,userPrincipalName,employeeId,jobTitle,department,userType,accountEnabled",
            "$filter": "accountEnabled eq true",
            "$top": "100",
        }
        people = []
        async with httpx.AsyncClient(timeout=30) as client:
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
        return sorted(people, key=lambda item: item["name"].lower())
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Microsoft Graph directory lookup failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Microsoft 365. Verify the Asset API managed identity and Graph permission.",
        ) from exc
