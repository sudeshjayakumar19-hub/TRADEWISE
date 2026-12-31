from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    get_app_settings,
    get_current_auth,
    get_db,
    get_optional_auth_context,
    get_stock_workstation_service,
    require_csrf,
)
from app.core.config import Settings
from app.providers.base import CandleInterval, CandleRange, ProviderUnavailableError
from app.providers.credentials import (
    ALPACA_PROVIDER_KEY,
    UPSTOX_PROVIDER_KEY,
    ProviderCredentialManager,
)
from app.providers.rate_limiter import ProviderAuthExpiredError
from app.providers.registry import MarketDataProviderRegistry
from app.schemas.stocks import FundamentalsProviderHealthResponse, FundamentalsSyncResponse
from app.services.fundamentals_service import FundamentalsService
from app.services.historical_sync_service import HistoricalSyncService
from app.services.provider_diagnostics_service import ProviderDiagnosticsService
from app.services.provider_mapping_service import ProviderMappingService
from app.services.stock_workstation_service import StockWorkstationService

router = APIRouter(prefix="/providers", tags=["Market Data Providers"])

PersonalProviderKey = Literal["upstox_personal", "alpaca_personal"]


class ProviderAccessResponse(BaseModel):
    is_personal_owner: bool
    data_license_mode: str


class OAuthAuthorizeUrlResponse(BaseModel):
    provider_key: str
    authorize_url: str
    state: str
    expires_at: datetime | None = None


class OAuthCodeExchangeRequest(BaseModel):
    code: str = Field(min_length=4, max_length=512)
    state: str = Field(min_length=8, max_length=256)


class ProviderTokenStatusResponse(BaseModel):
    provider_key: str
    has_token: bool
    is_expired: bool
    expires_at: datetime | None
    updated_at: datetime | None


class OwnerProviderDiagnosticCardResponse(BaseModel):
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
    unmapped_symbols: list[str]
    last_success_at: datetime | None
    freshness_age_seconds: int | None
    last_error_at: datetime | None
    last_error_message: str | None
    avg_latency_ms: int | None
    error_count_1h: int


class OwnerDiagnosticsOverviewResponse(BaseModel):
    data_license_mode: str
    in_market_provider: str
    us_market_provider: str
    providers: list[OwnerProviderDiagnosticCardResponse]
    disclaimer: str


class ProviderValidateRequest(BaseModel):
    symbol: str | None = Field(default=None, max_length=32)


class ProviderValidationResponse(BaseModel):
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
    disclaimer: str


class ProviderMappingEntryResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    asset_class: str
    isin: str | None
    provider_key: str
    provider_symbol: str
    provider_token: str
    exchange_segment: str
    is_active: bool


class ProviderMappingBootstrapResponse(BaseModel):
    isins_updated: int
    mappings_created: int
    mappings_updated: int
    mappings_unchanged: int
    total_active_mappings: int


class HistoricalSyncRequest(BaseModel):
    instrument_id: uuid.UUID
    interval: CandleInterval = "1d"
    range_code: CandleRange = "3m"


class HistoricalSyncResponse(BaseModel):
    job_id: uuid.UUID | None
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    currency: str
    interval: CandleInterval
    range_code: CandleRange
    provider_key: str
    data_source: str
    is_sample: bool
    status: str
    inserted_count: int
    updated_count: int
    skipped_duplicate_count: int
    rejected_invalid_count: int
    missing_trading_days: list[date]
    is_partial: bool


class HistoricalSyncJobResponse(BaseModel):
    id: uuid.UUID
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    provider_key: str
    interval: str
    range_code: str
    status: str
    inserted_count: int
    updated_count: int
    skipped_duplicate_count: int
    rejected_invalid_count: int
    missing_trading_days_count: int
    is_partial: bool
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


def _require_personal_owner(
    auth_context: AuthContext,
    db: AsyncSession,
    app_settings: Settings,
) -> None:
    """Strictly restrict personal-mode provider management to the configured owner."""
    registry = MarketDataProviderRegistry(db, app_settings)
    if not registry.is_personal_owner(auth_context.user.email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Personal-mode provider management is strictly restricted to the configured "
                "owner account under DATA_LICENSE_MODE='personal_single_user'."
            ),
        )


def _settings_redirect(
    app_settings: Settings,
    *,
    provider: str,
    result_status: str,
    detail: str | None = None,
) -> RedirectResponse:
    base = app_settings.FRONTEND_APP_URL.rstrip("/")
    params: dict[str, str] = {"provider": provider, "oauth_status": result_status}
    if detail:
        params["oauth_detail"] = detail[:180]
    return RedirectResponse(
        url=f"{base}/settings?{urlencode(params)}",
        status_code=status.HTTP_302_FOUND,
    )


