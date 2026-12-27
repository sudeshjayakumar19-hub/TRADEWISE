from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Protocol

from app.core.markets import MarketCode
from app.providers.base import DataProvenance

NewsCategory = Literal[
    "TOP_STORIES",
    "EARNINGS",
    "EXCHANGE_FILING",
    "MACRO",
    "SECTOR",
    "CORPORATE_ACTION",
]
CorporateEventType = Literal["EARNINGS", "DIVIDEND", "SPLIT", "BONUS", "AGM", "BOARD_MEETING"]
NotificationChannel = Literal["IN_APP", "WEB_PUSH"]


@dataclass(frozen=True, slots=True)
class NewsArticleItem:
    """Attributed financial news or official exchange announcement record."""

    external_id: str
    headline: str
    summary: str | None
    publisher: str
    source_url: str
    published_at: datetime
    market: MarketCode | None
    category: NewsCategory
    is_official_filing: bool
    related_symbols: tuple[str, ...]
    provenance_source: str


@dataclass(frozen=True, slots=True)
class CorporateEventItem:
    """Structured earnings or corporate action calendar entry."""

    instrument_id: uuid.UUID | None
    symbol: str
    exchange: str
    market: MarketCode
    event_type: CorporateEventType
    event_date: date
    title: str
    details: str | None
    source: str


@dataclass(frozen=True, slots=True)
class ScreenerFilterSpec:
    """Market-scoped stock screener query criteria (strictly preserving IN/US separation)."""

    market: MarketCode
    exchanges: tuple[str, ...] = ()
    sectors: tuple[str, ...] = ()
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    min_volume: int | None = None
    min_change_percent: Decimal | None = None
    max_change_percent: Decimal | None = None


@dataclass(frozen=True, slots=True)
class AIResearchCitation:
    """Verifiable provenance reference required on every AI-assisted research statement."""

    source_label: str
    as_of: datetime
    data_mode: str
    url: str | None = None


@dataclass(frozen=True, slots=True)
class AIResearchContextPacket:
    """Grounded market & metadata snapshot passed to future AI Stock Research workflows."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: MarketCode
    currency: str
    provenance: DataProvenance
    citations: tuple[AIResearchCitation, ...]
    disclaimer: str


@dataclass(frozen=True, slots=True)
class NotificationEvent:
    """User-scoped alert or notification payload ready for in-app & PWA Web Push delivery."""

    user_id: uuid.UUID
    event_type: str
    title: str
    body: str
    channel: NotificationChannel
    created_at: datetime
    deep_link: str | None = None


class NewsFeedProvider(Protocol):
    """Contract for future verified India/US market news and exchange filing feeds."""

    provider_key: str

    async def list_latest_news(
        self,
        *,
        market: MarketCode | None = None,
        symbol: str | None = None,
        category: NewsCategory | None = None,
        limit: int = 30,
    ) -> list[NewsArticleItem]: ...


class CorporateEventsProvider(Protocol):
    """Contract for future earnings & corporate action calendar providers."""

    provider_key: str

    async def list_upcoming_events(
        self,
        *,
        market: MarketCode,
        from_date: date,
        to_date: date,
        symbol: str | None = None,
    ) -> list[CorporateEventItem]: ...


class NotificationDispatcher(Protocol):
    """Contract for future in-app & mobile PWA Web Push notification delivery."""

    async def dispatch(self, event: NotificationEvent) -> bool: ...
