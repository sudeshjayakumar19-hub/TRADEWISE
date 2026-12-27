"""Pluggable market data provider adapters (sample-first in Phase 1)."""

from app.providers.base import (
    CandleInterval,
    CandlePoint,
    CandleRange,
    CandleSeriesResult,
    DataProvenance,
    InstrumentSnapshot,
    MarketDataProvider,
)
from app.providers.registry import MarketDataProviderRegistry
from app.providers.sample_provider import SampleDatasetProvider

__all__ = [
    "CandleInterval",
    "CandlePoint",
    "CandleRange",
    "CandleSeriesResult",
    "DataProvenance",
    "InstrumentSnapshot",
    "MarketDataProvider",
    "MarketDataProviderRegistry",
    "SampleDatasetProvider",
]
