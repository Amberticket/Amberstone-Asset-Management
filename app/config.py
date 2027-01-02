from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")
    entra_tenant_id: str
    portal_admin_entra_object_id: str
    sql_server: str
    sql_database: str
    api_audience: str = "api://2029ed62-b251-4420-b73d-205541ef2102"
    api_scope: str = "access_as_user"
    sql_driver: str = "ODBC Driver 18 for SQL Server"
    cors_allowed_origins: str = ""
    graph_scope: str = "https://graph.microsoft.com/.default"
    graph_users_url: str = "https://graph.microsoft.com/v1.0/users"
    graph_page_size: int = 999
    graph_max_pages: int = 1000
    request_timeout_seconds: int = 30
    @property
    def issuer(self): return f"https://login.microsoftonline.com/{self.entra_tenant_id}/v2.0"
    @property
    def jwks_uri(self): return f"https://login.microsoftonline.com/{self.entra_tenant_id}/discovery/v2.0/keys"
    @property
    def cors_origins(self):
        return [x.strip() for x in self.cors_allowed_origins.split(",") if x.strip()]

@lru_cache
def get_settings() -> Settings:
    return Settings()
