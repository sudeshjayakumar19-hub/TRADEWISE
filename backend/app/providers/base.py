from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal, Protocol

from app.core.market_hours import MarketSessionStatus
from app.core.markets import MarketCode

DataMode = Literal["REALTIME", "DELAYED", "EOD", "SAMPLE", "UNAVAILABLE"]
RedistributionScope = Literal["SAMPLE_ONLY", "PERSONAL_ONLY", "COMMERCIAL_DISPLAY"]
ProviderHealthStatus = Literal[
    "HEALTHY",
    "DEGRADED",
    "TOKEN_EXPIRED",
    "CIRCUIT_OPEN",
    "UNCONFIGURED",
    "SAMPLE_ONLY",
]
StreamConnectionState = Literal[
    "CONNECTED",
    "CONNECTING",
    "POLLING_FALLBACK",
    "DISCONNECTED",
    "UNSUPPORTED",
]
CandleInterval = Literal["1m", "5m", "15m", "1h", "1d", "1w", "1mo"]
CandleRange = Literal["1d", "5d", "1m", "3m", "6m", "1y", "all"]


class ProviderUnavailableError(RuntimeError):
    """Raised when a configured external market data provider cannot serve verified data."""

    def __init__(self, provider_key: str, reason: str) -> None:
        self.provider_key = provider_key
        self.reason = reason
        super().__init__(f"Provider '{provider_key}' unavailable: {reason}")


@dataclass(frozen=True, slots=True)
class DataProvenance:
    """Mandatory transparency metadata attached to every quote, candle, snapshot, or indicator."""

    provider: str
    data_mode: DataMode
    is_sample: bool
    as_of: datetime
    dataset_version: str
    disclaimer: str
    provider_key: str = "sample"
    exchange: str | None = None
    currency: str | None = None
    market_status: MarketSessionStatus = "CLOSED"
    delay_minutes: int | None = None
    last_updated_at: datetime | None = None
    fetched_at: datetime | None = None
    is_stale: bool = False
    stale_reason: str | None = None
    is_cached: bool = False
    cache_age_seconds: int | None = None
    cache_expires_at: datetime | None = None
    redistribution_scope: RedistributionScope = "SAMPLE_ONLY"

    def __post_init__(self) -> None:
        if self.last_updated_at is None:
            object.__setattr__(self, "last_updated_at", self.as_of)


@dataclass(frozen=True, slots=True)
class CandlePoint:
    """Normalized historical or intraday OHLCV bar."""

    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True, slots=True)
class QuoteSnapshot:
    """Normalized point-in-time quote with mandatory currency, exchange, and provenance."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    currency: str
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
    provenance: DataProvenance


@dataclass(frozen=True, slots=True)
class InstrumentSnapshot:
    """Normalized instrument summary strictly tied to its market, exchange, and currency."""

    id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    currency: str
    name: str
    asset_class: str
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
    provenance: DataProvenance


@dataclass(frozen=True, slots=True)
class CandleSeriesResult:
    """Normalized candle series plus mandatory provenance envelope."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    currency: str
    interval: CandleInterval
    range_code: CandleRange
    candles: list[CandlePoint]
    provenance: DataProvenance


@dataclass(frozen=True, slots=True)
class ProviderHealthReport:
    """Secret-free operational & compliance status for a market data provider."""

    provider_key: str
    provider_name: str
    market: MarketCode
    status: ProviderHealthStatus
    data_mode: DataMode
    redistribution_scope: RedistributionScope
    supports_intraday: bool
    supports_streaming: bool
    ws_state: StreamConnectionState
    last_success_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error_message: str | None = None
    avg_latency_ms: int | None = None
    error_count_1h: int = 0
    stale_data_detected: bool = False
    token_expires_at: datetime | None = None
    verified_live: bool = False
    freshness_age_seconds: int | None = None


class MarketDataProvider(Protocol):
    """Provider-independent market data contract for sample, personal, and commercial feeds."""

    provider_key: str
    provider_name: str
    supported_markets: frozenset[MarketCode]
    redistribution_scope: RedistributionScope
    supported_intervals: frozenset[CandleInterval]
    supports_streaming: bool

    async def list_instrument_snapshots(
        self,
        *,
        market: MarketCode,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[InstrumentSnapshot]: ...

    async def get_instrument_snapshot(
        self,
        *,
        instrument_id: uuid.UUID,
    ) -> InstrumentSnapshot | None: ...

    async def get_quote(
        self,
        *,
        instrument_id: uuid.UUID,
    ) -> QuoteSnapshot | None: ...

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, QuoteSnapshot]: ...

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> CandleSeriesResult | None: ...

    async def health_check(self, *, market: MarketCode) -> ProviderHealthReport: ...


class StreamingMarketDataProvider(MarketDataProvider, Protocol):
    """Optional streaming extension implemented by WebSocket-capable providers (M1.3+)."""

    async def subscribe_quotes(self, *, instrument_ids: Sequence[uuid.UUID]) -> None: ...

    async def unsubscribe_quotes(self, *, instrument_ids: Sequence[uuid.UUID]) -> None: ...

    def stream_ticks(self) -> AsyncIterator[QuoteSnapshot]: ...
