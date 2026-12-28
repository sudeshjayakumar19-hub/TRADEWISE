from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MarketCode
from app.providers.base import (
    CandleInterval,
    CandlePoint,
    CandleRange,
    DataProvenance,
    ProviderUnavailableError,
)
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.rate_limiter import execute_with_resilience
from app.providers.registry import MarketDataProviderRegistry
from app.providers.validator import MarketDataValidationError, validate_candle
from app.repositories.market_data_ops_repo import MarketDataOpsRepository
from app.repositories.market_repo import MarketRepository
from app.services.provider_health_service import ProviderHealthService

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class HistoricalSyncReport:
    """Transparent summary of an idempotent historical OHLCV sync run."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    currency: str
    interval: CandleInterval
    provider_key: str
    data_source: str
    is_sample: bool
    inserted_count: int
    updated_count: int
    skipped_duplicate_count: int
    rejected_invalid_count: int
    missing_trading_days: tuple[date, ...]
    is_partial: bool
    provenance: DataProvenance
    job_id: uuid.UUID | None = None
    range_code: CandleRange = "1y"
    status: str = "COMPLETED"


@dataclass(frozen=True, slots=True)
class HistoricalSyncJobSummary:
    """Persisted status entry for recent historical OHLCV sync jobs."""

    id: uuid.UUID
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: str
    provider_key: str
    interval: str
    range_code: str
    status: str
    inserted_count: int
    updated_count: int
    skipped_duplicate_count: int
    rejected_invalid_count: int
    missing_trading_days_count: int
    is_partial: bool
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None


def detect_missing_trading_days(
    *,
    market: MarketCode,
    candles: list[CandlePoint],
) -> tuple[date, ...]:
    """Identify expected exchange trading days missing between first and last daily bar.

    Honesty guarantee: NEVER invents or interpolates missing bars — only reports gaps.
    """
    if len(candles) < 2:
        return ()

    present_dates = {bar.timestamp.astimezone(UTC).date() for bar in candles}
    start_date = min(present_dates)
    end_date = max(present_dates)

    missing: list[date] = []
    cursor = start_date
    while cursor <= end_date:
        # Check midday in UTC/local trading session for trading-day calendar membership
        probe_dt = datetime(cursor.year, cursor.month, cursor.day, 12, 0, tzinfo=UTC)
        session = get_market_session_info(market, now=probe_dt)
        if session.is_trading_day and cursor not in present_dates:
            missing.append(cursor)
        cursor += timedelta(days=1)

    return tuple(missing)


class HistoricalSyncService:
    """Idempotent historical OHLCV synchronization service with strict validation & provenance."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        registry: MarketDataProviderRegistry | None = None,
        engine: MarketDataEngine | None = None,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._market_repo = MarketRepository(db)
        self._ops_repo = MarketDataOpsRepository(db)
        self._registry = registry or MarketDataProviderRegistry(db, app_settings)
        self._engine = engine or get_market_data_engine(app_settings)
        self._health_service = ProviderHealthService(db, self._engine)

    async def sync_instrument_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "1y",
        acting_user_email: str | None = None,
        triggered_by_user_id: uuid.UUID | None = None,
        now: datetime | None = None,
    ) -> HistoricalSyncReport:
        """Fetch, validate, and idempotently persist candles without inventing missing bars."""
        instrument = await self._market_repo.get_instrument_by_id(instrument_id)
        if instrument is None or not instrument.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )

        market_code = MarketCode(instrument.market)
        try:
            provider = self._registry.get_provider(
                market_code,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        if interval not in provider.supported_intervals:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Interval '{interval}' is not supported by '{provider.provider_name}'. "
                    f"Supported intervals: {', '.join(sorted(provider.supported_intervals))}."
                ),
            )

        job = await self._ops_repo.create_sync_job(
            instrument_id=instrument.id,
            provider_key=provider.provider_key,
            interval=interval,
            range_code=range_code,
            triggered_by_user_id=triggered_by_user_id,
            started_at=now,
        )
        await self._db.commit()

        started = time.perf_counter()
        try:
            if provider.provider_key == "sample":
                series = await provider.get_candles(
                    instrument_id=instrument.id,
                    interval=interval,
                    range_code=range_code,
                )
            else:
                series = await execute_with_resilience(
                    provider_key=provider.provider_key,
                    operation=lambda: provider.get_candles(
                        instrument_id=instrument.id,
                        interval=interval,
                        range_code=range_code,
                    ),
                    rate_limiter=self._engine.get_rate_limiter(provider.provider_key),
                    circuit_breaker=self._engine.get_circuit_breaker(provider.provider_key),
                    retry_policy=self._engine.retry_policy,
                )
        except ProviderUnavailableError as exc:
            await self._ops_repo.finish_sync_job(
                job,
                status="FAILED",
                error_message=str(exc),
                completed_at=now,
            )
            await self._db.commit()
            await self._health_service.record_failure(
                provider_key=provider.provider_key,
                market=market_code,
                error_message=str(exc),
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if series is None:
            await self._ops_repo.finish_sync_job(
                job,
                status="FAILED",
                error_message="Instrument candle series not found.",
                completed_at=now,
            )
            await self._db.commit()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument candle series not found.",
            )

        # Strictly validate every bar and deduplicate by UTC timestamp
        deduped_valid: dict[datetime, CandlePoint] = {}
        rejected_invalid = 0
        for raw_bar in series.candles:
            try:
                valid_bar = validate_candle(raw_bar, interval=interval, now=now)
            except MarketDataValidationError as exc:
                rejected_invalid += 1
                logger.warning(
                    "Skipped invalid %s candle for %s (%s): %s",
                    interval,
                    instrument.symbol,
                    provider.provider_key,
                    exc,
                )
                continue
            deduped_valid[valid_bar.timestamp] = valid_bar

        ordered_valid = [deduped_valid[ts] for ts in sorted(deduped_valid.keys())]
        data_source = series.provenance.provider
        is_sample = series.provenance.is_sample

        inserted, updated, skipped = await self._ops_repo.upsert_candles_idempotent(
            instrument_id=instrument.id,
            interval=interval,
            data_source=data_source,
            is_sample=is_sample,
            candles=ordered_valid,
        )

        missing_days = (
            detect_missing_trading_days(market=market_code, candles=ordered_valid)
            if interval == "1d"
            else ()
        )
        is_partial = bool(missing_days) or rejected_invalid > 0 or len(ordered_valid) == 0
        final_status = "PARTIAL" if is_partial else "COMPLETED"

        await self._ops_repo.finish_sync_job(
            job,
            status=final_status,
            inserted_count=inserted,
            updated_count=updated,
            skipped_duplicate_count=skipped,
            rejected_invalid_count=rejected_invalid,
            missing_trading_days_count=len(missing_days),
            is_partial=is_partial,
            completed_at=now,
        )
        await self._db.commit()

        await self._health_service.record_success(
            provider_key=provider.provider_key,
            market=market_code,
            latency_ms=elapsed_ms,
            is_sample=is_sample,
            stale_detected=series.provenance.is_stale,
            stale_reason=series.provenance.stale_reason,
        )

        return HistoricalSyncReport(
            job_id=job.id,
            instrument_id=instrument.id,
            symbol=instrument.symbol,
            exchange=instrument.exchange,
            market=instrument.market,
            currency=instrument.currency,
            interval=interval,
            range_code=range_code,
            provider_key=provider.provider_key,
            data_source=data_source,
            is_sample=is_sample,
            inserted_count=inserted,
            updated_count=updated,
            skipped_duplicate_count=skipped,
            rejected_invalid_count=rejected_invalid,
            missing_trading_days=missing_days,
            is_partial=is_partial,
            status=final_status,
            provenance=series.provenance,
        )

    async def list_recent_sync_jobs(
        self,
        *,
        limit: int = 25,
        provider_key: str | None = None,
    ) -> list[HistoricalSyncJobSummary]:
        rows = await self._ops_repo.list_sync_jobs(limit=limit, provider_key=provider_key)
        return [
            HistoricalSyncJobSummary(
                id=job.id,
                instrument_id=job.instrument_id,
                symbol=inst.symbol,
                exchange=inst.exchange,
                market=inst.market,
                provider_key=job.provider_key,
                interval=job.interval,
                range_code=job.range_code,
                status=job.status,
                inserted_count=job.inserted_count,
                updated_count=job.updated_count,
                skipped_duplicate_count=job.skipped_duplicate_count,
                rejected_invalid_count=job.rejected_invalid_count,
                missing_trading_days_count=job.missing_trading_days_count,
                is_partial=job.is_partial,
                error_message=job.error_message,
                started_at=job.started_at,
                completed_at=job.completed_at,
            )
            for job, inst in rows
        ]
