from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market import Instrument, MarketCandle
from app.models.market_data_ops import (
    HistoricalSyncJob,
    InstrumentProviderMapping,
    MarketQuoteCache,
    ProviderHealthSnapshot,
    ProviderOAuthState,
    ProviderOAuthToken,
)
from app.providers.base import (
    CandleInterval,
    CandlePoint,
    ProviderHealthStatus,
    QuoteSnapshot,
    StreamConnectionState,
)


class MarketDataOpsRepository:
    """SQLite & PostgreSQL portable persistence for quote cache, health telemetry & OHLCV sync."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def upsert_quote_cache(self, quote: QuoteSnapshot) -> MarketQuoteCache:
        prov = quote.provenance
        stmt = select(MarketQuoteCache).where(
            MarketQuoteCache.instrument_id == quote.instrument_id,
            MarketQuoteCache.provider_key == prov.provider_key,
        )
        existing = (await self._db.execute(stmt)).scalar_one_or_none()
        now = prov.fetched_at or datetime.now(UTC)
        quoted_at = prov.last_updated_at or prov.as_of

        if existing is None:
            record = MarketQuoteCache(
                instrument_id=quote.instrument_id,
                provider_key=prov.provider_key,
                exchange=quote.exchange,
                currency=quote.currency,
                data_mode=prov.data_mode,
                is_sample=prov.is_sample,
                last_price=quote.last_price,
                previous_close=quote.previous_close,
                open_price=quote.open_price,
                high_price=quote.high_price,
                low_price=quote.low_price,
                bid_price=quote.bid_price,
                ask_price=quote.ask_price,
                volume=quote.volume,
                delay_minutes=prov.delay_minutes,
                quoted_at=quoted_at,
                fetched_at=now,
                is_stale=prov.is_stale,
                stale_reason=prov.stale_reason[:255] if prov.stale_reason else None,
            )
            self._db.add(record)
            await self._db.flush()
            return record

        existing.exchange = quote.exchange
        existing.currency = quote.currency
        existing.data_mode = prov.data_mode
        existing.is_sample = prov.is_sample
        existing.last_price = quote.last_price
        existing.previous_close = quote.previous_close
        existing.open_price = quote.open_price
        existing.high_price = quote.high_price
        existing.low_price = quote.low_price
        existing.bid_price = quote.bid_price
        existing.ask_price = quote.ask_price
        existing.volume = quote.volume
        existing.delay_minutes = prov.delay_minutes
        existing.quoted_at = quoted_at
        existing.fetched_at = now
        existing.is_stale = prov.is_stale
        existing.stale_reason = prov.stale_reason[:255] if prov.stale_reason else None
        await self._db.flush()
        return existing

    async def get_quote_cache(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
    ) -> MarketQuoteCache | None:
        stmt = select(MarketQuoteCache).where(
            MarketQuoteCache.instrument_id == instrument_id,
            MarketQuoteCache.provider_key == provider_key,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_provider_health(self, provider_key: str) -> ProviderHealthSnapshot | None:
        stmt = select(ProviderHealthSnapshot).where(
            ProviderHealthSnapshot.provider_key == provider_key
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def list_provider_health(self) -> dict[str, ProviderHealthSnapshot]:
        stmt = select(ProviderHealthSnapshot)
        rows = (await self._db.execute(stmt)).scalars().all()
        return {row.provider_key: row for row in rows}

    async def upsert_provider_health(
        self,
        *,
        provider_key: str,
        market: str,
        status: ProviderHealthStatus,
        ws_state: StreamConnectionState = "UNSUPPORTED",
        latency_ms: int | None = None,
        success_at: datetime | None = None,
        error_at: datetime | None = None,
        error_message: str | None = None,
        increment_error: bool = False,
        reset_errors: bool = False,
        token_expires_at: datetime | None = None,
    ) -> ProviderHealthSnapshot:
        existing = await self.get_provider_health(provider_key)
        now = datetime.now(UTC)
        clean_err = error_message[:255] if error_message else None

        if existing is None:
            record = ProviderHealthSnapshot(
                provider_key=provider_key,
                market=market,
                status=status,
                ws_state=ws_state,
                last_success_at=success_at,
                last_error_at=error_at,
                last_error_message=clean_err,
                avg_latency_ms=latency_ms,
                error_count_1h=1 if increment_error else 0,
                token_expires_at=token_expires_at,
                updated_at=now,
            )
            self._db.add(record)
            await self._db.flush()
            return record

        existing.market = market
        existing.status = status
        existing.ws_state = ws_state
        if success_at is not None:
            existing.last_success_at = success_at
        if error_at is not None:
            existing.last_error_at = error_at
        if clean_err is not None or reset_errors:
            existing.last_error_message = None if reset_errors else clean_err
        if latency_ms is not None:
            if existing.avg_latency_ms is None:
                existing.avg_latency_ms = latency_ms
            else:
                # Smooth exponential moving average (30% weight to latest observation)
                existing.avg_latency_ms = int(
                    round(existing.avg_latency_ms * 0.7 + latency_ms * 0.3)
                )
        if reset_errors:
            existing.error_count_1h = 0
        elif increment_error:
            existing.error_count_1h = existing.error_count_1h + 1
        if token_expires_at is not None:
            existing.token_expires_at = token_expires_at
        existing.updated_at = now
        await self._db.flush()
        return existing

    async def upsert_candles_idempotent(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval,
        data_source: str,
        is_sample: bool,
        candles: Sequence[CandlePoint],
    ) -> tuple[int, int, int]:
        """Idempotently upsert OHLCV candles keyed by (instrument, interval, ts, is_sample, source).

        Returns (inserted_count, updated_count, skipped_duplicate_count).
        """
        if not candles:
            return (0, 0, 0)

        timestamps = [c.timestamp for c in candles]
        min_ts = min(timestamps)
        max_ts = max(timestamps)

        stmt = select(MarketCandle).where(
            MarketCandle.instrument_id == instrument_id,
            MarketCandle.interval == interval,
            MarketCandle.is_sample.is_(is_sample),
            MarketCandle.data_source == data_source,
            MarketCandle.timestamp >= min_ts,
            MarketCandle.timestamp <= max_ts,
        )
        existing_rows = (await self._db.execute(stmt)).scalars().all()
        existing_by_ts = {row.timestamp.astimezone(UTC): row for row in existing_rows}

        inserted = 0
        updated = 0
        skipped = 0
        now = datetime.now(UTC)

        for bar in candles:
            ts_utc = bar.timestamp.astimezone(UTC)
            current = existing_by_ts.get(ts_utc)
            if current is None:
                row = MarketCandle(
                    instrument_id=instrument_id,
                    interval=interval,
                    timestamp=ts_utc,
                    open=bar.open,
                    high=bar.high,
                    low=bar.low,
                    close=bar.close,
                    volume=bar.volume,
                    data_source=data_source,
                    is_sample=is_sample,
                    fetched_at=now,
                )
                self._db.add(row)
                existing_by_ts[ts_utc] = row
                inserted += 1
            elif (
                current.open == bar.open
                and current.high == bar.high
                and current.low == bar.low
                and current.close == bar.close
                and current.volume == bar.volume
            ):
                skipped += 1
            else:
                current.open = bar.open
                current.high = bar.high
                current.low = bar.low
                current.close = bar.close
                current.volume = bar.volume
                current.fetched_at = now
                updated += 1

        await self._db.flush()
        return (inserted, updated, skipped)

    async def get_provider_mapping(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
    ) -> InstrumentProviderMapping | None:
        stmt = select(InstrumentProviderMapping).where(
            InstrumentProviderMapping.instrument_id == instrument_id,
            InstrumentProviderMapping.provider_key == provider_key,
            InstrumentProviderMapping.is_active.is_(True),
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_provider_mappings_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
        provider_key: str,
    ) -> dict[uuid.UUID, InstrumentProviderMapping]:
        if not instrument_ids:
            return {}
        stmt = select(InstrumentProviderMapping).where(
            InstrumentProviderMapping.instrument_id.in_(list(instrument_ids)),
            InstrumentProviderMapping.provider_key == provider_key,
            InstrumentProviderMapping.is_active.is_(True),
        )
        rows = (await self._db.execute(stmt)).scalars().all()
        return {row.instrument_id: row for row in rows}

    async def get_oauth_token(self, provider_key: str) -> ProviderOAuthToken | None:
        stmt = select(ProviderOAuthToken).where(ProviderOAuthToken.provider_key == provider_key)
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def upsert_oauth_token(
        self,
        *,
        provider_key: str,
        encrypted_access_token: str,
        encrypted_refresh_token: str | None = None,
        token_type: str = "Bearer",
        expires_at: datetime | None = None,
        updated_by_user_id: uuid.UUID | None = None,
    ) -> ProviderOAuthToken:
        existing = await self.get_oauth_token(provider_key)
        now = datetime.now(UTC)
        if existing is None:
            record = ProviderOAuthToken(
                provider_key=provider_key,
                encrypted_access_token=encrypted_access_token,
                encrypted_refresh_token=encrypted_refresh_token,
                token_type=token_type,
                expires_at=expires_at,
                updated_by_user_id=updated_by_user_id,
            )
            self._db.add(record)
            await self._db.flush()
            return record

        existing.encrypted_access_token = encrypted_access_token
        existing.encrypted_refresh_token = encrypted_refresh_token
        existing.token_type = token_type
        existing.expires_at = expires_at
        existing.updated_by_user_id = updated_by_user_id
        existing.updated_at = now
        await self._db.flush()
        return existing

    async def delete_oauth_token(self, provider_key: str) -> bool:
        existing = await self.get_oauth_token(provider_key)
        if existing is None:
            return False
        await self._db.delete(existing)
        await self._db.flush()
        return True

    # --- OAuth CSRF State Storage (SHA-256 hash only) ---

    async def create_oauth_state(
        self,
        *,
        provider_key: str,
        state_hash: str,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        expires_at: datetime,
    ) -> ProviderOAuthState:
        record = ProviderOAuthState(
            provider_key=provider_key,
            state_hash=state_hash,
            user_id=user_id,
            session_id=session_id,
            expires_at=expires_at,
        )
        self._db.add(record)
        await self._db.flush()
        return record

    async def get_oauth_state_by_hash(self, state_hash: str) -> ProviderOAuthState | None:
        stmt = select(ProviderOAuthState).where(ProviderOAuthState.state_hash == state_hash)
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def consume_oauth_state(
        self,
        record: ProviderOAuthState,
        *,
        consumed_at: datetime,
    ) -> ProviderOAuthState:
        record.consumed_at = consumed_at
        await self._db.flush()
        return record

    # --- Historical Sync Job Audit Storage ---

    async def create_sync_job(
        self,
        *,
        instrument_id: uuid.UUID,
        provider_key: str,
        interval: str,
        range_code: str,
        triggered_by_user_id: uuid.UUID | None = None,
        started_at: datetime | None = None,
    ) -> HistoricalSyncJob:
        job = HistoricalSyncJob(
            instrument_id=instrument_id,
            provider_key=provider_key,
            interval=interval,
            range_code=range_code,
            status="RUNNING",
            triggered_by_user_id=triggered_by_user_id,
            started_at=started_at or datetime.now(UTC),
        )
        self._db.add(job)
        await self._db.flush()
        return job

    async def finish_sync_job(
        self,
        job: HistoricalSyncJob,
        *,
        status: str,
        inserted_count: int = 0,
        updated_count: int = 0,
        skipped_duplicate_count: int = 0,
        rejected_invalid_count: int = 0,
        missing_trading_days_count: int = 0,
        is_partial: bool = False,
        error_message: str | None = None,
        completed_at: datetime | None = None,
    ) -> HistoricalSyncJob:
        job.status = status
        job.inserted_count = inserted_count
        job.updated_count = updated_count
        job.skipped_duplicate_count = skipped_duplicate_count
        job.rejected_invalid_count = rejected_invalid_count
        job.missing_trading_days_count = missing_trading_days_count
        job.is_partial = is_partial
        job.error_message = error_message[:255] if error_message else None
        job.completed_at = completed_at or datetime.now(UTC)
        await self._db.flush()
        return job

    async def list_sync_jobs(
        self,
        *,
        limit: int = 25,
        provider_key: str | None = None,
    ) -> list[tuple[HistoricalSyncJob, Instrument]]:
        stmt = (
            select(HistoricalSyncJob, Instrument)
            .join(Instrument, Instrument.id == HistoricalSyncJob.instrument_id)
            .order_by(HistoricalSyncJob.started_at.desc())
            .limit(max(1, min(limit, 100)))
        )
        if provider_key:
            stmt = stmt.where(HistoricalSyncJob.provider_key == provider_key)
        rows = (await self._db.execute(stmt)).all()
        return [(job, inst) for job, inst in rows]
