"""Typed app settings loaded from backend/.env; see .env.example for every key."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_name: str = "CP Calendar Sync"
    environment: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    # Frontend
    frontend_base_url: str = "http://localhost:3000"
    backend_base_url: str = "http://localhost:8000"
    cors_origins: list[str] = ["http://localhost:3000"]

    # Database
    database_url: str = "postgresql+asyncpg://cpcal:cpcal@localhost:5432/cpcal"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Auth / JWT
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    refresh_token_expire_minutes: int = 60 * 24 * 30
    session_cookie_name: str = "cpcal_session"
    refresh_cookie_name: str = "cpcal_refresh"

    # Encryption for stored Google OAuth tokens (Fernet key, 32-byte urlsafe base64)
    token_encryption_key: str = "changemechangemechangemechangeme_"

    # Google OAuth
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/auth/google/callback"
    google_oauth_scopes: list[str] = [
        "openid",
        "email",
        "profile",
        "https://www.googleapis.com/auth/calendar.events",
        "https://www.googleapis.com/auth/calendar.readonly",
    ]

    # Sync
    contest_fetch_interval_seconds: int = 900
    calendar_sync_interval_seconds: int = 900

    # Rate limiting
    rate_limit_default: str = "60/minute"


@lru_cache
def get_settings() -> Settings:
    return Settings()
