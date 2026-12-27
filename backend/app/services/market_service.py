from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.providers.base import (
    CandleInterval,
    CandleRange,
    DataProvenance,
    InstrumentSnapshot,
)
from app.providers.registry import MarketDataProviderRegistry
from app.providers.sample_catalog import (
    SAMPLE_DATA_SOURCE,
    SAMPLE_DATASET_DISCLAIMER,
    SAMPLE_DATASET_VERSION,
)
from app.schemas.market import (
    CandlePointResponse,
    CandleSeriesResponse,
    DataProvenanceResponse,
    ExchangeSectionResponse,
    IndicatorPointResponse,
    IndicatorSeriesResponse,
    IndicatorsResponse,
    InstrumentSnapshotResponse,
    MarketOverviewResponse,
)
from app.services.indicator_service import IndicatorKey, compute_indicators


def _to_provenance_response(prov: DataProvenance) -> DataProvenanceResponse:
    return DataProvenanceResponse(
        provider=prov.provider,
        data_mode=prov.data_mode,
        is_sample=prov.is_sample,
        as_of=prov.as_of,
        dataset_version=prov.dataset_version,
        disclaimer=prov.disclaimer,
    )


def snapshot_to_response(snap: InstrumentSnapshot) -> InstrumentSnapshotResponse:
    return InstrumentSnapshotResponse(
        id=snap.id,
        symbol=snap.symbol,
        exchange=snap.exchange,
        market=snap.market,  # type: ignore[arg-type]
        currency=snap.currency,  # type: ignore[arg-type]
        name=snap.name,
        asset_class=snap.asset_class,  # type: ignore[arg-type]
        sector=snap.sector,
        tick_size=snap.tick_size,
        lot_size=snap.lot_size,
        latest_close=snap.latest_close,
        previous_close=snap.previous_close,
        change=snap.change,
        change_percent=snap.change_percent,
        latest_volume=snap.latest_volume,
        period_high=snap.period_high,
        period_low=snap.period_low,
        provenance=_to_provenance_response(snap.provenance),
    )


