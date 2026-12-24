from fastapi import APIRouter, Depends, HTTPException
import httpx

from azure.identity import DefaultAzureCredential

from ..config import get_settings
from ..security import READ_ROLES, require_roles

router = APIRouter(prefix="/api/reports/powerbi", tags=["Power BI"])


@router.get("/embed-config")
def powerbi_embed_config(_user: dict[str, str] = Depends(require_roles(*READ_ROLES))):
    """Generate a short-lived Power BI embed token using the App Service managed identity."""
    settings = get_settings()
    if not settings.powerbi_workspace_id or not settings.powerbi_report_id:
        raise HTTPException(status_code=503, detail="Power BI workspace/report IDs have not been configured.")
    credential = None
    try:
        credential = DefaultAzureCredential(
            managed_identity_client_id=settings.azure_managed_identity_client_id or None
        )
        access_token = credential.get_token("https://analysis.windows.net/powerbi/api/.default").token
        headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
        base = "https://api.powerbi.com/v1.0/myorg"
        with httpx.Client(timeout=20.0) as client:
            report_response = client.get(
                f"{base}/groups/{settings.powerbi_workspace_id}/reports/{settings.powerbi_report_id}",
                headers=headers,
            )
            if report_response.status_code >= 400:
                raise HTTPException(status_code=502, detail="Power BI report lookup failed. Check managed identity permissions and workspace/report IDs.")
            report = report_response.json()
            token_response = client.post(
                f"{base}/groups/{settings.powerbi_workspace_id}/reports/{settings.powerbi_report_id}/GenerateToken",
                headers=headers,
                json={"accessLevel": "View"},
            )
            if token_response.status_code >= 400:
                raise HTTPException(status_code=502, detail="Power BI embed token generation failed. Check tenant settings and report permissions.")
            token = token_response.json()
        return {
            "report_id": report["id"],
            "embed_url": report["embedUrl"],
            "embed_token": token["token"],
            "expiration": token.get("expiration"),
            "token_type": "Embed",
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Power BI managed identity is not ready: {type(exc).__name__}.") from exc
    finally:
        if credential is not None:
            credential.close()
