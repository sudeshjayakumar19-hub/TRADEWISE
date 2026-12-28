from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.market import Instrument
from app.providers.base import (
    CandleInterval,
    CandleRange,
    DataProvenance,
    InstrumentSnapshot,
    ProviderUnavailableError,
    QuoteSnapshot,
)
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.registry import MarketDataProviderRegistry
from app.providers.sample_catalog import (
    SAMPLE_DATA_SOURCE,
    SAMPLE_DATASET_DISCLAIMER,
    SAMPLE_DATASET_VERSION,
)
from app.providers.sample_provider import slice_candle_range
from app.providers.validator import MarketDataValidationError
from app.repositories.market_repo import MarketRepository
from app.schemas.market import (
    BatchQuotesResponse,
    CandlePointResponse,
    CandleSeriesResponse,
    DataProvenanceResponse,
    ExchangeSectionResponse,
    IndicatorPointResponse,
    IndicatorSeriesResponse,
    IndicatorsResponse,
    InstrumentSnapshotResponse,
    MarketOverviewResponse,
    MarketProvidersStatusResponse,
    ProviderHealthResponse,
    QuoteSnapshotResponse,
)
from app.services.indicator_service import IndicatorKey, compute_indicators
from app.services.provider_health_service import ProviderHealthService
from app.services.quote_service import QuoteService


