from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MarketCode
from app.providers.alpaca_provider import AlpacaMarketDataProvider
from app.providers.base import ProviderUnavailableError
from app.providers.credentials import (
    ALPACA_PROVIDER_KEY,
    UPSTOX_PROVIDER_KEY,
    ProviderCredentialManager,
)
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.rate_limiter import ProviderAuthExpiredError, execute_with_resilience
from app.providers.registry import MarketDataProviderRegistry
from app.providers.upstox_provider import UpstoxMarketDataProvider
from app.providers.validator import MarketDataValidationError, validate_quote
from app.repositories.market_data_ops_repo import MarketDataOpsRepository
from app.repositories.market_repo import MarketRepository
from app.services.provider_health_service import ProviderHealthService
from app.services.provider_mapping_service import ProviderMappingService

DIAGNOSTIC_DISCLAIMER = (
    "Secret-free owner connectivity diagnostic. Live status is only reported after an actual "
    "upstream HTTP 200 response passes strict Decimal quote validation; credentials and tokens "
    "never leave the backend."
)


@dataclass(frozen=True, slots=True)
class OwnerProviderDiagnosticCard:
    provider_key: str
    provider_name: str
    market: str
    currency: str
    configured_for_market: bool
    credentials_configured: bool
    oauth_configured: bool
    auth_mode: str
    has_token: bool
    token_expired: bool
    token_expires_at: datetime | None
    status: str
    verified_live: bool
    ws_state: str
    ws_active_subscriptions: int
    market_status: str
    mapped_instruments: int
    eligible_instruments: int
    total_market_instruments: int
    unmapped_symbols: tuple[str, ...]
    last_success_at: datetime | None
    freshness_age_seconds: int | None
    last_error_at: datetime | None
    last_error_message: str | None
    avg_latency_ms: int | None
    error_count_1h: int


@dataclass(frozen=True, slots=True)
class OwnerDiagnosticsOverview:
    data_license_mode: str
    in_market_provider: str
    us_market_provider: str
    providers: tuple[OwnerProviderDiagnosticCard, ...]
    disclaimer: str = DIAGNOSTIC_DISCLAIMER


@dataclass(frozen=True, slots=True)
class ProviderValidationResult:
    provider_key: str
    market: str
    verified: bool
    status: str
    data_mode: str
    latency_ms: int | None
    validated_symbol: str | None
    provider_token: str | None
    reference_price: Decimal | None
    currency: str
    quoted_at: datetime | None
    is_stale: bool
    stale_reason: str | None
    error_code: str | None
    error_message: str | None
    checked_at: datetime
    disclaimer: str = DIAGNOSTIC_DISCLAIMER


