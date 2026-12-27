"""Central environment-backed application settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_local_storage_root() -> str:
    """<repo>/storage/resumes, matching the placeholder folders committed in the repo."""
    return str(Path(__file__).resolve().parents[3] / "storage" / "resumes")


class Settings(BaseSettings):
    app_name: str = "Recruitment Automation System API"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/recruitment"
    secret_key: str = "development-only-change-me"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    langfuse_secret_key: str = ""
    langfuse_public_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    azure_storage_connection_string: str = ""
    azure_storage_container: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = ""
    aws_s3_bucket: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    storage_backend: str = "local"  # "local" now; "azure" / "s3" planned
    local_storage_root: str = Field(default_factory=_default_local_storage_root)
    max_upload_size_mb: int = 10
    frontend_url: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
