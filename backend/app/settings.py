from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str | None = None
    elevenlabs_api_key: str | None = None

    google_cloud_project: str | None = None
    firestore_database: str | None = None

    cors_origins: str = "*"


settings = Settings()

