from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import (
    AuthContext,
    get_app_settings,
    get_news_service,
    get_optional_auth_context,
    require_csrf,
)
from app.core.config import Settings
from app.schemas.news import (
    CorporateEventResponse,
    MacroEventResponse,
    NewsFeedResponse,
    NewsRefreshStatusResponse,
)
from app.services.news_service import NewsAndEventsService

router = APIRouter(tags=["Market News & Events Intelligence"])


def _parse_configured_rss_feeds(raw_json: str) -> list[tuple[str, str]]:
    try:
        parsed = json.loads(raw_json or "[]")
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    feeds: list[tuple[str, str]] = []
    for item in parsed:
        if isinstance(item, dict) and item.get("url"):
            mkt = str(item.get("market", "GLOBAL")).upper()
            feeds.append((mkt if mkt in {"IN", "US", "GLOBAL"} else "GLOBAL", str(item["url"])))
    return feeds


@router.get(
    "/news",
    response_model=NewsFeedResponse,
    summary="List attributed market news and official exchange filings",
)
async def list_market_news(
    service: Annotated[NewsAndEventsService, Depends(get_news_service)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
    market: Annotated[str, Query(max_length=12)] = "ALL",
    category: Annotated[str | None, Query(max_length=32)] = None,
    symbol: Annotated[str | None, Query(max_length=24)] = None,
    official_only: Annotated[bool, Query()] = False,
    watchlist_only: Annotated[bool, Query()] = False,
    q: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 40,
) -> NewsFeedResponse:
    return await service.list_news(
        market=market,
        category=category,
        symbol=symbol,
        official_only=official_only,
        watchlist_only=watchlist_only,
        q=q,
        limit=limit,
        user_id=auth_context.user.id if auth_context else None,
    )


@router.get(
    "/news/status",
    response_model=NewsRefreshStatusResponse,
    summary="Get market news provider status, last refresh timestamp and auto-refresh config",
)
async def get_news_status(
    service: Annotated[NewsAndEventsService, Depends(get_news_service)],
) -> NewsRefreshStatusResponse:
    return await service.get_refresh_status()


@router.post(
    "/news/refresh",
    response_model=NewsRefreshStatusResponse,
    summary="Trigger idempotent refresh of configured news feeds (owner-only)",
)
async def refresh_market_news(
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[NewsAndEventsService, Depends(get_news_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> NewsRefreshStatusResponse:
    owner_email = app_settings.PERSONAL_DATA_OWNER_EMAIL
    if not owner_email or auth_context.user.email.lower() != owner_email.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the configured platform owner can manually trigger feed refreshes.",
        )
    feeds = _parse_configured_rss_feeds(app_settings.NEWS_RSS_FEEDS_JSON)
    return await service.refresh_feeds(rss_feeds=feeds)


@router.get(
    "/events/corporate",
    response_model=list[CorporateEventResponse],
    summary="List earnings calendar, dividends, stock splits, bonuses, AGMs and board meetings",
)
async def list_corporate_events(
    service: Annotated[NewsAndEventsService, Depends(get_news_service)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
    market: Annotated[str, Query(max_length=12)] = "ALL",
    symbol: Annotated[str | None, Query(max_length=24)] = None,
    event_type: Annotated[str | None, Query(max_length=24)] = None,
    scope: Annotated[str, Query(max_length=16)] = "all",
    watchlist_only: Annotated[bool, Query()] = False,
) -> list[CorporateEventResponse]:
    return await service.list_corporate_events(
        market=market,
        symbol=symbol,
        event_type=event_type,
        scope=scope,
        watchlist_only=watchlist_only,
        user_id=auth_context.user.id if auth_context else None,
    )


@router.get(
    "/events/macro",
    response_model=list[MacroEventResponse],
    summary="List India, US and global macroeconomic calendar events",
)
async def list_macro_events(
    service: Annotated[NewsAndEventsService, Depends(get_news_service)],
    region: Annotated[str, Query(max_length=12)] = "ALL",
    importance: Annotated[str, Query(max_length=12)] = "ALL",
) -> list[MacroEventResponse]:
    return await service.list_macro_events(
        region=region,
        importance=importance,
    )
