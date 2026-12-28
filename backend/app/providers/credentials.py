from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.encryption import SecretDecryptionError, decrypt_secret, encrypt_secret
from app.core.security import hash_token
from app.providers.base import ProviderUnavailableError
from app.providers.rate_limiter import ProviderAuthExpiredError
from app.repositories.market_data_ops_repo import MarketDataOpsRepository

_IST = ZoneInfo("Asia/Kolkata")
UPSTOX_PROVIDER_KEY = "upstox_personal"
ALPACA_PROVIDER_KEY = "alpaca_personal"


@dataclass(frozen=True, slots=True)
class DecryptedOAuthToken:
    """In-memory decrypted OAuth token (never serialize to logs or HTTP responses)."""

    provider_key: str
    access_token: str
    token_type: str
    expires_at: datetime | None


@dataclass(frozen=True, slots=True)
class OAuthAuthorizeInfo:
    """Secret-free OAuth authorization redirect URL and CSRF state token."""

    authorize_url: str
    state: str
    expires_at: datetime | None = None


# Backward-compatible alias used in M1.3
UpstoxAuthorizeInfo = OAuthAuthorizeInfo


@dataclass(frozen=True, slots=True)
class StoredTokenMetadata:
    """Secret-free token status returned to the authenticated owner."""

    provider_key: str
    has_token: bool
    is_expired: bool
    expires_at: datetime | None
    updated_at: datetime | None


def next_upstox_daily_expiry(now: datetime | None = None) -> datetime:
    """Compute Upstox's official daily 03:30 AM IST access token expiration in UTC."""
    current_utc = (now or datetime.now(UTC)).astimezone(UTC)
    local_ist = current_utc.astimezone(_IST)
    cutoff_today = datetime.combine(local_ist.date(), time(3, 30), tzinfo=_IST)
    if local_ist < cutoff_today:
        return cutoff_today.astimezone(UTC)
    next_day = local_ist.date() + timedelta(days=1)
    return datetime.combine(next_day, time(3, 30), tzinfo=_IST).astimezone(UTC)


