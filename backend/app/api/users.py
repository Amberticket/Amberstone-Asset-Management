import logging
from azure.identity import DefaultAzureCredential
import httpx
from fastapi import APIRouter, Depends, HTTPException
from ..security import ADMIN_EMAIL, require_roles

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin/users", tags=["user management"])

@router.get("")
async def list_microsoft_365_users(_admin: dict[str, str] = Depends(require_roles("admin"))):
    """List enabled internal Microsoft 365 users through the App Service managed identity."""
    try:
        token = DefaultAzureCredential().get_token("https://graph.microsoft.com/.default").token
        headers = {"Authorization": f"Bearer {token}"}
        url = "https://graph.microsoft.com/v1.0/users"
        params = {"$select": "id,displayName,mail,userPrincipalName,jobTitle,userType,accountEnabled", "$filter": "accountEnabled eq true", "$top": "100"}
        people = []
        async with httpx.AsyncClient(timeout=30) as client:
            while url:
                response = await client.get(url, headers=headers, params=params)
                if response.status_code != 200:
                    logger.error("Microsoft Graph directory query failed with HTTP %s", response.status_code)
                    raise HTTPException(status_code=502, detail="Microsoft 365 directory lookup failed. The Asset API managed identity needs Microsoft Graph User.Read.All application permission with admin consent.")
                page = response.json()
                for person in page.get("value", []):
                    if person.get("userType") == "Guest" or not person.get("accountEnabled", True):
                        continue
                    mail = (person.get("mail") or "").strip()
                    upn = (person.get("userPrincipalName") or "").strip()
                    email = next((v for v in (mail, upn) if v.lower().endswith("@amberstoneproperties.in")), mail or upn)
                    if not email:
                        continue
                    people.append({"id": person.get("id"), "name": person.get("displayName") or email, "email": email.lower(), "job_title": person.get("jobTitle"), "access": "Administrator" if email.lower() == ADMIN_EMAIL else "Not assigned"})
                url = page.get("@odata.nextLink")
                params = None
        return sorted(people, key=lambda item: item["name"].lower())
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Microsoft 365 directory lookup failed (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Unable to connect to Microsoft 365. Verify the Asset API managed identity and Graph permission.") from exc