class ProviderDiagnosticsService:
    """Owner-only secret-free provider readiness, mapping coverage, and live validation probes."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        engine: MarketDataEngine | None = None,
        registry: MarketDataProviderRegistry | None = None,
        http_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._engine = engine or get_market_data_engine(app_settings)
        self._registry = registry or MarketDataProviderRegistry(db, app_settings)
        self._ops_repo = MarketDataOpsRepository(db)
        self._market_repo = MarketRepository(db)
        self._creds = ProviderCredentialManager(db, app_settings, http_transport=http_transport)
        self._mapping_svc = ProviderMappingService(db)
        self._health_svc = ProviderHealthService(db, self._engine)
        self._http_transport = http_transport

    async def get_owner_overview(self, *, now: datetime | None = None) -> OwnerDiagnosticsOverview:
        current = (now or datetime.now(UTC)).astimezone(UTC)
        persisted_health = await self._ops_repo.list_provider_health()

        cards: list[OwnerProviderDiagnosticCard] = []

        # 1. Upstox (India · NSE/BSE · INR)
        upstox_token = await self._creds.get_token_metadata(UPSTOX_PROVIDER_KEY, now=current)
        upstox_cov = await self._mapping_svc.get_coverage(
            provider_key=UPSTOX_PROVIDER_KEY,
            market="IN",
        )
        upstox_snap = persisted_health.get(UPSTOX_PROVIDER_KEY)
        upstox_ws = self._engine.stream_hub.get_provider_state(UPSTOX_PROVIDER_KEY)
        upstox_subs = len(self._engine.stream_hub.get_active_instrument_ids(UPSTOX_PROVIDER_KEY))
        upstox_oauth_cfg = self._creds.has_upstox_oauth_config()
        upstox_auth_mode = (
            "OAUTH_DAILY"
            if upstox_token.has_token and not upstox_token.is_expired
            else "OAUTH_EXPIRED"
            if upstox_token.has_token and upstox_token.is_expired
            else "OAUTH_UNCONNECTED"
            if upstox_oauth_cfg
            else "UNCONFIGURED"
        )
        upstox_last_ok = upstox_snap.last_success_at if upstox_snap else None
        upstox_age = (
            max(0, int((current - upstox_last_ok.astimezone(UTC)).total_seconds()))
            if upstox_last_ok is not None
            else None
        )
        upstox_status = (
            upstox_snap.status
            if upstox_snap is not None
            and upstox_snap.status in {"DEGRADED", "CIRCUIT_OPEN", "TOKEN_EXPIRED"}
            else "UNCONFIGURED"
            if not upstox_oauth_cfg
            else "TOKEN_EXPIRED"
            if not upstox_token.has_token or upstox_token.is_expired
            else "HEALTHY"
            if upstox_last_ok is not None
            else "DEGRADED"
        )
        upstox_verified = (
            upstox_token.has_token
            and not upstox_token.is_expired
            and upstox_last_ok is not None
            and upstox_status == "HEALTHY"
        )
        upstox_err = upstox_snap.last_error_message if upstox_snap else None
        if not upstox_oauth_cfg and not upstox_err:
            upstox_err = "UPSTOX_API_KEY, UPSTOX_API_SECRET, and UPSTOX_REDIRECT_URI not set."
        elif (not upstox_token.has_token or upstox_token.is_expired) and not upstox_err:
            upstox_err = "Daily Upstox OAuth token missing or expired (03:30 IST cutoff)."
        elif upstox_last_ok is None and not upstox_err:
            upstox_err = "Token stored — run connection diagnostic to verify live Upstox response."

        cards.append(
            OwnerProviderDiagnosticCard(
                provider_key=UPSTOX_PROVIDER_KEY,
                provider_name="Upstox Developer API (Personal · India)",
                market="IN",
                currency="INR",
                configured_for_market=self._settings.IN_MARKET_PROVIDER == UPSTOX_PROVIDER_KEY,
                credentials_configured=upstox_oauth_cfg,
                oauth_configured=upstox_oauth_cfg,
                auth_mode=upstox_auth_mode,
                has_token=upstox_token.has_token,
                token_expired=upstox_token.is_expired,
                token_expires_at=upstox_token.expires_at,
                status=upstox_status,
                verified_live=upstox_verified,
                ws_state=upstox_ws,
                ws_active_subscriptions=upstox_subs,
                market_status=get_market_session_info(MarketCode.IN, now=current).status,
                mapped_instruments=upstox_cov.mapped_instruments,
                eligible_instruments=upstox_cov.eligible_instruments,
                total_market_instruments=upstox_cov.total_instruments,
                unmapped_symbols=upstox_cov.unmapped_symbols,
                last_success_at=upstox_last_ok,
                freshness_age_seconds=upstox_age,
                last_error_at=upstox_snap.last_error_at if upstox_snap else None,
                last_error_message=upstox_err,
                avg_latency_ms=upstox_snap.avg_latency_ms if upstox_snap else None,
                error_count_1h=upstox_snap.error_count_1h if upstox_snap else 0,
            )
        )

        # 2. Alpaca (US · NYSE/NASDAQ · USD)
        alpaca_token = await self._creds.get_token_metadata(ALPACA_PROVIDER_KEY, now=current)
        alpaca_auth_mode = await self._creds.get_alpaca_auth_mode(now=current)
        alpaca_cov = await self._mapping_svc.get_coverage(
            provider_key=ALPACA_PROVIDER_KEY,
            market="US",
        )
        alpaca_snap = persisted_health.get(ALPACA_PROVIDER_KEY)
        alpaca_ws = self._engine.stream_hub.get_provider_state(ALPACA_PROVIDER_KEY)
        alpaca_subs = len(self._engine.stream_hub.get_active_instrument_ids(ALPACA_PROVIDER_KEY))
        alpaca_keys_cfg = self._creds.has_alpaca_credentials()
        alpaca_oauth_cfg = self._creds.has_alpaca_oauth_config()
        alpaca_ready_auth = alpaca_keys_cfg or (
            alpaca_token.has_token and not alpaca_token.is_expired
        )
        alpaca_last_ok = alpaca_snap.last_success_at if alpaca_snap else None
        alpaca_age = (
            max(0, int((current - alpaca_last_ok.astimezone(UTC)).total_seconds()))
            if alpaca_last_ok is not None
            else None
        )
        alpaca_status = (
            alpaca_snap.status
            if alpaca_snap is not None
            and alpaca_snap.status in {"DEGRADED", "CIRCUIT_OPEN", "TOKEN_EXPIRED"}
            else "UNCONFIGURED"
            if not alpaca_keys_cfg and not alpaca_oauth_cfg
            else "TOKEN_EXPIRED"
            if not alpaca_ready_auth
            else "HEALTHY"
            if alpaca_last_ok is not None
            else "DEGRADED"
        )
        alpaca_verified = (
            alpaca_ready_auth and alpaca_last_ok is not None and alpaca_status == "HEALTHY"
        )
        alpaca_err = alpaca_snap.last_error_message if alpaca_snap else None
        if not alpaca_keys_cfg and not alpaca_oauth_cfg and not alpaca_err:
            alpaca_err = (
                "Configure ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY "
                "or ALPACA_OAUTH_CLIENT_* in backend/.env."
            )
        elif not alpaca_ready_auth and not alpaca_err:
            alpaca_err = "Alpaca OAuth token missing or expired. Connect to authenticate."
        elif alpaca_last_ok is None and not alpaca_err:
            alpaca_err = (
                "Credentials configured — run connection diagnostic to verify live Alpaca response."
            )

        cards.append(
            OwnerProviderDiagnosticCard(
                provider_key=ALPACA_PROVIDER_KEY,
                provider_name=(
                    f"Alpaca Market Data ({self._settings.ALPACA_DATA_FEED.upper()} · Personal)"
                ),
                market="US",
                currency="USD",
                configured_for_market=self._settings.US_MARKET_PROVIDER == ALPACA_PROVIDER_KEY,
                credentials_configured=alpaca_keys_cfg or alpaca_oauth_cfg,
                oauth_configured=alpaca_oauth_cfg,
                auth_mode=alpaca_auth_mode,
                has_token=alpaca_token.has_token,
                token_expired=alpaca_token.is_expired if alpaca_token.has_token else True,
                token_expires_at=alpaca_token.expires_at,
                status=alpaca_status,
                verified_live=alpaca_verified,
                ws_state=alpaca_ws,
                ws_active_subscriptions=alpaca_subs,
                market_status=get_market_session_info(MarketCode.US, now=current).status,
                mapped_instruments=alpaca_cov.mapped_instruments,
                eligible_instruments=alpaca_cov.eligible_instruments,
                total_market_instruments=alpaca_cov.total_instruments,
                unmapped_symbols=alpaca_cov.unmapped_symbols,
                last_success_at=alpaca_last_ok,
                freshness_age_seconds=alpaca_age,
                last_error_at=alpaca_snap.last_error_at if alpaca_snap else None,
                last_error_message=alpaca_err,
                avg_latency_ms=alpaca_snap.avg_latency_ms if alpaca_snap else None,
                error_count_1h=alpaca_snap.error_count_1h if alpaca_snap else 0,
            )
        )

        return OwnerDiagnosticsOverview(
            data_license_mode=self._settings.DATA_LICENSE_MODE,
            in_market_provider=self._settings.IN_MARKET_PROVIDER,
            us_market_provider=self._settings.US_MARKET_PROVIDER,
            providers=tuple(cards),
        )

    async def validate_provider_connection(
        self,
        *,
        provider_key: str,
        symbol: str | None = None,
        now: datetime | None = None,
    ) -> ProviderValidationResult:
        """Perform an owner-only real quote validation probe and persist honest telemetry."""
        checked_at = (now or datetime.now(UTC)).astimezone(UTC)
        if provider_key not in {UPSTOX_PROVIDER_KEY, ALPACA_PROVIDER_KEY}:
            raise ValueError(f"Unsupported personal provider key '{provider_key}'.")

        market_code = MarketCode.IN if provider_key == UPSTOX_PROVIDER_KEY else MarketCode.US
        currency = "INR" if market_code == MarketCode.IN else "USD"

        # Resolve target equity instrument (prefer requested symbol or first mapped equity)
        instruments = await self._market_repo.list_instruments(
            market=market_code.value,
            asset_class="EQUITY",
        )
        target = None
        if symbol:
            upper_sym = symbol.strip().upper()
            for inst in instruments:
                if inst.symbol.upper() == upper_sym:
                    target = inst
                    break
        elif instruments:
            target = instruments[0]

        if target is None:
            return ProviderValidationResult(
                provider_key=provider_key,
                market=market_code.value,
                verified=False,
                status="DEGRADED",
                data_mode="UNAVAILABLE",
                latency_ms=None,
                validated_symbol=symbol,
                provider_token=None,
                reference_price=None,
                currency=currency,
                quoted_at=None,
                is_stale=False,
                stale_reason=None,
                error_code="INSTRUMENT_NOT_FOUND",
                error_message="No active equity instrument found for diagnostic probe.",
                checked_at=checked_at,
            )

        mapping = await self._ops_repo.get_provider_mapping(
            instrument_id=target.id,
            provider_key=provider_key,
        )
        provider_token = mapping.provider_token if mapping is not None else None
        if provider_key == UPSTOX_PROVIDER_KEY and provider_token is None and target.isin:
            seg = "NSE_EQ" if target.exchange == "NSE" else "BSE_EQ"
            provider_token = f"{seg}|{target.isin}"

        provider = (
            UpstoxMarketDataProvider(
                self._db,
                self._settings,
                credential_manager=self._creds,
                http_transport=self._http_transport,
            )
            if provider_key == UPSTOX_PROVIDER_KEY
            else AlpacaMarketDataProvider(
                self._db,
                self._settings,
                credential_manager=self._creds,
                http_transport=self._http_transport,
            )
        )

        started = time.perf_counter()
        try:
            quotes = await execute_with_resilience(
                provider_key=provider_key,
                operation=lambda: provider.get_quotes_batch(instrument_ids=[target.id]),
                rate_limiter=self._engine.get_rate_limiter(provider_key),
                circuit_breaker=self._engine.get_circuit_breaker(provider_key),
                retry_policy=self._engine.retry_policy,
            )
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            raw_quote = quotes.get(target.id)
            if raw_quote is None:
                raise MarketDataValidationError(
                    "EMPTY_QUOTE",
                    f"Provider returned no quote payload for '{target.symbol}'.",
                )
            validated = validate_quote(
                raw_quote,
                expected_instrument=target,
                app_settings=self._settings,
                now=checked_at,
            )
        except ProviderAuthExpiredError as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            await self._health_svc.record_failure(
                provider_key=provider_key,
                market=market_code,
                error_message=str(exc),
                status="TOKEN_EXPIRED",
                ws_state="DISCONNECTED",
            )
            return ProviderValidationResult(
                provider_key=provider_key,
                market=market_code.value,
                verified=False,
                status="TOKEN_EXPIRED",
                data_mode="UNAVAILABLE",
                latency_ms=elapsed_ms,
                validated_symbol=target.symbol,
                provider_token=provider_token,
                reference_price=None,
                currency=currency,
                quoted_at=None,
                is_stale=False,
                stale_reason=None,
                error_code="AUTH_EXPIRED",
                error_message=str(exc),
                checked_at=checked_at,
            )
        except (ProviderUnavailableError, MarketDataValidationError) as exc:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            await self._health_svc.record_failure(
                provider_key=provider_key,
                market=market_code,
                error_message=str(exc),
                status="DEGRADED",
                ws_state="DISCONNECTED",
            )
            return ProviderValidationResult(
                provider_key=provider_key,
                market=market_code.value,
                verified=False,
                status="DEGRADED",
                data_mode="UNAVAILABLE",
                latency_ms=elapsed_ms,
                validated_symbol=target.symbol,
                provider_token=provider_token,
                reference_price=None,
                currency=currency,
                quoted_at=None,
                is_stale=False,
                stale_reason=None,
                error_code=getattr(exc, "code", "PROVIDER_ERROR"),
                error_message=str(exc),
                checked_at=checked_at,
            )

        await self._ops_repo.upsert_quote_cache(validated)
        await self._db.commit()
        ws_state = self._engine.stream_hub.get_provider_state(provider_key)
        await self._health_svc.record_success(
            provider_key=provider_key,
            market=market_code,
            latency_ms=elapsed_ms,
            is_sample=False,
            stale_detected=validated.provenance.is_stale,
            stale_reason=validated.provenance.stale_reason,
            ws_state=ws_state,
        )

        is_verified = not validated.provenance.is_stale and validated.last_price is not None
        return ProviderValidationResult(
            provider_key=provider_key,
            market=market_code.value,
            verified=is_verified,
            status="HEALTHY" if is_verified else "DEGRADED",
            data_mode=validated.provenance.data_mode,
            latency_ms=elapsed_ms,
            validated_symbol=target.symbol,
            provider_token=provider_token,
            reference_price=validated.last_price,
            currency=validated.currency,
            quoted_at=validated.provenance.last_updated_at or validated.provenance.as_of,
            is_stale=validated.provenance.is_stale,
            stale_reason=validated.provenance.stale_reason,
            error_code="STALE_QUOTE" if validated.provenance.is_stale else None,
            error_message=validated.provenance.stale_reason,
            checked_at=checked_at,
        )