class ProviderCredentialManager:
    """Manages backend-only API credentials and Fernet-encrypted OAuth tokens."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        http_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._repo = MarketDataOpsRepository(db)
        self._http_transport = http_transport

    # --- Upstox OAuth 2.0 (Official v2 Login & Token Exchange) ---

    def build_upstox_authorize_url(self, *, state: str | None = None) -> UpstoxAuthorizeInfo:
        """Build official GET https://api.upstox.com/v2/login/authorization/dialog URL."""
        if not self._settings.UPSTOX_API_KEY or not self._settings.UPSTOX_REDIRECT_URI:
            raise ProviderUnavailableError(
                UPSTOX_PROVIDER_KEY,
                "UPSTOX_API_KEY and UPSTOX_REDIRECT_URI must be configured in backend/.env.",
            )
        oauth_state = state or secrets.token_urlsafe(24)
        base = self._settings.UPSTOX_BASE_URL.rstrip("/")
        query = urlencode(
            {
                "response_type": "code",
                "client_id": self._settings.UPSTOX_API_KEY,
                "redirect_uri": self._settings.UPSTOX_REDIRECT_URI,
                "state": oauth_state,
            }
        )
        return UpstoxAuthorizeInfo(
            authorize_url=f"{base}/v2/login/authorization/dialog?{query}",
            state=oauth_state,
        )

    async def exchange_upstox_code(
        self,
        *,
        code: str,
        updated_by_user_id: uuid.UUID | None = None,
        now: datetime | None = None,
    ) -> StoredTokenMetadata:
        """Exchange Upstox OAuth authorization code via POST /v2/login/authorization/token."""
        if (
            not self._settings.UPSTOX_API_KEY
            or not self._settings.UPSTOX_API_SECRET
            or not self._settings.UPSTOX_REDIRECT_URI
        ):
            raise ProviderUnavailableError(
                UPSTOX_PROVIDER_KEY,
                "UPSTOX_API_KEY, UPSTOX_API_SECRET, and UPSTOX_REDIRECT_URI are required.",
            )
        if not code.strip():
            raise ProviderAuthExpiredError(
                UPSTOX_PROVIDER_KEY,
                "Upstox authorization code cannot be empty.",
            )

        url = f"{self._settings.UPSTOX_BASE_URL.rstrip('/')}/v2/login/authorization/token"
        form_data = {
            "code": code.strip(),
            "client_id": self._settings.UPSTOX_API_KEY,
            "client_secret": self._settings.UPSTOX_API_SECRET,
            "redirect_uri": self._settings.UPSTOX_REDIRECT_URI,
            "grant_type": "authorization_code",
        }
        client_kwargs: dict[str, object] = {"timeout": httpx.Timeout(10.0, connect=5.0)}
        if self._http_transport is not None:
            client_kwargs["transport"] = self._http_transport

        async with httpx.AsyncClient(**client_kwargs) as client:  # type: ignore[arg-type]
            response = await client.post(
                url,
                data=form_data,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )

        if response.status_code in {400, 401, 403}:
            raise ProviderAuthExpiredError(
                UPSTOX_PROVIDER_KEY,
                f"Upstox OAuth token exchange rejected (HTTP {response.status_code}).",
            )
        if response.status_code >= 500:
            raise ProviderUnavailableError(
                UPSTOX_PROVIDER_KEY,
                f"Upstox OAuth token endpoint returned HTTP {response.status_code}.",
            )

        payload = response.json()
        raw_access = payload.get("access_token") if isinstance(payload, dict) else None
        if not isinstance(raw_access, str) or not raw_access.strip():
            raise ProviderAuthExpiredError(
                UPSTOX_PROVIDER_KEY,
                "Upstox token response did not include a valid access_token.",
            )

        expires_at = next_upstox_daily_expiry(now=now)
        return await self.store_oauth_token(
            provider_key=UPSTOX_PROVIDER_KEY,
            access_token=raw_access.strip(),
            expires_at=expires_at,
            updated_by_user_id=updated_by_user_id,
            now=now,
        )

    async def store_oauth_token(
        self,
        *,
        provider_key: str,
        access_token: str,
        refresh_token: str | None = None,
        token_type: str = "Bearer",
        expires_at: datetime | None = None,
        updated_by_user_id: uuid.UUID | None = None,
        now: datetime | None = None,
    ) -> StoredTokenMetadata:
        """Encrypt and persist an OAuth token in provider_oauth_tokens."""
        enc_access = encrypt_secret(access_token, app_secret=self._settings.APP_SECRET_KEY)
        enc_refresh = (
            encrypt_secret(refresh_token, app_secret=self._settings.APP_SECRET_KEY)
            if refresh_token
            else None
        )
        record = await self._repo.upsert_oauth_token(
            provider_key=provider_key,
            encrypted_access_token=enc_access,
            encrypted_refresh_token=enc_refresh,
            token_type=token_type,
            expires_at=expires_at,
            updated_by_user_id=updated_by_user_id,
        )
        await self._db.commit()
        current = (now or datetime.now(UTC)).astimezone(UTC)
        is_expired = record.expires_at is not None and current >= record.expires_at.astimezone(UTC)
        return StoredTokenMetadata(
            provider_key=provider_key,
            has_token=True,
            is_expired=is_expired,
            expires_at=record.expires_at,
            updated_at=record.updated_at,
        )

    async def get_valid_oauth_token(
        self,
        provider_key: str,
        *,
        now: datetime | None = None,
    ) -> DecryptedOAuthToken:
        """Load, verify expiry, and decrypt a stored OAuth token. Raises on missing/expired."""
        record = await self._repo.get_oauth_token(provider_key)
        if record is None:
            raise ProviderAuthExpiredError(
                provider_key,
                f"No active OAuth access token stored for '{provider_key}'. Re-authenticate daily.",
            )

        current = (now or datetime.now(UTC)).astimezone(UTC)
        if record.expires_at is not None and current >= record.expires_at.astimezone(UTC):
            raise ProviderAuthExpiredError(
                provider_key,
                f"Stored OAuth access token for '{provider_key}' expired at "
                f"{record.expires_at.astimezone(UTC).isoformat()}. Re-authentication required.",
            )

        try:
            plaintext = decrypt_secret(
                record.encrypted_access_token,
                app_secret=self._settings.APP_SECRET_KEY,
            )
        except SecretDecryptionError as exc:
            raise ProviderAuthExpiredError(provider_key, str(exc)) from exc

        return DecryptedOAuthToken(
            provider_key=provider_key,
            access_token=plaintext,
            token_type=record.token_type,
            expires_at=record.expires_at,
        )

    async def get_token_metadata(
        self,
        provider_key: str,
        *,
        now: datetime | None = None,
    ) -> StoredTokenMetadata:
        record = await self._repo.get_oauth_token(provider_key)
        if record is None:
            return StoredTokenMetadata(
                provider_key=provider_key,
                has_token=False,
                is_expired=True,
                expires_at=None,
                updated_at=None,
            )
        current = (now or datetime.now(UTC)).astimezone(UTC)
        is_expired = record.expires_at is not None and current >= record.expires_at.astimezone(UTC)
        return StoredTokenMetadata(
            provider_key=provider_key,
            has_token=True,
            is_expired=is_expired,
            expires_at=record.expires_at,
            updated_at=record.updated_at,
        )

    async def revoke_oauth_token(self, provider_key: str) -> bool:
        deleted = await self._repo.delete_oauth_token(provider_key)
        await self._db.commit()
        return deleted

    # --- Session-Bound Single-Use OAuth CSRF State Validation ---

    async def issue_oauth_state(
        self,
        *,
        provider_key: str,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        now: datetime | None = None,
    ) -> tuple[str, datetime]:
        """Generate a cryptographic OAuth CSRF state and persist only its SHA-256 hash."""
        current = (now or datetime.now(UTC)).astimezone(UTC)
        ttl_minutes = max(1, self._settings.PROVIDER_OAUTH_STATE_TTL_MINUTES)
        expires_at = current + timedelta(minutes=ttl_minutes)
        raw_state = secrets.token_urlsafe(32)
        await self._repo.create_oauth_state(
            provider_key=provider_key,
            state_hash=hash_token(raw_state),
            user_id=user_id,
            session_id=session_id,
            expires_at=expires_at,
        )
        await self._db.commit()
        return raw_state, expires_at

    async def consume_oauth_state(
        self,
        *,
        provider_key: str,
        state: str,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        now: datetime | None = None,
    ) -> None:
        """Validate and atomically consume a single-use, session-bound OAuth CSRF state."""
        cleaned = state.strip()
        if not cleaned:
            raise ProviderAuthExpiredError(
                provider_key,
                "Missing OAuth CSRF state parameter.",
            )
        record = await self._repo.get_oauth_state_by_hash(hash_token(cleaned))
        if record is None:
            raise ProviderAuthExpiredError(
                provider_key,
                "Invalid or unknown OAuth CSRF state token.",
            )
        if record.provider_key != provider_key:
            raise ProviderAuthExpiredError(
                provider_key,
                "OAuth CSRF state token does not match the target provider.",
            )
        if record.user_id != user_id or record.session_id != session_id:
            raise ProviderAuthExpiredError(
                provider_key,
                "OAuth CSRF state token does not belong to the active owner session.",
            )
        if record.consumed_at is not None:
            raise ProviderAuthExpiredError(
                provider_key,
                "OAuth CSRF state token has already been used (replay rejected).",
            )
        current = (now or datetime.now(UTC)).astimezone(UTC)
        if current >= record.expires_at.astimezone(UTC):
            raise ProviderAuthExpiredError(
                provider_key,
                "OAuth CSRF state token has expired. Please start the connection flow again.",
            )
        await self._repo.consume_oauth_state(record, consumed_at=current)
        await self._db.commit()

    # --- Alpaca Backend-Only API Key/Secret & Read-Only OAuth 2.0 Credentials ---

    def build_alpaca_authorize_url(
        self,
        *,
        state: str | None = None,
        expires_at: datetime | None = None,
    ) -> OAuthAuthorizeInfo:
        """Build official Alpaca OAuth 2.0 URL strictly scoped to read-only market data."""
        if (
            not self._settings.ALPACA_OAUTH_CLIENT_ID
            or not self._settings.ALPACA_OAUTH_REDIRECT_URI
        ):
            raise ProviderUnavailableError(
                ALPACA_PROVIDER_KEY,
                "ALPACA_OAUTH_CLIENT_ID and ALPACA_OAUTH_REDIRECT_URI must be set in backend/.env.",
            )
        oauth_state = state or secrets.token_urlsafe(32)
        base = self._settings.ALPACA_OAUTH_AUTHORIZE_URL.rstrip("/")
        query = urlencode(
            {
                "response_type": "code",
                "client_id": self._settings.ALPACA_OAUTH_CLIENT_ID,
                "redirect_uri": self._settings.ALPACA_OAUTH_REDIRECT_URI,
                "state": oauth_state,
                "scope": self._settings.ALPACA_OAUTH_SCOPE,
            }
        )
        return OAuthAuthorizeInfo(
            authorize_url=f"{base}?{query}",
            state=oauth_state,
            expires_at=expires_at,
        )

    async def exchange_alpaca_code(
        self,
        *,
        code: str,
        updated_by_user_id: uuid.UUID | None = None,
        now: datetime | None = None,
    ) -> StoredTokenMetadata:
        """Exchange Alpaca OAuth code via POST /oauth/token and store Fernet-encrypted token."""
        if (
            not self._settings.ALPACA_OAUTH_CLIENT_ID
            or not self._settings.ALPACA_OAUTH_CLIENT_SECRET
            or not self._settings.ALPACA_OAUTH_REDIRECT_URI
        ):
            raise ProviderUnavailableError(
                ALPACA_PROVIDER_KEY,
                "ALPACA_OAUTH_CLIENT_ID, ALPACA_OAUTH_CLIENT_SECRET, and "
                "ALPACA_OAUTH_REDIRECT_URI are required.",
            )
        if not code.strip():
            raise ProviderAuthExpiredError(
                ALPACA_PROVIDER_KEY,
                "Alpaca authorization code cannot be empty.",
            )

        url = self._settings.ALPACA_OAUTH_TOKEN_URL
        form_data = {
            "grant_type": "authorization_code",
            "code": code.strip(),
            "client_id": self._settings.ALPACA_OAUTH_CLIENT_ID,
            "client_secret": self._settings.ALPACA_OAUTH_CLIENT_SECRET,
            "redirect_uri": self._settings.ALPACA_OAUTH_REDIRECT_URI,
        }
        client_kwargs: dict[str, object] = {"timeout": httpx.Timeout(10.0, connect=5.0)}
        if self._http_transport is not None:
            client_kwargs["transport"] = self._http_transport

        async with httpx.AsyncClient(**client_kwargs) as client:  # type: ignore[arg-type]
            response = await client.post(
                url,
                data=form_data,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )

        if response.status_code in {400, 401, 403}:
            raise ProviderAuthExpiredError(
                ALPACA_PROVIDER_KEY,
                f"Alpaca OAuth token exchange rejected (HTTP {response.status_code}).",
            )
        if response.status_code >= 500:
            raise ProviderUnavailableError(
                ALPACA_PROVIDER_KEY,
                f"Alpaca OAuth token endpoint returned HTTP {response.status_code}.",
            )

        payload = response.json()
        raw_access = payload.get("access_token") if isinstance(payload, dict) else None
        if not isinstance(raw_access, str) or not raw_access.strip():
            raise ProviderAuthExpiredError(
                ALPACA_PROVIDER_KEY,
                "Alpaca token response did not include a valid access_token.",
            )

        raw_refresh = payload.get("refresh_token") if isinstance(payload, dict) else None
        expires_in = payload.get("expires_in") if isinstance(payload, dict) else None
        current = (now or datetime.now(UTC)).astimezone(UTC)
        expires_at = (
            current + timedelta(seconds=int(expires_in))
            if isinstance(expires_in, (int, float)) and expires_in > 0
            else None
        )
        return await self.store_oauth_token(
            provider_key=ALPACA_PROVIDER_KEY,
            access_token=raw_access.strip(),
            refresh_token=raw_refresh.strip() if isinstance(raw_refresh, str) else None,
            expires_at=expires_at,
            updated_by_user_id=updated_by_user_id,
            now=now,
        )

    def get_alpaca_headers(self) -> dict[str, str]:
        """Return official Alpaca REST auth headers strictly from backend environment variables."""
        if not self._settings.ALPACA_API_KEY_ID or not self._settings.ALPACA_API_SECRET_KEY:
            raise ProviderAuthExpiredError(
                ALPACA_PROVIDER_KEY,
                "ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY must be set in backend/.env.",
            )
        return {
            "APCA-API-KEY-ID": self._settings.ALPACA_API_KEY_ID,
            "APCA-API-SECRET-KEY": self._settings.ALPACA_API_SECRET_KEY,
            "Accept": "application/json",
        }

    async def get_alpaca_auth_headers_async(
        self,
        *,
        now: datetime | None = None,
    ) -> dict[str, str]:
        """Return Alpaca auth headers via backend API keys or Fernet-encrypted OAuth token."""
        if self.has_alpaca_credentials():
            return self.get_alpaca_headers()
        token = await self.get_valid_oauth_token(ALPACA_PROVIDER_KEY, now=now)
        return {
            "Authorization": f"{token.token_type} {token.access_token}",
            "Accept": "application/json",
        }

    def has_alpaca_credentials(self) -> bool:
        return bool(self._settings.ALPACA_API_KEY_ID and self._settings.ALPACA_API_SECRET_KEY)

    def has_alpaca_oauth_config(self) -> bool:
        return bool(
            self._settings.ALPACA_OAUTH_CLIENT_ID
            and self._settings.ALPACA_OAUTH_CLIENT_SECRET
            and self._settings.ALPACA_OAUTH_REDIRECT_URI
        )

    def has_upstox_oauth_config(self) -> bool:
        return bool(
            self._settings.UPSTOX_API_KEY
            and self._settings.UPSTOX_API_SECRET
            and self._settings.UPSTOX_REDIRECT_URI
        )

    async def get_alpaca_auth_mode(self, *, now: datetime | None = None) -> str:
        if self.has_alpaca_credentials():
            return "API_KEY"
        meta = await self.get_token_metadata(ALPACA_PROVIDER_KEY, now=now)
        if meta.has_token and not meta.is_expired:
            return "OAUTH_READONLY"
        if self.has_alpaca_oauth_config():
            return "OAUTH_UNCONNECTED"
        return "UNCONFIGURED"
