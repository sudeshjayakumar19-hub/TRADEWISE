from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    get_app_settings,
    get_current_auth,
    get_db,
    require_csrf,
)
from app.core.config import Settings
from app.providers.base import ProviderUnavailableError
from app.providers.credentials import UPSTOX_PROVIDER_KEY, ProviderCredentialManager
from app.providers.rate_limiter import ProviderAuthExpiredError
from app.providers.registry import MarketDataProviderRegistry

router = APIRouter(prefix="/providers", tags=["Market Data Providers"])


class UpstoxAuthorizeUrlResponse(BaseModel):
    provider_key: str
    authorize_url: str
    state: str


class UpstoxCodeExchangeRequest(BaseModel):
    code: str = Field(min_length=4, max_length=512)


class ProviderTokenStatusResponse(BaseModel):
    provider_key: str
    has_token: bool
    is_expired: bool
    expires_at: datetime | None
    updated_at: datetime | None


def _require_personal_owner(
    auth_context: AuthContext,
    db: AsyncSession,
    app_settings: Settings,
) -> None:
    """Strictly restrict personal-mode provider credential actions to the configured owner."""
    registry = MarketDataProviderRegistry(db, app_settings)
    if not registry.is_personal_owner(auth_context.user.email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Personal-mode provider authentication is strictly restricted to the configured "
                "owner account under DATA_LICENSE_MODE='personal_single_user'."
            ),
        )


@router.get(
    "/upstox/authorize-url",
    response_model=UpstoxAuthorizeUrlResponse,
    summary="Generate Upstox OAuth2 login URL (owner-only under personal_single_user mode)",
)
async def get_upstox_authorize_url(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> UpstoxAuthorizeUrlResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    try:
        info = creds.build_upstox_authorize_url()
    except ProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return UpstoxAuthorizeUrlResponse(
        provider_key=UPSTOX_PROVIDER_KEY,
        authorize_url=info.authorize_url,
        state=info.state,
    )


@router.post(
    "/upstox/exchange-token",
    response_model=ProviderTokenStatusResponse,
    summary="Exchange Upstox OAuth code and store Fernet-encrypted token (owner-only)",
)
async def exchange_upstox_token(
    payload: UpstoxCodeExchangeRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> ProviderTokenStatusResponse:
    _require_personal_owner(auth_context, db, app_settings)
    creds = ProviderCredentialManager(db, app_settings)
    try:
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
