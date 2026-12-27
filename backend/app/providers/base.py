from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal, Protocol

from app.core.markets import MarketCode

DataMode = Literal["SAMPLE", "EOD", "DELAYED"]
CandleInterval = Literal["1d", "1w", "1mo"]
CandleRange = Literal["1m", "3m", "6m", "1y", "all"]


@dataclass(frozen=True, slots=True)
class DataProvenance:
    """Mandatory transparency metadata attached to every market price, candle, or indicator."""

    provider: str
    data_mode: DataMode
    is_sample: bool
    as_of: datetime
    dataset_version: str
    disclaimer: str


@dataclass(frozen=True, slots=True)
class CandlePoint:
    """Normalized historical OHLCV bar."""

    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True, slots=True)
class InstrumentSnapshot:
    """Normalized historical instrument summary strictly tied to its market and currency."""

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
    """Normalized historical candle series plus provenance envelope."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    currency: str
    interval: CandleInterval
    range_code: CandleRange
    candles: list[CandlePoint]
    provenance: DataProvenance


class MarketDataProvider(Protocol):
    """Provider-independent market data interface ready for future vetted IN/US integrations."""

    provider_name: str
    supported_markets: frozenset[MarketCode]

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

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> CandleSeriesResult | None: ...
