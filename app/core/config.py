from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    APP_NAME: str = "FinTrack API"
    # Literal ensures a typo like APP_ENV=prod raises a clear validation error
    # rather than silently locking down CORS and disabling SQL echo.
    APP_ENV: Literal["development", "production"] = "development"

    # Database
    DATABASE_URL: str = "sqlite:///./fintrack.db"

    # Security
    SECRET_KEY: str = "insecure-default-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # CORS — set in production to restrict cross-origin requests
    # Example: ALLOWED_ORIGINS='["https://app.example.com","https://admin.example.com"]'
    ALLOWED_ORIGINS: list[str] = []

    # Seed admin (used by scripts/seed.py only)
    ADMIN_EMAIL: str = "admin@fintrack.local"
    ADMIN_PASSWORD: str = "change-me"

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    """Cached settings — only parsed once per process."""
    return Settings()
