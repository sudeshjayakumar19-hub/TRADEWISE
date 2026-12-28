from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.core.market_hours import MarketSessionStatus
from app.providers.base import (
    CandleInterval,
    CandleRange,
    DataMode,
    ProviderHealthStatus,
    RedistributionScope,
    StreamConnectionState,
)
from app.services.indicator_service import IndicatorCategory, IndicatorKey


class DataProvenanceResponse(BaseModel):
    provider: str
    provider_key: str = "sample"
    data_mode: DataMode
    is_sample: bool
    as_of: datetime
    last_updated_at: datetime | None = None
    fetched_at: datetime | None = None
    exchange: str | None = None
    currency: Literal["INR", "USD"] | None = None
    market_status: MarketSessionStatus = "CLOSED"
    delay_minutes: int | None = None
    is_stale: bool = False
    stale_reason: str | None = None
    is_cached: bool = False
    cache_age_seconds: int | None = None
    cache_expires_at: datetime | None = None
    redistribution_scope: RedistributionScope = "SAMPLE_ONLY"
    dataset_version: str
    disclaimer: str


class QuoteSnapshotResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    last_price: Decimal | None
    previous_close: Decimal | None
    open_price: Decimal | None
    high_price: Decimal | None
    low_price: Decimal | None
    bid_price: Decimal | None
    ask_price: Decimal | None
    change: Decimal | None
    change_percent: Decimal | None
    volume: int | None
    provenance: DataProvenanceResponse


class BatchQuotesResponse(BaseModel):
    quotes: list[QuoteSnapshotResponse]


class InstrumentSnapshotResponse(BaseModel):
    id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    asset_class: Literal["EQUITY", "INDEX", "ETF"]
    sector: str | None
    tick_size: Decimal
    lot_size: int
    latest_close: Decimal | None
    previous_close: Decimal | None
    change: Decimal | None
    change_percent: Decimal | None
    latest_volume: int | None
    period_high: Decimal | None
    period_low: Decimal | None
    provenance: DataProvenanceResponse


class ExchangeSectionResponse(BaseModel):
    exchange: str
    instrument_count: int
    instruments: list[InstrumentSnapshotResponse]


class MarketOverviewResponse(BaseModel):
    market: Literal["IN", "US"]
    name: str
    currency: Literal["INR", "USD"]
    currency_symbol: str
    timezone: str
    regular_hours: str
    market_status: MarketSessionStatus
    exchanges: list[str]
    indices: list[InstrumentSnapshotResponse]
    exchange_sections: list[ExchangeSectionResponse]
    provenance: DataProvenanceResponse


class CandlePointResponse(BaseModel):
    time: int = Field(description="Unix timestamp in seconds (UTC) for Lightweight Charts")
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


class CandleSeriesResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    interval: CandleInterval
    range: CandleRange
    candles: list[CandlePointResponse]
    provenance: DataProvenanceResponse


class IndicatorPointResponse(BaseModel):
    time: int
    timestamp: datetime
    values: dict[str, float | None]


class IndicatorSeriesResponse(BaseModel):
    key: IndicatorKey
    name: str
    category: IndicatorCategory
    parameters: dict[str, int | float]
    description: str
    series: list[IndicatorPointResponse]


class IndicatorsResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    interval: CandleInterval
    range: CandleRange
    indicators: list[IndicatorSeriesResponse]
    provenance: DataProvenanceResponse


class ProviderHealthResponse(BaseModel):
    provider_key: str
    provider_name: str
    market: Literal["IN", "US"]
    status: ProviderHealthStatus
    data_mode: DataMode
    redistribution_scope: RedistributionScope
    supports_intraday: bool
    supports_streaming: bool
    ws_state: StreamConnectionState
    market_status: MarketSessionStatus
    last_success_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error_message: str | None = None
    avg_latency_ms: int | None = None
    error_count_1h: int = 0
    stale_data_detected: bool = False
    token_expires_at: datetime | None = None
    verified_live: bool = False
    freshness_age_seconds: int | None = None


class MarketProvidersStatusResponse(BaseModel):
    data_license_mode: Literal["sample", "personal_single_user", "commercial_licensed"]
    personal_owner_session_active: bool
    providers: list[ProviderHealthResponse]
