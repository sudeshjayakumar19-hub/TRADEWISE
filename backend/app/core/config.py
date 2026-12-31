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

    # Market data licensing & provider selection (Phase 2 M1.1)
    # Default remains strictly 'sample' to preserve Phase 1 and prevent unauthorized redistribution.
    DATA_LICENSE_MODE: Literal["sample", "personal_single_user", "commercial_licensed"] = "sample"
    PERSONAL_DATA_OWNER_EMAIL: str | None = None
    IN_MARKET_PROVIDER: Literal["sample", "upstox_personal", "commercial_in"] = "sample"
    US_MARKET_PROVIDER: Literal["sample", "alpaca_personal", "commercial_us"] = "sample"
    COMMERCIAL_IN_LICENSE_CONFIRMED: bool = False
    COMMERCIAL_US_LICENSE_CONFIRMED: bool = False

    # Separate Fundamentals provider routing & licensing (Phase 2 M2.2)
    # Default remains strictly 'sample' until explicitly configured.
    IN_FUNDAMENTALS_PROVIDER: Literal[
        "sample",
        "upstox_personal_fundamentals",
        "commercial_in_fundamentals",
    ] = "sample"
    US_FUNDAMENTALS_PROVIDER: Literal[
        "sample",
        "sec_edgar",
        "commercial_us_fundamentals",
    ] = "sample"
    SEC_EDGAR_USER_AGENT: str | None = None
    SEC_EDGAR_BASE_URL: str = "https://data.sec.gov"
    SEC_EDGAR_TICKERS_URL: str = "https://www.sec.gov/files/company_tickers.json"
    SEC_EDGAR_RATE_LIMIT_RPS: float = 8.0
    FUNDAMENTALS_CACHE_TTL_SECONDS: int = 3600
    FUNDAMENTALS_STALE_DAYS: int = 180

    # Backend-only provider credentials (populated via backend/.env in M1.3+; never exposed)
    UPSTOX_API_KEY: str | None = None
    UPSTOX_API_SECRET: str | None = None
    UPSTOX_REDIRECT_URI: str | None = None
    UPSTOX_BASE_URL: str = "https://api.upstox.com"
    ALPACA_API_KEY_ID: str | None = None
    ALPACA_API_SECRET_KEY: str | None = None
    ALPACA_OAUTH_CLIENT_ID: str | None = None
    ALPACA_OAUTH_CLIENT_SECRET: str | None = None
    ALPACA_OAUTH_REDIRECT_URI: str | None = None
    ALPACA_OAUTH_AUTHORIZE_URL: str = "https://app.alpaca.markets/oauth/authorize"
    ALPACA_OAUTH_TOKEN_URL: str = "https://api.alpaca.markets/oauth/token"
    ALPACA_OAUTH_SCOPE: str = "data"
    ALPACA_DATA_FEED: Literal["iex", "sip", "delayed_sip"] = "iex"
    ALPACA_DATA_BASE_URL: str = "https://data.alpaca.markets"
    ALPACA_STREAM_BASE_URL: str = "wss://stream.data.alpaca.markets"
    PROVIDER_OAUTH_STATE_TTL_MINUTES: int = 10

    # Market Data Engine resilience settings (Phase 2 M1.2)
    QUOTE_CACHE_TTL_REALTIME_SECONDS: int = 15
    QUOTE_CACHE_TTL_DELAYED_SECONDS: int = 60
    QUOTE_CACHE_TTL_EOD_SECONDS: int = 300
    QUOTE_CACHE_TTL_SAMPLE_SECONDS: int = 60

    QUOTE_STALE_REALTIME_SECONDS: int = 90
    QUOTE_STALE_DELAYED_SECONDS: int = 1200
    QUOTE_STALE_EOD_SECONDS: int = 432000

    PROVIDER_RATE_LIMIT_DEFAULT_RPS: float = 5.0
    PROVIDER_RATE_LIMIT_UPSTOX_RPS: float = 20.0
    PROVIDER_RATE_LIMIT_ALPACA_RPS: float = 3.0
    PROVIDER_RATE_LIMIT_BURST: int = 10
    PROVIDER_RETRY_MAX_ATTEMPTS: int = 3
    PROVIDER_RETRY_BASE_DELAY_SECONDS: float = 0.5
    PROVIDER_RETRY_MAX_DELAY_SECONDS: float = 8.0
    PROVIDER_CIRCUIT_BREAKER_THRESHOLD: int = 5
    PROVIDER_CIRCUIT_BREAKER_COOLDOWN_SECONDS: int = 60

    # Phase 4: Market News & Events Intelligence auto-refresh settings
    NEWS_AUTO_REFRESH_ENABLED: bool = False
    NEWS_REFRESH_INTERVAL_MINUTES: int = 30
    NEWS_RSS_FEEDS_JSON: str = "[]"

    # Phase 5: Optional Web Push (VAPID) credentials (backend-only private key)
    VAPID_PUBLIC_KEY: str | None = None
    VAPID_PRIVATE_KEY: str | None = None
    VAPID_SUBJECT: str = "mailto:notifications@tradewise.local"

    # Phase 6: AI Research Studio backend-only LLM provider settings
    # Default 'deterministic' runs 100% offline grounded analysis with zero external keys required.
    AI_PROVIDER: Literal["deterministic", "gemini", "openai_compatible"] = "deterministic"
    AI_MODEL: str = "gemini-2.5-flash"
    AI_API_KEY: str | None = None
    AI_BASE_URL: str | None = None
    AI_DAILY_USER_REQUEST_LIMIT: int = 60

    @field_validator("PERSONAL_DATA_OWNER_EMAIL", mode="before")
    @classmethod
    def normalize_owner_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        return cleaned if cleaned else None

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

    @model_validator(mode="after")
    def validate_oauth_readonly_scopes(self) -> Settings:
        """Ensure provider OAuth scopes remain strictly read-only (zero real-money trading)."""
        tokens = {part.strip().lower() for part in self.ALPACA_OAUTH_SCOPE.split() if part.strip()}
        forbidden = {"trading", "account:write", "orders", "order"}
        if not tokens or tokens.intersection(forbidden):
            raise ValueError(
                "ALPACA_OAUTH_SCOPE must be strictly read-only (e.g. 'data'); "
                "real-money trading or account:write scopes are prohibited."
            )
        return self

    @model_validator(mode="after")
    def validate_market_data_licensing(self) -> Settings:
        """Fail-closed licensing guardrails preventing unauthorized personal data redistribution."""
        configured = {
            "IN": self.IN_MARKET_PROVIDER,
            "US": self.US_MARKET_PROVIDER,
        }
        personal_providers = {"upstox_personal", "alpaca_personal"}
        commercial_providers = {"commercial_in", "commercial_us"}

        if self.DATA_LICENSE_MODE == "sample":
            for market_code, provider_key in configured.items():
                if provider_key != "sample":
                    raise ValueError(
                        f"{market_code}_MARKET_PROVIDER='{provider_key}' is not allowed when "
                        "DATA_LICENSE_MODE='sample'."
                    )
            for market_code, f_provider in (
                ("IN", self.IN_FUNDAMENTALS_PROVIDER),
                ("US", self.US_FUNDAMENTALS_PROVIDER),
            ):
                if f_provider != "sample":
                    raise ValueError(
                        f"{market_code}_FUNDAMENTALS_PROVIDER='{f_provider}' is not allowed when "
                        "DATA_LICENSE_MODE='sample'."
                    )
            return self

        if self.DATA_LICENSE_MODE == "personal_single_user":
            if self.ENVIRONMENT == "production":
                raise ValueError(
                    "DATA_LICENSE_MODE='personal_single_user' is prohibited in public production. "
                    "Use 'sample' or verified 'commercial_licensed' providers."
                )
            for market_code, provider_key in configured.items():
                if provider_key in commercial_providers:
                    raise ValueError(
                        f"{market_code}_MARKET_PROVIDER='{provider_key}' requires "
                        "DATA_LICENSE_MODE='commercial_licensed'."
                    )
            if self.IN_FUNDAMENTALS_PROVIDER == "commercial_in_fundamentals":
                raise ValueError(
                    "IN_FUNDAMENTALS_PROVIDER='commercial_in_fundamentals' requires "
                    "DATA_LICENSE_MODE='commercial_licensed'."
                )
            if self.US_FUNDAMENTALS_PROVIDER == "commercial_us_fundamentals":
                raise ValueError(
                    "US_FUNDAMENTALS_PROVIDER='commercial_us_fundamentals' requires "
                    "DATA_LICENSE_MODE='commercial_licensed'."
                )
            has_personal = any(p in personal_providers for p in configured.values()) or (
                self.IN_FUNDAMENTALS_PROVIDER == "upstox_personal_fundamentals"
            )
            if has_personal and not self.PERSONAL_DATA_OWNER_EMAIL:
                raise ValueError(
                    "PERSONAL_DATA_OWNER_EMAIL must be configured when using personal-mode "
                    "market or fundamentals providers so access is strictly owner-restricted."
                )
            return self

        if self.DATA_LICENSE_MODE == "commercial_licensed":
            for market_code, provider_key in configured.items():
                if provider_key in personal_providers:
                    raise ValueError(
                        f"{market_code}_MARKET_PROVIDER='{provider_key}' is personal-use only "
                        "and strictly prohibited under DATA_LICENSE_MODE='commercial_licensed'."
                    )
            if self.IN_FUNDAMENTALS_PROVIDER == "upstox_personal_fundamentals":
                raise ValueError(
                    "IN_FUNDAMENTALS_PROVIDER='upstox_personal_fundamentals' is personal-use "
                    "only and strictly prohibited under DATA_LICENSE_MODE='commercial_licensed'."
                )
            if (
                self.IN_MARKET_PROVIDER == "commercial_in"
                and not self.COMMERCIAL_IN_LICENSE_CONFIRMED
            ):
                raise ValueError(
                    "COMMERCIAL_IN_LICENSE_CONFIRMED must be true before enabling commercial_in."
                )
            if (
                self.US_MARKET_PROVIDER == "commercial_us"
                and not self.COMMERCIAL_US_LICENSE_CONFIRMED
            ):
                raise ValueError(
                    "COMMERCIAL_US_LICENSE_CONFIRMED must be true before enabling commercial_us."
                )
            if (
                self.IN_FUNDAMENTALS_PROVIDER == "commercial_in_fundamentals"
                and not self.COMMERCIAL_IN_LICENSE_CONFIRMED
            ):
                raise ValueError(
                    "COMMERCIAL_IN_LICENSE_CONFIRMED must be true before enabling "
                    "commercial_in_fundamentals."
                )
            if (
                self.US_FUNDAMENTALS_PROVIDER == "commercial_us_fundamentals"
                and not self.COMMERCIAL_US_LICENSE_CONFIRMED
            ):
                raise ValueError(
                    "COMMERCIAL_US_LICENSE_CONFIRMED must be true before enabling "
                    "commercial_us_fundamentals."
                )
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