class MarketService:
    """Orchestrates provider-independent market overview, instruments, OHLCV, and indicators."""

    def __init__(self, db: AsyncSession, app_settings: Settings) -> None:
        self._registry = MarketDataProviderRegistry(db, app_settings)

    def _parse_market(self, raw_market: str) -> MarketCode:
        try:
            return MarketCode(raw_market.upper())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Unsupported market code. Use 'IN' or 'US'.",
            ) from exc

    async def get_market_overview(self, *, market_code: str) -> MarketOverviewResponse:
        market = self._parse_market(market_code)
        market_def = MARKET_REGISTRY[market]
        provider = self._registry.get_provider(market)

        snapshots = await provider.list_instrument_snapshots(market=market)
        indices = [snapshot_to_response(s) for s in snapshots if s.asset_class == "INDEX"]
        equities = [snapshot_to_response(s) for s in snapshots if s.asset_class != "INDEX"]

        exchange_sections: list[ExchangeSectionResponse] = []
        for exchange_name in market_def.exchanges:
            ex_instruments = [item for item in equities if item.exchange == exchange_name]
            exchange_sections.append(
                ExchangeSectionResponse(
                    exchange=exchange_name,
                    instrument_count=len(ex_instruments),
                    instruments=ex_instruments,
                )
            )

        if snapshots:
            provenance = _to_provenance_response(snapshots[0].provenance)
        else:
            provenance = DataProvenanceResponse(
                provider=SAMPLE_DATA_SOURCE,
                data_mode="SAMPLE",
                is_sample=True,
                as_of=datetime.now(UTC),
                dataset_version=SAMPLE_DATASET_VERSION,
                disclaimer=SAMPLE_DATASET_DISCLAIMER,
            )

        return MarketOverviewResponse(
            market=market.value,  # type: ignore[arg-type]
            name=market_def.name,
            currency=market_def.currency.value,  # type: ignore[arg-type]
            currency_symbol=market_def.currency_symbol,
            timezone=market_def.timezone,
            regular_hours=market_def.regular_hours,
            exchanges=list(market_def.exchanges),
            indices=indices,
            exchange_sections=exchange_sections,
            provenance=provenance,
        )

    async def list_instruments(
        self,
        *,
        market_code: str,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[InstrumentSnapshotResponse]:
        market = self._parse_market(market_code)
        market_def = MARKET_REGISTRY[market]
        if exchange and exchange.upper() not in market_def.exchanges:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Exchange '{exchange.upper()}' does not belong to {market.value} market. "
                    f"Valid exchanges: {', '.join(market_def.exchanges)}."
                ),
            )
        provider = self._registry.get_provider(market)
        snapshots = await provider.list_instrument_snapshots(
            market=market,
            exchange=exchange,
            asset_class=asset_class,
            query=query,
        )
        return [snapshot_to_response(s) for s in snapshots]

    async def get_instrument(self, *, instrument_id: uuid.UUID) -> InstrumentSnapshotResponse:
        provider = self._registry.get_provider(MarketCode.IN)
        snapshot = await provider.get_instrument_snapshot(instrument_id=instrument_id)
        if snapshot is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )
        return snapshot_to_response(snapshot)

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> CandleSeriesResponse:
        provider = self._registry.get_provider(MarketCode.IN)
        series = await provider.get_candles(
            instrument_id=instrument_id,
            interval=interval,
            range_code=range_code,
        )
        if series is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )
        return CandleSeriesResponse(
            instrument_id=series.instrument_id,
            symbol=series.symbol,
            exchange=series.exchange,
            market=series.market,  # type: ignore[arg-type]
            currency=series.currency,  # type: ignore[arg-type]
            interval=series.interval,
            range=series.range_code,
            candles=[
                CandlePointResponse(
                    time=int(point.timestamp.timestamp()),
                    timestamp=point.timestamp,
                    open=point.open,
                    high=point.high,
                    low=point.low,
                    close=point.close,
                    volume=point.volume,
                )
                for point in series.candles
            ],
            provenance=_to_provenance_response(series.provenance),
        )

    async def get_indicators(
        self,
        *,
        instrument_id: uuid.UUID,
        requested: list[IndicatorKey],
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> IndicatorsResponse:
        provider = self._registry.get_provider(MarketCode.IN)
        # Fetch full interval history first so rolling warm-up windows (e.g. EMA-26/MACD) are
        # mathematically accurate, then align output points to the requested display range.
        full_series = await provider.get_candles(
            instrument_id=instrument_id,
            interval=interval,
            range_code="all",
        )
        if full_series is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )

        display_series = await provider.get_candles(
            instrument_id=instrument_id,
            interval=interval,
            range_code=range_code,
        )
        assert display_series is not None
        visible_timestamps = {c.timestamp for c in display_series.candles}

        computed = compute_indicators(full_series.candles, requested)
        return IndicatorsResponse(
            instrument_id=display_series.instrument_id,
            symbol=display_series.symbol,
            exchange=display_series.exchange,
            market=display_series.market,  # type: ignore[arg-type]
            currency=display_series.currency,  # type: ignore[arg-type]
            interval=display_series.interval,
            range=display_series.range_code,
            indicators=[
                IndicatorSeriesResponse(
                    key=ind.key,
                    name=ind.name,
                    category=ind.category,
                    parameters=ind.parameters,
                    description=ind.description,
                    series=[
                        IndicatorPointResponse(
                            time=int(pt.timestamp.timestamp()),
                            timestamp=pt.timestamp,
                            values=pt.values,
                        )
                        for pt in ind.series
                        if pt.timestamp in visible_timestamps
                    ],
                )
                for ind in computed
            ],
            provenance=_to_provenance_response(display_series.provenance),
        )
