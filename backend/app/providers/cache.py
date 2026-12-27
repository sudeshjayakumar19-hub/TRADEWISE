from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.providers.base import DataMode, QuoteSnapshot

QuoteCacheKey = tuple[str, uuid.UUID, str]


@dataclass(slots=True)
class CachedQuoteEntry:
    """Stored quote plus exact storage and expiration timestamps."""

    quote: QuoteSnapshot
    stored_at: datetime
    expires_at: datetime


class QuoteCache(Protocol):
    """Pluggable quote cache interface (InMemory default; Redis-ready for multi-worker prod)."""

    def get(
        self,
        *,
        market: str,
        instrument_id: uuid.UUID,
        provider_key: str,
        now: datetime | None = None,
    ) -> QuoteSnapshot | None: ...

    def set(
        self,
        *,
        market: str,
        instrument_id: uuid.UUID,
        provider_key: str,
        quote: QuoteSnapshot,
        ttl_seconds: int,
        now: datetime | None = None,
    ) -> None: ...

    def invalidate(
        self,
        *,
        market: str | None = None,
        instrument_id: uuid.UUID | None = None,
        provider_key: str | None = None,
    ) -> int: ...

    def clear(self) -> None: ...


def resolve_ttl_seconds(
    data_mode: DataMode,
    *,
    realtime_ttl: int,
    delayed_ttl: int,
    eod_ttl: int,
    sample_ttl: int,
) -> int:
    """Return configured cache TTL for the quote's timeliness mode."""
    if data_mode == "REALTIME":
        return max(1, realtime_ttl)
    if data_mode == "DELAYED":
        return max(1, delayed_ttl)
    if data_mode == "EOD":
        return max(1, eod_ttl)
    if data_mode == "SAMPLE":
        return max(1, sample_ttl)
    # Never cache UNAVAILABLE responses.
    return 0


class InMemoryTTLQuoteCache:
    """TTL-enforced quote cache with in-flight request coalescing (singleflight).

    Guarantees:
    - Keyed strictly by (market, instrument_id, provider_key).
    - Expired entries are NEVER served as live prices (evicted on read).
    - Returned cached quotes explicitly set provenance.is_cached=True,
      cache_age_seconds, and cache_expires_at.
    - Concurrent misses for the same key share one upstream fetch.
    """

    def __init__(self, *, max_entries: int = 5000) -> None:
        self._max_entries = max_entries
        self._entries: dict[QuoteCacheKey, CachedQuoteEntry] = {}
        self._inflight: dict[QuoteCacheKey, asyncio.Future[QuoteSnapshot | None]] = {}

    def _make_key(
        self,
        *,
        market: str,
        instrument_id: uuid.UUID,
        provider_key: str,
    ) -> QuoteCacheKey:
        return (market.upper(), instrument_id, provider_key)

    def get(
        self,
        *,
        market: str,
        instrument_id: uuid.UUID,
        provider_key: str,
        now: datetime | None = None,
    ) -> QuoteSnapshot | None:
        key = self._make_key(
            market=market,
            instrument_id=instrument_id,
            provider_key=provider_key,
        )
        entry = self._entries.get(key)
        if entry is None:
            return None

        current = (now or datetime.now(UTC)).astimezone(UTC)
        if current >= entry.expires_at:
            # Strict fail-closed eviction: never return an expired cached quote.
            self._entries.pop(key, None)
            return None

        age_seconds = max(0, int((current - entry.stored_at).total_seconds()))
        cached_prov = replace(
            entry.quote.provenance,
            is_cached=True,
            cache_age_seconds=age_seconds,
            cache_expires_at=entry.expires_at,
        )
        return replace(entry.quote, provenance=cached_prov)

    def set(
        self,
        *,
        market: str,
        instrument_id: uuid.UUID,
        provider_key: str,
        quote: QuoteSnapshot,
        ttl_seconds: int,
        now: datetime | None = None,
    ) -> None:
        if ttl_seconds <= 0 or quote.provenance.data_mode == "UNAVAILABLE":
            return

        current = (now or datetime.now(UTC)).astimezone(UTC)
        if len(self._entries) >= self._max_entries:
            self._evict_expired_or_oldest(current)

        key = self._make_key(
            market=market,
            instrument_id=instrument_id,
            provider_key=provider_key,
        )
        expires_at = current + timedelta(seconds=ttl_seconds)
        # Store canonical non-cached snapshot; .get() marks is_cached=True with live age.
        canonical_prov = replace(
            quote.provenance,
            is_cached=False,
            cache_age_seconds=0,
            cache_expires_at=expires_at,
        )
        self._entries[key] = CachedQuoteEntry(
            quote=replace(quote, provenance=canonical_prov),
            stored_at=current,
            expires_at=expires_at,
        )

    async def get_or_coalesce_fetch(
        self,
        *,
        market: str,
        instrument_id: uuid.UUID,
        provider_key: str,
        fetcher: Callable[[], Awaitable[QuoteSnapshot | None]],
        now: datetime | None = None,
    ) -> QuoteSnapshot | None:
        """Return cached quote or coalesce concurrent callers into one upstream fetch."""
        cached = self.get(
            market=market,
            instrument_id=instrument_id,
            provider_key=provider_key,
            now=now,
        )
        if cached is not None:
            return cached

        key = self._make_key(
            market=market,
            instrument_id=instrument_id,
            provider_key=provider_key,
        )
        existing_future = self._inflight.get(key)
        if existing_future is not None:
            result = await asyncio.shield(existing_future)
            if result is None:
                return None
            # Secondary waiters received a deduplicated quote fetched by the leader.
            return result

        loop = asyncio.get_running_loop()
        future: asyncio.Future[QuoteSnapshot | None] = loop.create_future()
        self._inflight[key] = future
        try:
            result = await fetcher()
            if not future.done():
                future.set_result(result)
            return result
        except BaseException as exc:
            if not future.done():
                future.set_exception(exc)
            raise
        finally:
            self._inflight.pop(key, None)

    def invalidate(
        self,
        *,
        market: str | None = None,
        instrument_id: uuid.UUID | None = None,
        provider_key: str | None = None,
    ) -> int:
        to_delete: list[QuoteCacheKey] = []
        norm_market = market.upper() if market else None
        for key in self._entries:
            k_market, k_inst, k_prov = key
            if norm_market is not None and k_market != norm_market:
                continue
            if instrument_id is not None and k_inst != instrument_id:
                continue
            if provider_key is not None and k_prov != provider_key:
                continue
            to_delete.append(key)
        for key in to_delete:
            self._entries.pop(key, None)
        return len(to_delete)

    def clear(self) -> None:
        self._entries.clear()
        self._inflight.clear()

    def _evict_expired_or_oldest(self, current: datetime) -> None:
        expired = [k for k, v in self._entries.items() if current >= v.expires_at]
        for k in expired:
            self._entries.pop(k, None)
        if len(self._entries) >= self._max_entries and self._entries:
            oldest_key = min(self._entries.items(), key=lambda kv: kv[1].stored_at)[0]
            self._entries.pop(oldest_key, None)
