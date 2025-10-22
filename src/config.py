"""Application settings loaded from environment variables."""
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration object."""

    # Instagram Graph configuration
    instagram_verify_token: str
    instagram_graph_version: str = "v21.0"
    instagram_page_access_token: Optional[str] = None
    instagram_ig_user_id: Optional[str] = None
    instagram_graph_base_url: str = "https://graph.facebook.com"

    # API server configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Database configuration
    database_url: str
    database_echo: bool = False

    # Logging
    log_level: str = "INFO"
    log_dir: str = "logs"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
