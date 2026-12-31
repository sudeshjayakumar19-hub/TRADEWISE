from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

NewsMarket = Literal["IN", "US", "GLOBAL"]
NewsCategoryLiteral = Literal[
    "TOP_STORIES",
    "EARNINGS",
    "EXCHANGE_FILING",
    "MACRO",
    "SECTOR",
    "CORPORATE_ACTION",
]
CorporateEventTypeLiteral = Literal[
    "EARNINGS",
    "DIVIDEND",
    "SPLIT",
    "BONUS",
    "AGM",
    "BOARD_MEETING",
]


class NewsArticleResponse(BaseModel):
    id: uuid.UUID
    provider_key: str
    headline: str
    summary: str | None = None
    publisher: str
    source_url: str
    published_at: datetime
    fetched_at: datetime
    market: NewsMarket
    category: NewsCategoryLiteral
    is_official_filing: bool
    is_sample: bool
    redistribution_scope: str
    provenance_source: str
    related_symbols: list[str] = []
    relevance_note: str | None = None


class TrendingNewsSymbolResponse(BaseModel):
    symbol: str
    market: str
    mentions: int


class NewsFeedResponse(BaseModel):
    articles: list[NewsArticleResponse] = []
    total_count: int
    trending_symbols: list[TrendingNewsSymbolResponse] = []
    data_mode: Literal["LIVE", "DELAYED", "RSS_FEED", "SAMPLE", "UNAVAILABLE"] = "SAMPLE"
    is_sample: bool = True
    last_refreshed_at: datetime | None = None
    auto_refresh_enabled: bool = False
    refresh_interval_minutes: int = 30
    disclaimer: str = (
        "Attributed headlines and summaries link directly to originating publishers or exchanges. "
        "Sample items are explicitly labelled and never presented as live breaking news."
    )


class CorporateEventResponse(BaseModel):
    id: uuid.UUID
    instrument_id: uuid.UUID | None = None
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    event_type: CorporateEventTypeLiteral
    event_date: date
    title: str
    details: str | None = None
    source: str
    source_url: str | None = None
    is_sample: bool


class MacroEventResponse(BaseModel):
    id: uuid.UUID
    region: NewsMarket
    event_name: str
    category: Literal["CENTRAL_BANK", "INFLATION", "EMPLOYMENT", "GDP", "POLICY"]
    scheduled_at: datetime
    importance: Literal["HIGH", "MEDIUM", "LOW"]
    previous_value: str | None = None
    consensus_value: str | None = None
    actual_value: str | None = None
    source: str
    source_url: str | None = None
    is_sample: bool


class NewsRefreshStatusResponse(BaseModel):
    active_provider: str
    data_mode: str
    is_sample: bool
    auto_refresh_enabled: bool
    refresh_interval_minutes: int
    last_refreshed_at: datetime | None = None
    last_status: str | None = None
    articles_count: int = 0
    corporate_events_count: int = 0
    macro_events_count: int = 0
