from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.providers.base import CandleInterval, CandleRange, DataMode
from app.services.indicator_service import IndicatorCategory, IndicatorKey


class DataProvenanceResponse(BaseModel):
    provider: str
    data_mode: DataMode
    is_sample: bool
    as_of: datetime
    dataset_version: str
    disclaimer: str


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
