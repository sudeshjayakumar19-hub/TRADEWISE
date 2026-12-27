from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.models.market import Instrument
from app.providers.base import ProviderUnavailableError, QuoteSnapshot
from app.providers.cache import resolve_ttl_seconds
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.rate_limiter import (
    ProviderAuthExpiredError,
    ProviderCircuitOpenError,
    execute_with_resilience,
)
from app.providers.registry import MarketDataProviderRegistry
from app.providers.validator import MarketDataValidationError, validate_quote
from app.repositories.market_data_ops_repo import MarketDataOpsRepository
from app.repositories.market_repo import MarketRepository
from app.services.provider_health_service import ProviderHealthService

logger = logging.getLogger(__name__)


class QuoteService:
    """Shared resilient quote service with TTL caching, singleflight, validation & health."""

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

    def _ttl_for_quote(self, quote: QuoteSnapshot) -> int:
        return resolve_ttl_seconds(
            quote.provenance.data_mode,
            realtime_ttl=self._settings.QUOTE_CACHE_TTL_REALTIME_SECONDS,
            delayed_ttl=self._settings.QUOTE_CACHE_TTL_DELAYED_SECONDS,
            eod_ttl=self._settings.QUOTE_CACHE_TTL_EOD_SECONDS,
            sample_ttl=self._settings.QUOTE_CACHE_TTL_SAMPLE_SECONDS,
        )

    async def get_quote(
        self,
        *,
        instrument_id: uuid.UUID,
        acting_user_email: str | None = None,
        now: datetime | None = None,
        bypass_cache: bool = False,
    ) -> QuoteSnapshot | None:
        """Fetch a validated quote using market+instrument+provider cache and singleflight."""
        instrument = await self._market_repo.get_instrument_by_id(instrument_id)
        if instrument is None or not instrument.is_active:
            return None
        return await self.get_quote_for_instrument(
            instrument=instrument,
            acting_user_email=acting_user_email,
            now=now,
            bypass_cache=bypass_cache,
        )

    async def get_quote_for_instrument(
        self,
        *,
        instrument: Instrument,
        acting_user_email: str | None = None,
        now: datetime | None = None,
        bypass_cache: bool = False,
    ) -> QuoteSnapshot | None:
        market_code = MarketCode(instrument.market)
        provider = self._registry.get_provider(market_code, acting_user_email=acting_user_email)
        provider_key = provider.provider_key

        async def _fetch_and_validate() -> QuoteSnapshot | None:
            started = time.perf_counter()
            try:
                if provider_key == "sample":
                    raw_quote = await provider.get_quote(instrument_id=instrument.id)
                else:
                    raw_quote = await execute_with_resilience(
                        provider_key=provider_key,
                        operation=lambda: provider.get_quote(instrument_id=instrument.id),
                        rate_limiter=self._engine.get_rate_limiter(provider_key),
                        circuit_breaker=self._engine.get_circuit_breaker(provider_key),
                        retry_policy=self._engine.retry_policy,
                    )
            except ProviderAuthExpiredError as exc:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=str(exc),
                    status="TOKEN_EXPIRED",
                )
                raise
            except ProviderCircuitOpenError as exc:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=str(exc),
                    status="CIRCUIT_OPEN",
                )
                raise
            except ProviderUnavailableError as exc:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=str(exc),
                    status="DEGRADED",
                )
                raise
            except Exception as exc:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=f"Unexpected quote fetch failure: {exc}",
                    status="DEGRADED",
                )
                raise ProviderUnavailableError(
                    provider_key,
                    f"Unexpected provider failure: {exc}",
                ) from exc

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            if raw_quote is None:
                return None

            try:
                validated = validate_quote(
                    raw_quote,
                    expected_instrument=instrument,
                    app_settings=self._settings,
                    now=now,
                )
            except MarketDataValidationError as exc:
                logger.warning(
                    "Rejected malformed quote for %s (%s) from %s: %s",
                    instrument.symbol,
                    instrument.market,
                    provider_key,
                    exc,
                )
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=f"Rejected invalid quote for {instrument.symbol}: {exc.code}",
                    status="DEGRADED",
                )
                raise

            # Persist quote cache snapshot & provider health telemetry
            try:
                await self._ops_repo.upsert_quote_cache(validated)
                await self._db.commit()
            except Exception:
                await self._db.rollback()
                logger.exception("Failed persisting quote cache snapshot for %s", instrument.symbol)

            await self._health_service.record_success(
                provider_key=provider_key,
                market=market_code,
                latency_ms=elapsed_ms,
                is_sample=validated.provenance.is_sample,
                stale_detected=validated.provenance.is_stale,
                stale_reason=validated.provenance.stale_reason,
            )

            # Only cache fresh non-stale quotes in hot TTL memory cache
            if not validated.provenance.is_stale:
                ttl = self._ttl_for_quote(validated)
                self._engine.quote_cache.set(
                    market=instrument.market,
                    instrument_id=instrument.id,
                    provider_key=provider_key,
                    quote=validated,
                    ttl_seconds=ttl,
                    now=now,
                )
            return validated

        if bypass_cache:
            return await _fetch_and_validate()

        return await self._engine.quote_cache.get_or_coalesce_fetch(
            market=instrument.market,
            instrument_id=instrument.id,
            provider_key=provider_key,
            fetcher=_fetch_and_validate,
            now=now,
        )

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
        acting_user_email: str | None = None,
        now: datetime | None = None,
        bypass_cache: bool = False,
    ) -> dict[uuid.UUID, QuoteSnapshot]:
        """Batch-fetch quotes grouped by market, reusing cache hits to avoid N+1 provider calls."""
        if not instrument_ids:
            return {}

        unique_ids = list(dict.fromkeys(instrument_ids))
        instruments_by_id = await self._market_repo.get_instruments_by_ids(unique_ids)
        if not instruments_by_id:
            return {}

        results: dict[uuid.UUID, QuoteSnapshot] = {}
        misses_by_market: dict[MarketCode, list[Instrument]] = defaultdict(list)

        for inst_id in unique_ids:
            inst = instruments_by_id.get(inst_id)
            if inst is None:
                continue
            market_code = MarketCode(inst.market)
            provider = self._registry.get_provider(
                market_code,
                acting_user_email=acting_user_email,
            )
            if not bypass_cache:
                cached = self._engine.quote_cache.get(
                    market=inst.market,
                    instrument_id=inst.id,
                    provider_key=provider.provider_key,
                    now=now,
                )
                if cached is not None:
                    results[inst.id] = cached
                    continue
            misses_by_market[market_code].append(inst)

        for market_code, missed_instruments in misses_by_market.items():
            provider = self._registry.get_provider(
                market_code,
                acting_user_email=acting_user_email,
            )
            provider_key = provider.provider_key
            miss_ids = [inst.id for inst in missed_instruments]

            started = time.perf_counter()
            try:
                if provider_key == "sample":
                    raw_map = await provider.get_quotes_batch(instrument_ids=miss_ids)
                else:
                    raw_map = await execute_with_resilience(
                        provider_key=provider_key,
                        operation=lambda p=provider, ids=miss_ids: p.get_quotes_batch(
                            instrument_ids=ids
                        ),
                        rate_limiter=self._engine.get_rate_limiter(provider_key),
                        circuit_breaker=self._engine.get_circuit_breaker(provider_key),
                        retry_policy=self._engine.retry_policy,
                    )
            except ProviderAuthExpiredError as exc:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=str(exc),
                    status="TOKEN_EXPIRED",
                )
                raise
            except ProviderUnavailableError as exc:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=str(exc),
                    status="DEGRADED",
                )
                raise
            except Exception as exc:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=f"Batch quote fetch failed: {exc}",
                    status="DEGRADED",
                )
                raise ProviderUnavailableError(
                    provider_key,
                    f"Batch quote fetch failed: {exc}",
                ) from exc

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            any_stale = False
            first_stale_reason: str | None = None
            invalid_count = 0

            for inst in missed_instruments:
                raw_quote = raw_map.get(inst.id)
                if raw_quote is None:
                    continue
                try:
                    validated = validate_quote(
                        raw_quote,
                        expected_instrument=inst,
                        app_settings=self._settings,
                        now=now,
                    )
                except MarketDataValidationError as exc:
                    invalid_count += 1
                    logger.warning(
                        "Dropped invalid quote in batch for %s (%s): %s",
                        inst.symbol,
                        provider_key,
                        exc,
                    )
                    continue

                if validated.provenance.is_stale:
                    any_stale = True
                    first_stale_reason = first_stale_reason or validated.provenance.stale_reason
                else:
                    ttl = self._ttl_for_quote(validated)
                    self._engine.quote_cache.set(
                        market=inst.market,
                        instrument_id=inst.id,
                        provider_key=provider_key,
                        quote=validated,
                        ttl_seconds=ttl,
                        now=now,
                    )

                try:
                    await self._ops_repo.upsert_quote_cache(validated)
                except Exception:
                    logger.exception("Failed persisting batch quote for %s", inst.symbol)

                results[inst.id] = validated

            try:
                await self._db.commit()
            except Exception:
                await self._db.rollback()

            if invalid_count > 0 and not results:
                await self._health_service.record_failure(
                    provider_key=provider_key,
                    market=market_code,
                    error_message=f"All {invalid_count} quotes in batch failed validation.",
                    status="DEGRADED",
                )
            else:
                await self._health_service.record_success(
                    provider_key=provider_key,
                    market=market_code,
                    latency_ms=elapsed_ms,
                    is_sample=provider_key == "sample",
                    stale_detected=any_stale,
                    stale_reason=first_stale_reason,
                )

        return results