@router.get(
    "/access",
    response_model=ProviderAccessResponse,
    summary="Check whether the current authenticated user is the configured personal owner",
)
async def get_provider_access(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderAccessResponse:
    registry = MarketDataProviderRegistry(db, app_settings)
    return ProviderAccessResponse(
        is_personal_owner=registry.is_personal_owner(auth_context.user.email),
        data_license_mode=app_settings.DATA_LICENSE_MODE,
    )


# --- Owner-Only Diagnostics, Mapping & Historical Sync Controls ---


@router.get(
    "/diagnostics",
    response_model=OwnerDiagnosticsOverviewResponse,
    summary="Owner-only secret-free readiness, mapping coverage, and stream diagnostics",
)
async def get_owner_diagnostics(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> OwnerDiagnosticsOverviewResponse:
    _require_personal_owner(auth_context, db, app_settings)
    svc = ProviderDiagnosticsService(db, app_settings)
    overview = await svc.get_owner_overview()
    return OwnerDiagnosticsOverviewResponse(
        data_license_mode=overview.data_license_mode,
        in_market_provider=overview.in_market_provider,
        us_market_provider=overview.us_market_provider,
        providers=[
            OwnerProviderDiagnosticCardResponse(
                provider_key=c.provider_key,
                provider_name=c.provider_name,
                market=c.market,
                currency=c.currency,
                configured_for_market=c.configured_for_market,
                credentials_configured=c.credentials_configured,
                oauth_configured=c.oauth_configured,
                auth_mode=c.auth_mode,
                has_token=c.has_token,
                token_expired=c.token_expired,
                token_expires_at=c.token_expires_at,
                status=c.status,
                verified_live=c.verified_live,
                ws_state=c.ws_state,
                ws_active_subscriptions=c.ws_active_subscriptions,
                market_status=c.market_status,
                mapped_instruments=c.mapped_instruments,
                eligible_instruments=c.eligible_instruments,
                total_market_instruments=c.total_market_instruments,
                unmapped_symbols=list(c.unmapped_symbols),
                last_success_at=c.last_success_at,
                freshness_age_seconds=c.freshness_age_seconds,
                last_error_at=c.last_error_at,
                last_error_message=c.last_error_message,
                avg_latency_ms=c.avg_latency_ms,
                error_count_1h=c.error_count_1h,
            )
            for c in overview.providers
        ],
        disclaimer=overview.disclaimer,
    )


@router.post(
    "/{provider_key}/validate",
    response_model=ProviderValidationResponse,
    summary="Run an owner-only real connection and quote validation probe",
)
async def validate_provider_connection(
    provider_key: PersonalProviderKey,
    payload: ProviderValidateRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderValidationResponse:
    _require_personal_owner(auth_context, db, app_settings)
    svc = ProviderDiagnosticsService(db, app_settings)
    result = await svc.validate_provider_connection(
        provider_key=provider_key,
        symbol=payload.symbol,
    )
    return ProviderValidationResponse(
        provider_key=result.provider_key,
        market=result.market,
        verified=result.verified,
        status=result.status,
        data_mode=result.data_mode,
        latency_ms=result.latency_ms,
        validated_symbol=result.validated_symbol,
        provider_token=result.provider_token,
        reference_price=result.reference_price,
        currency=result.currency,
        quoted_at=result.quoted_at,
        is_stale=result.is_stale,
        stale_reason=result.stale_reason,
        error_code=result.error_code,
        error_message=result.error_message,
        checked_at=result.checked_at,
        disclaimer=result.disclaimer,
    )


@router.get(
    "/mappings",
    response_model=list[ProviderMappingEntryResponse],
    summary="List verified ISINs and provider instrument mappings (owner-only)",
)
async def list_provider_mappings(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
    provider_key: Annotated[PersonalProviderKey | None, Query()] = None,
    market: Annotated[Literal["IN", "US"] | None, Query()] = None,
) -> list[ProviderMappingEntryResponse]:
    _require_personal_owner(auth_context, db, app_settings)
    entries = await ProviderMappingService(db).list_mappings(
        provider_key=provider_key,
        market=market,
    )
    return [
        ProviderMappingEntryResponse(
            instrument_id=e.instrument_id,
            symbol=e.symbol,
            exchange=e.exchange,
            market=e.market,
            asset_class=e.asset_class,
            isin=e.isin,
            provider_key=e.provider_key,
            provider_symbol=e.provider_symbol,
            provider_token=e.provider_token,
            exchange_segment=e.exchange_segment,
            is_active=e.is_active,
        )
        for e in entries
    ]


@router.post(
    "/mappings/bootstrap",
    response_model=ProviderMappingBootstrapResponse,
    summary="Idempotently populate verified ISINs and provider mappings (owner-only)",
)
async def bootstrap_provider_mappings(
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderMappingBootstrapResponse:
    _require_personal_owner(auth_context, db, app_settings)
    report = await ProviderMappingService(db).bootstrap_verified_mappings(commit=True)
    return ProviderMappingBootstrapResponse(
        isins_updated=report.isins_updated,
        mappings_created=report.mappings_created,
        mappings_updated=report.mappings_updated,
        mappings_unchanged=report.mappings_unchanged,
        total_active_mappings=report.total_active_mappings,
    )


@router.post(
    "/{provider_key}/sync-history",
    response_model=HistoricalSyncResponse,
    summary="Trigger idempotent historical OHLCV sync for an instrument (owner-only)",
)
async def sync_provider_history(
    provider_key: PersonalProviderKey,
    payload: HistoricalSyncRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> HistoricalSyncResponse:
    _require_personal_owner(auth_context, db, app_settings)
    expected_market = "IN" if provider_key == UPSTOX_PROVIDER_KEY else "US"
    configured = (
        app_settings.IN_MARKET_PROVIDER
        if expected_market == "IN"
        else app_settings.US_MARKET_PROVIDER
    )
    if configured != provider_key:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Provider '{provider_key}' is not currently selected for {expected_market} "
                f"(active: '{configured}')."
            ),
        )

    sync_svc = HistoricalSyncService(db, app_settings)
    report = await sync_svc.sync_instrument_candles(
        instrument_id=payload.instrument_id,
        interval=payload.interval,
        range_code=payload.range_code,
        acting_user_email=auth_context.user.email,
        triggered_by_user_id=auth_context.user.id,
    )
    return HistoricalSyncResponse(
        job_id=report.job_id,
        instrument_id=report.instrument_id,
        symbol=report.symbol,
        exchange=report.exchange,
        market=report.market,
        currency=report.currency,
        interval=report.interval,
        range_code=report.range_code,
        provider_key=report.provider_key,
        data_source=report.data_source,
        is_sample=report.is_sample,
        status=report.status,
        inserted_count=report.inserted_count,
        updated_count=report.updated_count,
        skipped_duplicate_count=report.skipped_duplicate_count,
        rejected_invalid_count=report.rejected_invalid_count,
        missing_trading_days=list(report.missing_trading_days),
        is_partial=report.is_partial,
    )


@router.get(
    "/sync-jobs",
    response_model=list[HistoricalSyncJobResponse],
    summary="List recent historical OHLCV sync jobs and outcomes (owner-only)",
)
async def list_sync_jobs(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
    provider_key: Annotated[PersonalProviderKey | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[HistoricalSyncJobResponse]:
    _require_personal_owner(auth_context, db, app_settings)
    jobs = await HistoricalSyncService(db, app_settings).list_recent_sync_jobs(
        limit=limit,
        provider_key=provider_key,
    )
    return [
        HistoricalSyncJobResponse(
            id=j.id,
            instrument_id=j.instrument_id,
            symbol=j.symbol,
            exchange=j.exchange,
            market=j.market,
            provider_key=j.provider_key,
            interval=j.interval,
            range_code=j.range_code,
            status=j.status,
            inserted_count=j.inserted_count,
            updated_count=j.updated_count,
            skipped_duplicate_count=j.skipped_duplicate_count,
            rejected_invalid_count=j.rejected_invalid_count,
            missing_trading_days_count=j.missing_trading_days_count,
            is_partial=j.is_partial,
            error_message=j.error_message,
            started_at=j.started_at,
            completed_at=j.completed_at,
        )
        for j in jobs
    ]


# --- Upstox OAuth 2.0 (Session-Bound Single-Use State + Encrypted Token) ---


@router.get(
    "/upstox/authorize-url",
    response_model=OAuthAuthorizeUrlResponse,
    summary="Generate Upstox OAuth2 URL with session-bound single-use CSRF state (owner-only)",
)
async def get_upstox_authorize_url(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> OAuthAuthorizeUrlResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    raw_state, expires_at = await creds.issue_oauth_state(
        provider_key=UPSTOX_PROVIDER_KEY,
        user_id=auth_context.user.id,
        session_id=auth_context.session.id,
    )
    try:
        info = creds.build_upstox_authorize_url(state=raw_state)
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return OAuthAuthorizeUrlResponse(
        provider_key=UPSTOX_PROVIDER_KEY,
        authorize_url=info.authorize_url,
        state=info.state,
        expires_at=expires_at,
    )


@router.post(
    "/upstox/exchange-token",
    response_model=ProviderTokenStatusResponse,
    summary="Validate state, exchange Upstox OAuth code, and store encrypted token (owner-only)",
)
async def exchange_upstox_token(
    payload: OAuthCodeExchangeRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderTokenStatusResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    try:
        await creds.consume_oauth_state(
            provider_key=UPSTOX_PROVIDER_KEY,
            state=payload.state,
            user_id=auth_context.user.id,
            session_id=auth_context.session.id,
        )
        meta = await creds.exchange_upstox_code(
            code=payload.code,
            updated_by_user_id=auth_context.user.id,
        )
    except ProviderAuthExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return ProviderTokenStatusResponse(
        provider_key=meta.provider_key,
        has_token=meta.has_token,
        is_expired=meta.is_expired,
        expires_at=meta.expires_at,
        updated_at=meta.updated_at,
    )


@router.get(
    "/upstox/callback",
    include_in_schema=True,
    summary="Owner-only Upstox OAuth redirect callback validating session-bound state",
)
async def upstox_oauth_callback(
    code: Annotated[str, Query(min_length=4, max_length=512)],
    state: Annotated[str, Query(min_length=8, max_length=256)],
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> RedirectResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    try:
        await creds.consume_oauth_state(
            provider_key=UPSTOX_PROVIDER_KEY,
            state=state,
            user_id=auth_context.user.id,
            session_id=auth_context.session.id,
        )
        await creds.exchange_upstox_code(
            code=code,
            updated_by_user_id=auth_context.user.id,
        )
    except (ProviderAuthExpiredError, ProviderUnavailableError) as exc:
        return _settings_redirect(
            app_settings,
            provider=UPSTOX_PROVIDER_KEY,
            result_status="error",
            detail=str(exc),
        )
    return _settings_redirect(
        app_settings,
        provider=UPSTOX_PROVIDER_KEY,
        result_status="connected",
    )


@router.get(
    "/upstox/token-status",
    response_model=ProviderTokenStatusResponse,
    summary="Inspect secret-free Upstox OAuth token expiry status (owner-only)",
)
async def get_upstox_token_status(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderTokenStatusResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    meta = await creds.get_token_metadata(UPSTOX_PROVIDER_KEY)
    return ProviderTokenStatusResponse(
        provider_key=meta.provider_key,
        has_token=meta.has_token,
        is_expired=meta.is_expired,
        expires_at=meta.expires_at,
        updated_at=meta.updated_at,
    )


@router.delete(
    "/upstox/token",
    response_model=ProviderTokenStatusResponse,
    summary="Revoke and delete stored encrypted Upstox OAuth token (owner-only)",
)
async def revoke_upstox_token(
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderTokenStatusResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    await creds.revoke_oauth_token(UPSTOX_PROVIDER_KEY)
    meta = await creds.get_token_metadata(UPSTOX_PROVIDER_KEY)
    return ProviderTokenStatusResponse(
        provider_key=meta.provider_key,
        has_token=meta.has_token,
        is_expired=meta.is_expired,
        expires_at=meta.expires_at,
        updated_at=meta.updated_at,
    )


# --- Alpaca Read-Only OAuth 2.0 (Session-Bound Single-Use State + Encrypted Token) ---


@router.get(
    "/alpaca/authorize-url",
    response_model=OAuthAuthorizeUrlResponse,
    summary="Generate read-only Alpaca OAuth2 URL with session-bound CSRF state (owner-only)",
)
async def get_alpaca_authorize_url(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> OAuthAuthorizeUrlResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    raw_state, expires_at = await creds.issue_oauth_state(
        provider_key=ALPACA_PROVIDER_KEY,
        user_id=auth_context.user.id,
        session_id=auth_context.session.id,
    )
    try:
        info = creds.build_alpaca_authorize_url(state=raw_state, expires_at=expires_at)
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return OAuthAuthorizeUrlResponse(
        provider_key=ALPACA_PROVIDER_KEY,
        authorize_url=info.authorize_url,
        state=info.state,
        expires_at=expires_at,
    )


@router.post(
    "/alpaca/exchange-token",
    response_model=ProviderTokenStatusResponse,
    summary="Validate state, exchange Alpaca OAuth code, and store encrypted token (owner-only)",
)
async def exchange_alpaca_token(
    payload: OAuthCodeExchangeRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderTokenStatusResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    try:
        await creds.consume_oauth_state(
            provider_key=ALPACA_PROVIDER_KEY,
            state=payload.state,
            user_id=auth_context.user.id,
            session_id=auth_context.session.id,
        )
        meta = await creds.exchange_alpaca_code(
            code=payload.code,
            updated_by_user_id=auth_context.user.id,
        )
    except ProviderAuthExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return ProviderTokenStatusResponse(
        provider_key=meta.provider_key,
        has_token=meta.has_token,
        is_expired=meta.is_expired,
        expires_at=meta.expires_at,
        updated_at=meta.updated_at,
    )


@router.get(
    "/alpaca/callback",
    include_in_schema=True,
    summary="Owner-only Alpaca OAuth redirect callback validating session-bound state",
)
async def alpaca_oauth_callback(
    code: Annotated[str, Query(min_length=4, max_length=512)],
    state: Annotated[str, Query(min_length=8, max_length=256)],
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> RedirectResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    try:
        await creds.consume_oauth_state(
            provider_key=ALPACA_PROVIDER_KEY,
            state=state,
            user_id=auth_context.user.id,
            session_id=auth_context.session.id,
        )
        await creds.exchange_alpaca_code(
            code=code,
            updated_by_user_id=auth_context.user.id,
        )
    except (ProviderAuthExpiredError, ProviderUnavailableError) as exc:
        return _settings_redirect(
            app_settings,
            provider=ALPACA_PROVIDER_KEY,
            result_status="error",
            detail=str(exc),
        )
    return _settings_redirect(
        app_settings,
        provider=ALPACA_PROVIDER_KEY,
        result_status="connected",
    )


@router.get(
    "/alpaca/token-status",
    response_model=ProviderTokenStatusResponse,
    summary="Inspect secret-free Alpaca OAuth token status (owner-only)",
)
async def get_alpaca_token_status(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderTokenStatusResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    meta = await creds.get_token_metadata(ALPACA_PROVIDER_KEY)
    return ProviderTokenStatusResponse(
        provider_key=meta.provider_key,
        has_token=meta.has_token,
        is_expired=meta.is_expired,
        expires_at=meta.expires_at,
        updated_at=meta.updated_at,
    )


@router.delete(
    "/alpaca/token",
    response_model=ProviderTokenStatusResponse,
    summary="Revoke and delete stored encrypted Alpaca OAuth token (owner-only)",
)
async def revoke_alpaca_token(
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderTokenStatusResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    await creds.revoke_oauth_token(ALPACA_PROVIDER_KEY)
    meta = await creds.get_token_metadata(ALPACA_PROVIDER_KEY)
    return ProviderTokenStatusResponse(
        provider_key=meta.provider_key,
        has_token=meta.has_token,
        is_expired=meta.is_expired,
        expires_at=meta.expires_at,
        updated_at=meta.updated_at,
    )


class FundamentalsSyncRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    exchange: str | None = Field(default=None, max_length=16)
    market: str | None = Field(default=None, max_length=8)


@router.get(
    "/fundamentals/health",
    response_model=list[FundamentalsProviderHealthResponse],
    summary="Get secret-free health & licensing status of India and US fundamentals providers",
)
async def get_fundamentals_providers_health(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> list[FundamentalsProviderHealthResponse]:
    acting_email = auth_context.user.email if auth_context is not None else None
    service = FundamentalsService(db, app_settings)
    return await service.get_providers_health(acting_user_email=acting_email)


@router.post(
    "/fundamentals/{provider_key}/sync",
    response_model=FundamentalsSyncResponse,
    summary="Trigger idempotent fundamentals provider sync for an instrument (owner-only)",
)
async def sync_fundamentals_for_instrument(
    provider_key: str,
    payload: FundamentalsSyncRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
    workstation_service: Annotated[
        StockWorkstationService, Depends(get_stock_workstation_service)
    ],
) -> FundamentalsSyncResponse:
    primary, _ = await workstation_service.resolve_instrument(
        symbol_param=payload.symbol,
        exchange=payload.exchange,
        market=payload.market,
    )
    service = FundamentalsService(db, app_settings)
    try:
        return await service.trigger_owner_sync(
            provider_key=provider_key,
            instrument=primary,
            acting_user_email=auth_context.user.email,
        )
    except (ProviderUnavailableError, ProviderAuthExpiredError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