def _to_provenance_response(prov: DataProvenance) -> DataProvenanceResponse:
    return DataProvenanceResponse(
        provider=prov.provider,
        provider_key=prov.provider_key,
        data_mode=prov.data_mode,
        is_sample=prov.is_sample,
        as_of=prov.as_of,
        last_updated_at=prov.last_updated_at or prov.as_of,
        fetched_at=prov.fetched_at,
        exchange=prov.exchange,
        currency=prov.currency,  # type: ignore[arg-type]
        market_status=prov.market_status,
        delay_minutes=prov.delay_minutes,
        is_stale=prov.is_stale,
        stale_reason=prov.stale_reason,
        is_cached=prov.is_cached,
        cache_age_seconds=prov.cache_age_seconds,
        cache_expires_at=prov.cache_expires_at,
        redistribution_scope=prov.redistribution_scope,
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


def quote_to_response(quote: QuoteSnapshot) -> QuoteSnapshotResponse:
    return QuoteSnapshotResponse(
        instrument_id=quote.instrument_id,
        symbol=quote.symbol,
        exchange=quote.exchange,
        market=quote.market,  # type: ignore[arg-type]
        currency=quote.currency,  # type: ignore[arg-type]
        last_price=quote.last_price,
        previous_close=quote.previous_close,
        open_price=quote.open_price,
        high_price=quote.high_price,
        low_price=quote.low_price,
        bid_price=quote.bid_price,
        ask_price=quote.ask_price,
        change=quote.change,
        change_percent=quote.change_percent,
        volume=quote.volume,
        provenance=_to_provenance_response(quote.provenance),
    )


class MarketService:
    """Orchestrates market overview, instruments, quotes, OHLCV candles, and indicators."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        registry: MarketDataProviderRegistry | None = None,
        engine: MarketDataEngine | None = None,
    ) -> None:
        self._settings = app_settings
        self._market_repo = MarketRepository(db)
        self._engine = engine or get_market_data_engine(app_settings)
        self._registry = registry or MarketDataProviderRegistry(db, app_settings)
        self._quote_service = QuoteService(
            db,
            app_settings,
            registry=self._registry,
            engine=self._engine,
        )
        self._health_service = ProviderHealthService(db, self._engine)

    def _parse_market(self, raw_market: str) -> MarketCode:
        try:
            return MarketCode(raw_market.upper())
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Unsupported market code. Use 'IN' or 'US'.",
            ) from exc

    async def _require_active_instrument(self, instrument_id: uuid.UUID) -> Instrument:
        instrument = await self._market_repo.get_instrument_by_id(instrument_id)
        if instrument is None or not instrument.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )
        return instrument

    def _resolve_provider(
        self,
        market: MarketCode,
        *,
        acting_user_email: str | None = None,
    ):
        try:
            return self._registry.get_provider(market, acting_user_email=acting_user_email)
        except ProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

    async def get_market_overview(
        self,
        *,
        market_code: str,
        acting_user_email: str | None = None,
    ) -> MarketOverviewResponse:
        market = self._parse_market(market_code)
        market_def = MARKET_REGISTRY[market]
        session_info = get_market_session_info(market)
        provider = self._resolve_provider(market, acting_user_email=acting_user_email)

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
            now = datetime.now(UTC)
            provenance = DataProvenanceResponse(
                provider=SAMPLE_DATA_SOURCE,
                provider_key="sample",
                data_mode="SAMPLE",
                is_sample=True,
                as_of=now,
                last_updated_at=now,
                fetched_at=now,
                exchange=market_def.exchanges[0],
                currency=market_def.currency.value,  # type: ignore[arg-type]
                market_status=session_info.status,
                delay_minutes=None,
                is_stale=False,
                stale_reason=None,
                redistribution_scope="SAMPLE_ONLY",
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
            market_status=session_info.status,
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
        acting_user_email: str | None = None,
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
        provider = self._resolve_provider(market, acting_user_email=acting_user_email)
        snapshots = await provider.list_instrument_snapshots(
            market=market,
            exchange=exchange,
            asset_class=asset_class,
            query=query,
        )
        return [snapshot_to_response(s) for s in snapshots]

    async def get_instrument(
        self,
        *,
        instrument_id: uuid.UUID,
        acting_user_email: str | None = None,
    ) -> InstrumentSnapshotResponse:
        instrument = await self._require_active_instrument(instrument_id)
        provider = self._resolve_provider(
            MarketCode(instrument.market),
            acting_user_email=acting_user_email,
        )
        snapshot = await provider.get_instrument_snapshot(instrument_id=instrument.id)
        if snapshot is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )
        return snapshot_to_response(snapshot)

    async def get_quote(
        self,
        *,
        instrument_id: uuid.UUID,
        acting_user_email: str | None = None,
    ) -> QuoteSnapshotResponse:
        instrument = await self._require_active_instrument(instrument_id)
        try:
            quote = await self._quote_service.get_quote_for_instrument(
                instrument=instrument,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        except MarketDataValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Upstream quote rejected by validator: {exc.code}",
            ) from exc
        if quote is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument quote unavailable.",
            )
        return quote_to_response(quote)

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: list[uuid.UUID],
        acting_user_email: str | None = None,
    ) -> BatchQuotesResponse:
        if len(instrument_ids) > 50:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A maximum of 50 instrument IDs may be queried per batch request.",
            )
        try:
            quote_map = await self._quote_service.get_quotes_batch(
                instrument_ids=instrument_ids,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc
        ordered = [
            quote_to_response(quote_map[iid])
            for iid in dict.fromkeys(instrument_ids)
            if iid in quote_map
        ]
        return BatchQuotesResponse(quotes=ordered)

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
        acting_user_email: str | None = None,
    ) -> CandleSeriesResponse:
        instrument = await self._require_active_instrument(instrument_id)
        provider = self._resolve_provider(
            MarketCode(instrument.market),
            acting_user_email=acting_user_email,
        )
        if interval not in provider.supported_intervals:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Interval '{interval}' is not supported by '{provider.provider_name}'. "
                    f"Supported intervals: {', '.join(sorted(provider.supported_intervals))}."
                ),
            )
        try:
            series = await provider.get_candles(
                instrument_id=instrument.id,
                interval=interval,
                range_code=range_code,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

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
        acting_user_email: str | None = None,
    ) -> IndicatorsResponse:
        instrument = await self._require_active_instrument(instrument_id)
        provider = self._resolve_provider(
            MarketCode(instrument.market),
            acting_user_email=acting_user_email,
        )
        if interval not in provider.supported_intervals:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Interval '{interval}' is not supported by '{provider.provider_name}'. "
                    f"Supported intervals: {', '.join(sorted(provider.supported_intervals))}."
                ),
            )

        # Fetch full interval history once so rolling warm-up windows (e.g. EMA-26/MACD) are
        # mathematically accurate, then slice the display window in memory without double-fetching.
        try:
            full_series = await provider.get_candles(
                instrument_id=instrument.id,
                interval=interval,
                range_code="all",
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

        if full_series is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )

        display_candles = slice_candle_range(full_series.candles, range_code)
        visible_timestamps = {c.timestamp for c in display_candles}

        computed = compute_indicators(full_series.candles, requested)
        return IndicatorsResponse(
            instrument_id=full_series.instrument_id,
            symbol=full_series.symbol,
            exchange=full_series.exchange,
            market=full_series.market,  # type: ignore[arg-type]
            currency=full_series.currency,  # type: ignore[arg-type]
            interval=full_series.interval,
            range=range_code,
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
            provenance=_to_provenance_response(full_series.provenance),
        )

    async def get_providers_status(
        self,
        *,
        acting_user_email: str | None = None,
    ) -> MarketProvidersStatusResponse:
        """Return secret-free provider status, persisted health telemetry, and licensing mode."""
        raw_reports = await self._registry.get_health_reports(
            acting_user_email=acting_user_email
        )
        reports = await self._health_service.enrich_reports(raw_reports)
        return MarketProvidersStatusResponse(
            data_license_mode=self._settings.DATA_LICENSE_MODE,
            personal_owner_session_active=self._registry.is_personal_owner(acting_user_email),
            providers=[
                ProviderHealthResponse(
                    provider_key=r.provider_key,
                    provider_name=r.provider_name,
                    market=r.market.value,  # type: ignore[arg-type]
                    status=r.status,
                    data_mode=r.data_mode,
                    redistribution_scope=r.redistribution_scope,
                    supports_intraday=r.supports_intraday,
                    supports_streaming=r.supports_streaming,
                    ws_state=r.ws_state,
                    market_status=get_market_session_info(r.market).status,
                    last_success_at=r.last_success_at,
                    last_error_at=r.last_error_at,
                    last_error_message=r.last_error_message,
                    avg_latency_ms=r.avg_latency_ms,
                    error_count_1h=r.error_count_1h,
                    stale_data_detected=r.stale_data_detected,
                    token_expires_at=r.token_expires_at,
                    verified_live=r.verified_live,
                    freshness_age_seconds=r.freshness_age_seconds,
                )
                for r in reports
            ],
        )
