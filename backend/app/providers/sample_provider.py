from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.market_hours import get_market_session_info
from app.core.markets import MarketCode
from app.models.market import Instrument, MarketCandle
from app.providers.base import (
    CandleInterval,
    CandlePoint,
    CandleRange,
    CandleSeriesResult,
    DataProvenance,
    InstrumentSnapshot,
    ProviderHealthReport,
    QuoteSnapshot,
    RedistributionScope,
)
from app.providers.sample_catalog import (
    SAMPLE_DATA_SOURCE,
    SAMPLE_DATASET_DISCLAIMER,
    SAMPLE_DATASET_VERSION,
)
from app.repositories.market_repo import MarketRepository

SAMPLE_SUPPORTED_INTERVALS: frozenset[CandleInterval] = frozenset({"1d", "1w", "1mo"})

_RANGE_DAYS: dict[CandleRange, int | None] = {
    "1d": 2,
    "5d": 7,
    "1m": 31,
    "3m": 92,
    "6m": 185,
    "1y": 366,
    "all": None,
}


def _aggregate_candles(
    daily_bars: list[MarketCandle],
    interval: CandleInterval,
) -> list[CandlePoint]:
    """Deterministically resample daily OHLCV bars into 1d, 1w, or 1mo candles."""
    if interval not in SAMPLE_SUPPORTED_INTERVALS:
        raise ValueError(
            f"Interval '{interval}' is not supported by the historical daily sample dataset. "
            "Supported sample intervals: 1d, 1w, 1mo."
        )

    if interval == "1d":
        return [
            CandlePoint(
                timestamp=bar.timestamp,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
            )
            for bar in daily_bars
        ]

    buckets: dict[tuple[int, int], list[MarketCandle]] = defaultdict(list)
    for bar in daily_bars:
        dt = bar.timestamp.astimezone(UTC)
        if interval == "1w":
            iso = dt.isocalendar()
            key = (iso.year, iso.week)
        else:
            key = (dt.year, dt.month)
        buckets[key].append(bar)

    aggregated: list[CandlePoint] = []
    for key in sorted(buckets.keys()):
        group = buckets[key]
        aggregated.append(
            CandlePoint(
                timestamp=group[-1].timestamp,
                open=group[0].open,
                high=max(item.high for item in group),
                low=min(item.low for item in group),
                close=group[-1].close,
                volume=sum(item.volume for item in group),
            )
        )
    return aggregated


def slice_candle_range(candles: list[CandlePoint], range_code: CandleRange) -> list[CandlePoint]:
    """Slice an already-ordered candle list to the requested display window in memory."""
    if not candles:
        return []
    days = _RANGE_DAYS[range_code]
    if days is None:
        return list(candles)
    cutoff = candles[-1].timestamp - timedelta(days=days)
    filtered = [c for c in candles if c.timestamp >= cutoff]
    return filtered if filtered else candles[-1:]


# Backward-compatible alias for any internal references.
_slice_range = slice_candle_range


def _build_provenance(
    as_of: datetime,
    *,
    market: MarketCode,
    exchange: str | None = None,
    currency: str | None = None,
) -> DataProvenance:
    now = datetime.now(UTC)
    session_info = get_market_session_info(market, now=now)
    return DataProvenance(
        provider=SAMPLE_DATA_SOURCE,
        provider_key="sample",
        data_mode="SAMPLE",
        is_sample=True,
        as_of=as_of,
        last_updated_at=as_of,
        fetched_at=now,
        dataset_version=SAMPLE_DATASET_VERSION,
        disclaimer=SAMPLE_DATASET_DISCLAIMER,
        exchange=exchange,
        currency=currency,
        market_status=session_info.status,
        delay_minutes=None,
        is_stale=False,
        stale_reason=None,
        redistribution_scope="SAMPLE_ONLY",
    )


