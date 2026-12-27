from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_SECRET_MARKERS = ("dev-only", "change-before-production", "local-development")


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "TRADEWISE API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "test", "staging", "production"] = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    # SQLite default for local dev; switch directly to postgresql+asyncpg://... for Postgres.
    DATABASE_URL: str = "sqlite+aiosqlite:///./tradewise_dev.db"
    DB_ECHO: bool = False

    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    FRONTEND_APP_URL: str = "http://localhost:5173"

    # Authentication & Cookie Security
    APP_SECRET_KEY: str = "dev-only-change-before-production-minimum-32-chars"
    SESSION_COOKIE_NAME: str = "tradewise_session"
    CSRF_COOKIE_NAME: str = "tradewise_csrf"
    SESSION_TTL_DAYS: int = 7
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    EMAIL_VERIFICATION_TTL_HOURS: int = 24
    PASSWORD_RESET_TTL_MINUTES: int = 30
    RATE_LIMIT_ENABLED: bool = True

    # Email Delivery (honest local outbox vs unconfigured vs SMTP)
    EMAIL_MODE: Literal["local_outbox", "unconfigured", "smtp"] = "local_outbox"
    EMAIL_DEV_OUTBOX_PATH: str = ".dev_outbox.jsonl"
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_TLS: bool = True

    # Phase 1 uses explicitly labelled sample datasets only.
    IN_MARKET_PROVIDER: Literal["sample"] = "sample"
    US_MARKET_PROVIDER: Literal["sample"] = "sample"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                parsed = json.loads(stripped)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_security(self) -> Settings:
        if self.ENVIRONMENT in {"staging", "production"}:
            lowered = self.APP_SECRET_KEY.lower()
            if len(self.APP_SECRET_KEY) < 32 or any(m in lowered for m in _INSECURE_SECRET_MARKERS):
                raise ValueError(
                    "APP_SECRET_KEY must be a strong random secret (>=32 chars) in staging/prod."
                )
            if not self.COOKIE_SECURE:
                raise ValueError("COOKIE_SECURE must be True in staging/production environments.")
            if self.EMAIL_MODE == "local_outbox":
                raise ValueError("EMAIL_MODE=local_outbox is not permitted in staging/production.")
        return self

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    @property
    def database_dialect(self) -> str:
        if self.DATABASE_URL.startswith("postgresql"):
            return "postgresql"
        if self.DATABASE_URL.startswith("sqlite"):
            return "sqlite"
        return self.DATABASE_URL.split(":", maxsplit=1)[0]

    @property
    def dev_outbox_enabled(self) -> bool:
        return self.ENVIRONMENT in {"development", "test"} and self.EMAIL_MODE == "local_outbox"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
