from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.news import _parse_configured_rss_feeds
from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.logging import configure_logging
from app.providers.engine import aclose_market_data_engine, get_market_data_engine
from app.services.news_service import NewsAndEventsService

logger = logging.getLogger(__name__)


async def _news_auto_refresh_loop() -> None:
    """Periodic background refresh when NEWS_AUTO_REFRESH_ENABLED=True outside sample mode."""
    interval_sec = max(60, int(settings.NEWS_REFRESH_INTERVAL_MINUTES) * 60)
    feeds = _parse_configured_rss_feeds(settings.NEWS_RSS_FEEDS_JSON)
    while True:
        try:
            async with AsyncSessionLocal() as db:
                svc = NewsAndEventsService(db=db, app_settings=settings)
                await svc.refresh_feeds(rss_feeds=feeds)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # pragma: no cover - background loop guard
            logger.warning("Scheduled news refresh failed: %s", exc)
        await asyncio.sleep(interval_sec)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage startup logging and clean async database engine disposal on shutdown."""
    configure_logging(settings.LOG_LEVEL)
    logger.info(
        "Starting %s v%s (env=%s, db_dialect=%s)",
        settings.APP_NAME,
        settings.APP_VERSION,
        settings.ENVIRONMENT,
        settings.database_dialect,
    )
    get_market_data_engine(settings)
    news_task: asyncio.Task[None] | None = None
    if settings.NEWS_AUTO_REFRESH_ENABLED and settings.DATA_LICENSE_MODE != "sample":
        news_task = asyncio.create_task(_news_auto_refresh_loop())
    yield
    if news_task is not None:
        news_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await news_task
    await aclose_market_data_engine()
    await engine.dispose()
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "TRADEWISE backend API for multi-user trading education, "
            "market analysis, and paper trading across Indian and US markets."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-CSRF-Token"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    application.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)

    @application.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "health": f"{settings.API_V1_PREFIX}/health",
        }

    return application


app = create_app()
