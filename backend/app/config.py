from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Amberstone Asset Management API"
    environment: str = "development"
    entra_tenant_id: str = ""
    entra_api_audience: str = ""
    cors_origins: str = "http://localhost:5173"
    database_url: str = ""
    public_asset_base_url: str = ""
    sharepoint_drive_id: str = ""
    sharepoint_item_id: str = ""
    powerbi_workspace_id: str = ""
    powerbi_report_id: str = ""
    azure_managed_identity_client_id: str = ""
    asset_model_storage_host: str = ""

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
