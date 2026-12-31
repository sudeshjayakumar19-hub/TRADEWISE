from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import constant_time_equals, hash_token, utc_now
from app.models.user import User, UserSession
from app.repositories.auth_repo import AuthRepository
from app.services.ai_research_service import AIResearchStudioService
from app.services.alerts_service import AlertsAndNotificationsService
from app.services.auth_service import AuthService
from app.services.backtest.service import BacktestService
from app.services.education_service import EducationService
from app.services.email_service import EmailService
from app.services.health_service import HealthService
from app.services.journal_service import JournalService
from app.services.market_service import MarketService
from app.services.news_service import NewsAndEventsService
from app.services.paper_trading_service import PaperTradingService
from app.services.portfolio_service import PortfolioAnalyticsService
from app.services.risk_calculator_service import RiskCalculatorService
from app.services.stock_research_service import StockResearchService
from app.services.stock_workstation_service import StockWorkstationService
from app.services.user_service import UserService
from app.services.watchlist_service import WatchlistService


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Verified authenticated user and active session resolved solely from the HttpOnly cookie."""

    user: User
    session: UserSession


def get_app_settings() -> Settings:
    return get_settings()


def get_health_service(
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> HealthService:
    return HealthService(app_settings=app_settings)


def get_email_service(
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> EmailService:
    return EmailService(app_settings=app_settings)


def get_auth_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
    email_service: Annotated[EmailService, Depends(get_email_service)],
) -> AuthService:
    return AuthService(db=db, app_settings=app_settings, email_service=email_service)


def get_user_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UserService:
    return UserService(db=db)


def get_market_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> MarketService:
    return MarketService(db=db, app_settings=app_settings)


def get_watchlist_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> WatchlistService:
    return WatchlistService(db=db, app_settings=app_settings)


def get_paper_trading_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> PaperTradingService:
    return PaperTradingService(db=db, app_settings=app_settings)


def get_education_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EducationService:
    return EducationService(db=db)


def get_risk_calculator_service() -> RiskCalculatorService:
    return RiskCalculatorService()


def get_journal_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> JournalService:
    return JournalService(db=db)


def get_backtest_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BacktestService:
    return BacktestService(db=db)


def get_stock_workstation_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> StockWorkstationService:
    return StockWorkstationService(db=db, app_settings=app_settings)


def get_stock_research_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> StockResearchService:
    return StockResearchService(db=db, app_settings=app_settings)


def get_portfolio_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> PortfolioAnalyticsService:
    return PortfolioAnalyticsService(db=db, app_settings=app_settings)


def get_news_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> NewsAndEventsService:
    return NewsAndEventsService(db=db, app_settings=app_settings)


def get_alerts_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> AlertsAndNotificationsService:
    return AlertsAndNotificationsService(db=db, app_settings=app_settings)


def get_ai_research_service(
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> AIResearchStudioService:
    return AIResearchStudioService(db=db, app_settings=app_settings)


async def get_optional_auth_context(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthContext | None:
    """Resolve authenticated user and session from the HttpOnly session cookie when valid."""
    raw_session_token = request.cookies.get(app_settings.SESSION_COOKIE_NAME)
    if not raw_session_token:
        return None

    now = utc_now()
    auth_repo = AuthRepository(db)
    session_obj = await auth_repo.get_active_session_by_token_hash(
        hash_token(raw_session_token),
        now=now,
    )
    if session_obj is None or session_obj.user is None or not session_obj.user.is_active:
        return None

    session_obj.last_seen_at = now
    await db.commit()
    return AuthContext(user=session_obj.user, session=session_obj)


async def get_current_auth(
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
) -> AuthContext:
    """Require a valid server-side authenticated session."""
    if auth_context is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return auth_context


def _is_allowed_origin(origin_value: str, app_settings: Settings) -> bool:
    normalized = origin_value.rstrip("/")
    allowed = {origin.rstrip("/") for origin in app_settings.CORS_ORIGINS}
    allowed.add(app_settings.FRONTEND_APP_URL.rstrip("/"))
    return normalized in allowed


async def require_csrf(
    request: Request,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthContext:
    """Enforce Origin check and session-bound double-submit CSRF token on state-changing routes."""
    origin_header = request.headers.get("origin")
    if origin_header and not _is_allowed_origin(origin_header, app_settings):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid request origin.",
        )

    referer_header = request.headers.get("referer")
    if not origin_header and referer_header:
        parsed = urlparse(referer_header)
        if parsed.scheme and parsed.netloc:
            referer_origin = f"{parsed.scheme}://{parsed.netloc}"
            if not _is_allowed_origin(referer_origin, app_settings):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid request referer.",
                )

    csrf_cookie = request.cookies.get(app_settings.CSRF_COOKIE_NAME)
    csrf_header = request.headers.get("x-csrf-token")
    if not csrf_cookie or not csrf_header:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing.",
        )

    if not constant_time_equals(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token mismatch.",
        )

    if not constant_time_equals(hash_token(csrf_header), auth_context.session.csrf_token_hash):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token invalid for active session.",
        )

    return auth_context


__all__ = [
    "AuthContext",
    "get_ai_research_service",
    "get_alerts_service",
    "get_app_settings",
    "get_auth_service",
    "get_backtest_service",
    "get_current_auth",
    "get_db",
    "get_education_service",
    "get_email_service",
    "get_health_service",
    "get_journal_service",
    "get_market_service",
    "get_news_service",
    "get_optional_auth_context",
    "get_paper_trading_service",
    "get_portfolio_service",
    "get_risk_calculator_service",
    "get_stock_research_service",
    "get_stock_workstation_service",
    "get_user_service",
    "get_watchlist_service",
    "require_csrf",
]