class SampleDatasetProvider:
    """Default MarketDataProvider serving explicitly labelled historical sample OHLCV data."""

    provider_key: str = "sample"
    provider_name: str = SAMPLE_DATA_SOURCE
    supported_markets: frozenset[MarketCode] = frozenset({MarketCode.IN, MarketCode.US})
    redistribution_scope: RedistributionScope = "SAMPLE_ONLY"
    supported_intervals: frozenset[CandleInterval] = SAMPLE_SUPPORTED_INTERVALS
    supports_streaming: bool = False

    def __init__(self, db: AsyncSession) -> None:
        self._repo = MarketRepository(db)

    def _to_snapshot(
        self,
        instrument: Instrument,
        bars: list[MarketCandle],
    ) -> InstrumentSnapshot:
        market_code = MarketCode(instrument.market)
        if not bars:
            fallback_ts = instrument.updated_at or datetime.now(UTC)
            return InstrumentSnapshot(
                id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,
                currency=instrument.currency,
                name=instrument.name,
                asset_class=instrument.asset_class,
                sector=instrument.sector,
                tick_size=instrument.tick_size,
                lot_size=instrument.lot_size,
                latest_close=None,
                previous_close=None,
                change=None,
                change_percent=None,
                latest_volume=None,
                period_high=None,
                period_low=None,
                provenance=_build_provenance(
                    fallback_ts,
                    market=market_code,
                    exchange=instrument.exchange,
                    currency=instrument.currency,
                ),
            )

        latest = bars[-1]
        previous = bars[-2] if len(bars) >= 2 else None
        change: Decimal | None = None
        change_pct: Decimal | None = None
        if previous is not None and previous.close > 0:
            change = (latest.close - previous.close).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
            change_pct = ((change / previous.close) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

        return InstrumentSnapshot(
            id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,
            currency=instrument.currency,
            name=instrument.name,
            asset_class=instrument.asset_class,
            sector=instrument.sector,
            tick_size=instrument.tick_size,
            lot_size=instrument.lot_size,
            latest_close=latest.close,
            previous_close=previous.close if previous else None,
            change=change,
            change_percent=change_pct,
            latest_volume=latest.volume,
            period_high=max(b.high for b in bars),
            period_low=min(b.low for b in bars),
            provenance=_build_provenance(
                latest.timestamp,
                market=market_code,
                exchange=instrument.exchange,
                currency=instrument.currency,
            ),
        )

    def _to_quote(self, instrument: Instrument, bars: list[MarketCandle]) -> QuoteSnapshot:
        market_code = MarketCode(instrument.market)
        if not bars:
            fallback_ts = instrument.updated_at or datetime.now(UTC)
            return QuoteSnapshot(
                instrument_id=instrument.id,
                symbol=instrument.symbol,
                exchange=instrument.exchange,
                market=instrument.market,
                currency=instrument.currency,
                last_price=None,
                previous_close=None,
                open_price=None,
                high_price=None,
                low_price=None,
                bid_price=None,
                ask_price=None,
                change=None,
                change_percent=None,
                volume=None,
                provenance=_build_provenance(
                    fallback_ts,
                    market=market_code,
                    exchange=instrument.exchange,
                    currency=instrument.currency,
                ),
            )

        latest = bars[-1]
        previous = bars[-2] if len(bars) >= 2 else None
        change: Decimal | None = None
        change_pct: Decimal | None = None
        if previous is not None and previous.close > 0:
            change = (latest.close - previous.close).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
            change_pct = ((change / previous.close) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

        return QuoteSnapshot(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,
            currency=instrument.currency,
            last_price=latest.close,
            previous_close=previous.close if previous else None,
            open_price=latest.open,
            high_price=latest.high,
            low_price=latest.low,
            bid_price=None,
            ask_price=None,
            change=change,
            change_percent=change_pct,
            volume=latest.volume,
            provenance=_build_provenance(
                latest.timestamp,
                market=market_code,
                exchange=instrument.exchange,
                currency=instrument.currency,
            ),
        )

    async def list_instrument_snapshots(
        self,
        *,
        market: MarketCode,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[InstrumentSnapshot]:
        instruments = await self._repo.list_instruments(
            market=market.value,
            exchange=exchange,
            asset_class=asset_class,
            query=query,
        )
        if not instruments:
            return []

        candles_map = await self._repo.get_daily_candles_for_instruments(
            [inst.id for inst in instruments],
            is_sample=True,
        )
        return [
            self._to_snapshot(inst, candles_map.get(inst.id, []))
            for inst in instruments
        ]

    async def get_instrument_snapshot(
        self,
        *,
        instrument_id: uuid.UUID,
    ) -> InstrumentSnapshot | None:
        instrument = await self._repo.get_instrument_by_id(instrument_id)
        if instrument is None or not instrument.is_active:
            return None
        bars = await self._repo.get_daily_candles(instrument.id, is_sample=True)
        return self._to_snapshot(instrument, bars)

    async def get_quote(
        self,
        *,
        instrument_id: uuid.UUID,
    ) -> QuoteSnapshot | None:
        instrument = await self._repo.get_instrument_by_id(instrument_id)
        if instrument is None or not instrument.is_active:
            return None
        bars = await self._repo.get_daily_candles(instrument.id, is_sample=True)
        return self._to_quote(instrument, bars)

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, QuoteSnapshot]:
        if not instrument_ids:
            return {}
        unique_ids = list(dict.fromkeys(instrument_ids))
        candles_map = await self._repo.get_daily_candles_for_instruments(
            unique_ids,
            is_sample=True,
        )
        results: dict[uuid.UUID, QuoteSnapshot] = {}
        for inst_id in unique_ids:
            instrument = await self._repo.get_instrument_by_id(inst_id)
            if instrument is None or not instrument.is_active:
                continue
            results[inst_id] = self._to_quote(instrument, candles_map.get(inst_id, []))
        return results

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> CandleSeriesResult | None:
        instrument = await self._repo.get_instrument_by_id(instrument_id)
        if instrument is None or not instrument.is_active:
            return None

        daily_bars = await self._repo.get_daily_candles(instrument.id, is_sample=True)
        aggregated = _aggregate_candles(daily_bars, interval)
        sliced = slice_candle_range(aggregated, range_code)
        as_of = sliced[-1].timestamp if sliced else (instrument.updated_at or datetime.now(UTC))

        return CandleSeriesResult(
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,
            currency=instrument.currency,
            interval=interval,
            range_code=range_code,
            candles=sliced,
            provenance=_build_provenance(
                as_of,
                market=MarketCode(instrument.market),
                exchange=instrument.exchange,
                currency=instrument.currency,
            ),
        )

    async def health_check(self, *, market: MarketCode) -> ProviderHealthReport:
        now = datetime.now(UTC)
        return ProviderHealthReport(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="SAMPLE_ONLY",
            data_mode="SAMPLE",
            redistribution_scope=self.redistribution_scope,
            supports_intraday=False,
            supports_streaming=False,
            ws_state="UNSUPPORTED",
            last_success_at=now,
            last_error_at=None,
            last_error_message=None,
            token_expires_at=None,
        )
