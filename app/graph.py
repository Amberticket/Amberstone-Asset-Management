from urllib.parse import urlparse
import requests
from azure.identity import ManagedIdentityCredential
from .config import get_settings

def _managed_identity_token(scope: str) -> str:
    credential = ManagedIdentityCredential()
    try: return credential.get_token(scope).token
    finally: credential.close()

def fetch_member_users() -> tuple[list[dict], int, int]:
    settings = get_settings()
    token = _managed_identity_token(settings.graph_scope)
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    url = (f"{settings.graph_users_url}?$select=id,displayName,userPrincipalName,mail,department,"
           f"jobTitle,officeLocation,accountEnabled,userType&$top={settings.graph_page_size}")
    users, received, skipped = [], 0, 0
    session = requests.Session()
    try:
        for _ in range(settings.graph_max_pages):
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname != "graph.microsoft.com":
                raise RuntimeError("Unexpected Microsoft Graph pagination URL")
            response = session.get(url, headers=headers, timeout=settings.request_timeout_seconds)
            response.raise_for_status()
            payload = response.json()
            page = payload.get("value", [])
            received += len(page)
            for user in page:
                if user.get("userType") == "Member": users.append(user)
                else: skipped += 1
            url = payload.get("@odata.nextLink")
            if not url: return users, received, skipped
        raise RuntimeError("Microsoft Graph pagination exceeded the configured safety limit")
    finally:
        session.close()
