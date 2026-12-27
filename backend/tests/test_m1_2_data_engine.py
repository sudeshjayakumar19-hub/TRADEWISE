from __future__ import annotations

import asyncio
import uuid
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MarketCode
from app.models.market import Instrument, MarketCandle
from app.models.user import User
from app.providers.base import (
    CandleInterval,
    CandlePoint,
    CandleRange,
    CandleSeriesResult,
    DataMode,
    DataProvenance,
    InstrumentSnapshot,
    ProviderHealthReport,
    ProviderUnavailableError,
    QuoteSnapshot,
    RedistributionScope,
)
from app.providers.cache import InMemoryTTLQuoteCache
from app.providers.engine import MarketDataEngine
from app.providers.rate_limiter import (
    ProviderAuthExpiredError,
    ProviderCircuitBreaker,
    ProviderCircuitOpenError,
    ProviderRateLimitError,
    ProviderRetryPolicy,
    ProviderTokenBucket,
    ProviderTransientError,
    execute_with_resilience,
)
from app.providers.registry import MarketDataProviderRegistry
from app.providers.validator import MarketDataValidationError, validate_candle, validate_quote
from app.repositories.market_data_ops_repo import MarketDataOpsRepository
from app.repositories.market_repo import MarketRepository
from app.schemas.trading import CreatePaperAccountRequest, PlacePaperOrderRequest
from app.schemas.watchlist import AddWatchlistItemRequest, CreateWatchlistRequest
from app.services.historical_sync_service import HistoricalSyncService
from app.services.market_service import MarketService
from app.services.paper_trading_service import PaperTradingService
from app.services.quote_service import QuoteService
from app.services.watchlist_service import WatchlistService
from scripts.seed_sample_data import seed_sample_market_data

# Wednesday 2026-04-15 10:30 IST == 05:00 UTC (NSE/BSE OPEN)
IN_OPEN_UTC = datetime(2026, 4, 15, 5, 0, tzinfo=UTC)
# Wednesday 2026-04-15 11:00 EDT == 15:00 UTC (NYSE/NASDAQ OPEN)
US_OPEN_UTC = datetime(2026, 4, 15, 15, 0, tzinfo=UTC)


def _make_quote(
    inst: Instrument,
    *,
    provider_key: str,
    provider_name: str,
    price: Decimal = Decimal("250.0000"),
    data_mode: DataMode = "REALTIME",
    is_sample: bool = False,
    as_of: datetime = US_OPEN_UTC,
    volume: int = 100000,
    delay_minutes: int | None = 0,
    redistribution_scope: RedistributionScope = "PERSONAL_ONLY",
) -> QuoteSnapshot:
    return QuoteSnapshot(
        instrument_id=inst.id,
        symbol=inst.symbol,
        exchange=inst.exchange,
        market=inst.market,
        currency=inst.currency,
        last_price=price,
        previous_close=price - Decimal("2.0000"),
        open_price=price - Decimal("1.0000"),
        high_price=price + Decimal("3.0000"),
        low_price=price - Decimal("3.0000"),
        bid_price=price - Decimal("0.0500"),
        ask_price=price + Decimal("0.0500"),
        change=Decimal("2.0000"),
        change_percent=Decimal("0.81"),
        volume=volume,
        provenance=DataProvenance(
            provider=provider_name,
            provider_key=provider_key,
            data_mode=data_mode,
            is_sample=is_sample,
            as_of=as_of,
            last_updated_at=as_of,
            fetched_at=as_of,
            exchange=inst.exchange,
            currency=inst.currency,
            market_status="OPEN",
            delay_minutes=delay_minutes,
            redistribution_scope=redistribution_scope,
            dataset_version="live-test-v1",
            disclaimer="Test personal feed.",
        ),
    )


class _ScriptedProvider:
    """Controllable provider double for testing caching, singleflight, errors, and sync."""

    def __init__(
        self,
        *,
        provider_key: str,
        provider_name: str,
        market: MarketCode,
        instruments: dict[uuid.UUID, Instrument],
        quote_factory=None,
        candles_factory=None,
        delay_seconds: float = 0.0,
    ) -> None:
        self.provider_key = provider_key
        self.provider_name = provider_name
        self.supported_markets = frozenset({market})
        self.redistribution_scope: RedistributionScope = "PERSONAL_ONLY"
        self.supported_intervals: frozenset[CandleInterval] = frozenset(
            {"1m", "5m", "15m", "1h", "1d", "1w", "1mo"}
        )
        self.supports_streaming = False
        self._market = market
        self._instruments = instruments
        self._quote_factory = quote_factory
        self._candles_factory = candles_factory
        self._delay_seconds = delay_seconds
        self.quote_calls = 0
        self.batch_calls = 0
        self.candle_calls = 0

    async def list_instrument_snapshots(
        self,
        *,
        market: MarketCode,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[InstrumentSnapshot]:
        return []

    async def get_instrument_snapshot(
        self,
        *,
        instrument_id: uuid.UUID,
    ) -> InstrumentSnapshot | None:
        return None

    async def get_quote(self, *, instrument_id: uuid.UUID) -> QuoteSnapshot | None:
        self.quote_calls += 1
        if self._delay_seconds > 0:
            await asyncio.sleep(self._delay_seconds)
        inst = self._instruments[instrument_id]
        if self._quote_factory is not None:
            return self._quote_factory(inst, self.quote_calls)
        return _make_quote(
            inst,
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            as_of=IN_OPEN_UTC if self._market == MarketCode.IN else US_OPEN_UTC,
        )

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, QuoteSnapshot]:
        self.batch_calls += 1
        out: dict[uuid.UUID, QuoteSnapshot] = {}
        for iid in instrument_ids:
            inst = self._instruments.get(iid)
            if inst is None:
                continue
            if self._quote_factory is not None:
                out[iid] = self._quote_factory(inst, self.batch_calls)
            else:
                out[iid] = _make_quote(
                    inst,
                    provider_key=self.provider_key,
                    provider_name=self.provider_name,
                    as_of=IN_OPEN_UTC if self._market == MarketCode.IN else US_OPEN_UTC,
                )
        return out

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> CandleSeriesResult | None:
        self.candle_calls += 1
        inst = self._instruments[instrument_id]
        candles = self._candles_factory(inst) if self._candles_factory else []
        as_of = IN_OPEN_UTC if self._market == MarketCode.IN else US_OPEN_UTC
        return CandleSeriesResult(
            instrument_id=inst.id,
            symbol=inst.symbol,
            exchange=inst.exchange,
            market=inst.market,
            currency=inst.currency,
            interval=interval,
            range_code=range_code,
            candles=candles,
            provenance=DataProvenance(
                provider=self.provider_name,
                provider_key=self.provider_key,
                data_mode="EOD",
                is_sample=False,
                as_of=as_of,
                last_updated_at=as_of,
                fetched_at=as_of,
                exchange=inst.exchange,
                currency=inst.currency,
                market_status="OPEN",
                redistribution_scope="PERSONAL_ONLY",
                dataset_version="sync-v1",
                disclaimer="Test historical sync feed.",
            ),
        )

    async def health_check(self, *, market: MarketCode) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="HEALTHY",
            data_mode="REALTIME",
            redistribution_scope="PERSONAL_ONLY",
            supports_intraday=True,
            supports_streaming=False,
            ws_state="POLLING_FALLBACK",
        )


def test_quote_cache_expiration_never_serves_expired_as_live() -> None:
    """Verify TTL cache distinguishes fresh vs cached and evicts expired quotes."""
    cache = InMemoryTTLQuoteCache()
    inst = Instrument(
        id=uuid.uuid4(),
        symbol="AAPL",
        exchange="NASDAQ",
        market="US",
        currency="USD",
        name="Apple Inc.",
    )
    t0 = US_OPEN_UTC
    quote = _make_quote(
        inst,
        provider_key="alpaca_personal",
        provider_name="Alpaca (Test)",
        as_of=t0,
    )
    cache.set(
        market="US",
        instrument_id=inst.id,
        provider_key="alpaca_personal",
        quote=quote,
        ttl_seconds=15,
        now=t0,
    )

    # 5 seconds later -> cache HIT with explicit cached metadata
    hit = cache.get(
        market="US",
        instrument_id=inst.id,
        provider_key="alpaca_personal",
        now=t0 + timedelta(seconds=5),
    )
    assert hit is not None
    assert hit.provenance.is_cached is True
    assert hit.provenance.cache_age_seconds == 5
    assert hit.provenance.cache_expires_at == t0 + timedelta(seconds=15)

    # Market isolation: same UUID under IN or different provider_key must NOT hit
    assert (
        cache.get(
            market="IN",
            instrument_id=inst.id,
            provider_key="alpaca_personal",
            now=t0 + timedelta(seconds=5),
        )
        is None
    )
    assert (
        cache.get(
            market="US",
            instrument_id=inst.id,
            provider_key="sample",
            now=t0 + timedelta(seconds=5),
        )
        is None
    )

    # At exact expiration (15s) -> MUST miss and evict (never serve expired price as live!)
    expired = cache.get(
        market="US",
        instrument_id=inst.id,
        provider_key="alpaca_personal",
        now=t0 + timedelta(seconds=15),
    )
    assert expired is None


async def test_concurrent_quote_requests_coalesce_to_single_provider_call(
    db_session: AsyncSession,
) -> None:
    """8 concurrent requests for the same instrument trigger only 1 upstream provider call."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    us_inst = (await repo.list_instruments(market="US", asset_class="EQUITY"))[0]

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        US_MARKET_PROVIDER="alpaca_personal",
    )
    adapter = _ScriptedProvider(
        provider_key="alpaca_personal",
        provider_name="Alpaca Personal",
        market=MarketCode.US,
        instruments={us_inst.id: us_inst},
        delay_seconds=0.05,
    )
    engine = MarketDataEngine(cfg)
    registry = MarketDataProviderRegistry(db_session, cfg, adapters={"alpaca_personal": adapter})
    quote_svc = QuoteService(db_session, cfg, registry=registry, engine=engine)

    results = await asyncio.gather(
        *[
            quote_svc.get_quote(
                instrument_id=us_inst.id,
                acting_user_email="owner@tradewise.dev",
                now=US_OPEN_UTC,
            )
            for _ in range(8)
        ]
    )
    assert len(results) == 8
    assert all(r is not None and r.last_price == Decimal("250.0000") for r in results)
    assert adapter.quote_calls == 1

    # Subsequent call within TTL hits cache without calling provider again
    cached = await quote_svc.get_quote(
        instrument_id=us_inst.id,
        acting_user_email="owner@tradewise.dev",
        now=US_OPEN_UTC + timedelta(seconds=5),
    )
    assert cached is not None
    assert cached.provenance.is_cached is True
    assert cached.provenance.cache_age_seconds == 5
    assert adapter.quote_calls == 1


async def test_rate_limiter_http_429_backoff_and_circuit_breaker() -> None:
    """Verify token bucket pacing, 429 Retry-After backoff with jitter, and circuit breaker."""
    # 1. Token bucket pacing with deterministic fake clock/sleep
    clock = [0.0]
    sleeps: list[float] = []

    async def fake_sleep(duration: float) -> None:
        sleeps.append(duration)
        clock[0] += duration

    bucket = ProviderTokenBucket(
        rate_per_second=2.0,
        burst=2,
        monotonic_fn=lambda: clock[0],
        sleep_fn=fake_sleep,
    )
    assert await bucket.acquire() == 0.0
    assert await bucket.acquire() == 0.0
    waited = await bucket.acquire()
    assert waited == pytest.approx(0.5, rel=0.05)
    assert len(sleeps) == 1

    # 2. HTTP 429 retry with Retry-After and transient recovery
    retry_sleeps: list[float] = []

    async def record_sleep(d: float) -> None:
        retry_sleeps.append(d)

    attempts = 0

    async def flaky_429_then_ok() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ProviderRateLimitError("alpaca_personal", retry_after_seconds=1.25)
        if attempts == 2:
            raise ProviderTransientError("alpaca_personal", "503 upstream timeout")
        return "ok"

    breaker = ProviderCircuitBreaker(
        provider_key="alpaca_personal",
        failure_threshold=3,
        cooldown_seconds=30.0,
        monotonic_fn=lambda: clock[0],
    )
    result = await execute_with_resilience(
        provider_key="alpaca_personal",
        operation=flaky_429_then_ok,
        circuit_breaker=breaker,
        retry_policy=ProviderRetryPolicy(
            max_attempts=3,
            base_delay_seconds=0.5,
            max_delay_seconds=4.0,
        ),
        sleep_fn=record_sleep,
        rand_fn=lambda lo, hi: 0.75,
    )
    assert result == "ok"
    assert attempts == 3
    assert retry_sleeps[0] == pytest.approx(1.25)
    assert retry_sleeps[1] == pytest.approx(0.75)  # base 0.5 * 2^1 * jitter 0.75
    assert breaker.consecutive_failures == 0
    assert breaker.is_open is False

    # 3. Repeated failures open the circuit breaker and block immediate calls
    async def always_fail() -> str:
        raise ProviderTransientError("alpaca_personal", "502 bad gateway")

    with pytest.raises(ProviderUnavailableError):
        await execute_with_resilience(
            provider_key="alpaca_personal",
            operation=always_fail,
            circuit_breaker=breaker,
            retry_policy=ProviderRetryPolicy(max_attempts=3, base_delay_seconds=0.01),
            sleep_fn=record_sleep,
        )
    assert breaker.is_open is True

    with pytest.raises(ProviderCircuitOpenError):
        await execute_with_resilience(
            provider_key="alpaca_personal",
            operation=always_fail,
            circuit_breaker=breaker,
        )

    # 4. Auth expiry fails immediately (1 attempt, never retried blindly)
    auth_attempts = 0

    async def auth_expired() -> str:
        nonlocal auth_attempts
        auth_attempts += 1
        raise ProviderAuthExpiredError("upstox_personal", "Daily OAuth token expired")

    with pytest.raises(ProviderAuthExpiredError):
        await execute_with_resilience(
            provider_key="upstox_personal",
            operation=auth_expired,
            retry_policy=ProviderRetryPolicy(max_attempts=3),
            sleep_fn=record_sleep,
        )
    assert auth_attempts == 1


def test_strict_quote_and_candle_validation_rejects_malformed_data() -> None:
    """Verify invalid prices, OHLC bounds, currencies, volumes, and timestamps are rejected."""
    cfg = Settings(_env_file=None)
    inst = Instrument(
        id=uuid.uuid4(),
        symbol="RELIANCE",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="Reliance Industries Ltd",
    )

    # Negative price rejected
    bad_price = _make_quote(
        inst,
        provider_key="upstox_personal",
        provider_name="Upstox",
        price=Decimal("-10.0000"),
        as_of=IN_OPEN_UTC,
    )
    with pytest.raises(MarketDataValidationError, match="NON_POSITIVE_PRICE"):
        validate_quote(bad_price, expected_instrument=inst, app_settings=cfg, now=IN_OPEN_UTC)

    # Wrong currency rejected (USD quote for INR instrument)
    base_in_quote = _make_quote(
        inst,
        provider_key="upstox_personal",
        provider_name="Upstox",
        as_of=IN_OPEN_UTC,
    )
    wrong_ccy = replace(base_in_quote, currency="USD")
    with pytest.raises(MarketDataValidationError, match="CURRENCY_MISMATCH"):
        validate_quote(wrong_ccy, expected_instrument=inst, app_settings=cfg, now=IN_OPEN_UTC)

    # Negative volume rejected
    bad_vol = _make_quote(
        inst,
        provider_key="upstox_personal",
        provider_name="Upstox",
        volume=-5,
        as_of=IN_OPEN_UTC,
    )
    with pytest.raises(MarketDataValidationError, match="NEGATIVE_VOLUME"):
        validate_quote(bad_vol, expected_instrument=inst, app_settings=cfg, now=IN_OPEN_UTC)

    # Naive timestamp rejected
    naive_quote = _make_quote(
        inst,
        provider_key="upstox_personal",
        provider_name="Upstox",
        as_of=datetime(2026, 4, 15, 5, 0),
    )
    with pytest.raises(MarketDataValidationError, match="NAIVE_TIMESTAMP"):
        validate_quote(naive_quote, expected_instrument=inst, app_settings=cfg, now=IN_OPEN_UTC)

    # Sample quote claiming REALTIME rejected
    contradictory = _make_quote(
        inst,
        provider_key="sample",
        provider_name="Sample",
        data_mode="REALTIME",
        is_sample=True,
        as_of=IN_OPEN_UTC,
    )
    with pytest.raises(MarketDataValidationError, match="PROVENANCE_CONTRADICTION"):
        validate_quote(contradictory, expected_instrument=inst, app_settings=cfg, now=IN_OPEN_UTC)

    # Invalid OHLC candle rejected (high < close)
    bad_candle = CandlePoint(
        timestamp=IN_OPEN_UTC,
        open=Decimal("100.00"),
        high=Decimal("101.00"),
        low=Decimal("99.00"),
        close=Decimal("105.00"),
        volume=1000,
    )
    with pytest.raises(MarketDataValidationError, match="OHLC_HIGH_BOUNDS"):
        validate_candle(bad_candle, interval="1d", now=IN_OPEN_UTC)


async def test_historical_ohlcv_sync_is_idempotent_and_detects_gaps(
    db_session: AsyncSession,
) -> None:
    """Verify idempotent sync avoids duplicates, drops invalid bars, and reports missing days."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    in_inst = (await repo.list_instruments(market="IN", asset_class="EQUITY"))[0]

    # Mon Apr 13, Wed Apr 15 (Apr 14 is Ambedkar Jayanti holiday -> NOT missing!),
    # Thu Apr 16 MISSING -> should be reported honestly; Fri Apr 17 present + 1 malformed bar
    raw_bars = [
        CandlePoint(
            timestamp=datetime(2026, 4, 13, 10, 0, tzinfo=UTC),
            open=Decimal("1300.0000"),
            high=Decimal("1320.0000"),
            low=Decimal("1295.0000"),
            close=Decimal("1315.0000"),
            volume=500000,
        ),
        CandlePoint(
            timestamp=datetime(2026, 4, 15, 10, 0, tzinfo=UTC),
            open=Decimal("1315.0000"),
            high=Decimal("1330.0000"),
            low=Decimal("1310.0000"),
            close=Decimal("1325.0000"),
            volume=600000,
        ),
        # Intentionally omitting 2026-04-16 (normal IN trading day)
        CandlePoint(
            timestamp=datetime(2026, 4, 17, 10, 0, tzinfo=UTC),
            open=Decimal("1325.0000"),
            high=Decimal("1340.0000"),
            low=Decimal("1320.0000"),
            close=Decimal("1335.0000"),
            volume=550000,
        ),
        # Malformed bar (negative price) must be rejected without crashing
        CandlePoint(
            timestamp=datetime(2026, 4, 20, 10, 0, tzinfo=UTC),
            open=Decimal("-5.0000"),
            high=Decimal("10.0000"),
            low=Decimal("-10.0000"),
            close=Decimal("5.0000"),
            volume=100,
        ),
    ]

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
    )
    adapter = _ScriptedProvider(
        provider_key="upstox_personal",
        provider_name="Upstox Personal (Test)",
        market=MarketCode.IN,
        instruments={in_inst.id: in_inst},
        candles_factory=lambda _inst: raw_bars,
    )
    engine = MarketDataEngine(cfg)
    registry = MarketDataProviderRegistry(db_session, cfg, adapters={"upstox_personal": adapter})
    sync_service = HistoricalSyncService(db_session, cfg, registry=registry, engine=engine)

    # First sync inserts 3 valid bars, rejects 1 invalid bar, detects 2026-04-16 missing
    # (and does NOT falsely flag 2026-04-14 Dr. Ambedkar Jayanti holiday as missing!).
    now_after = datetime(2026, 4, 21, 10, 0, tzinfo=UTC)
    report1 = await sync_service.sync_instrument_candles(
        instrument_id=in_inst.id,
        interval="1d",
        range_code="1m",
        acting_user_email="owner@tradewise.dev",
        now=now_after,
    )
    assert report1.inserted_count == 3
    assert report1.updated_count == 0
    assert report1.skipped_duplicate_count == 0
    assert report1.rejected_invalid_count == 1
    assert report1.missing_trading_days == (date(2026, 4, 16),)
    assert report1.is_partial is True

    # Second identical sync is 100% idempotent: 0 inserts, 0 updates, 3 skipped duplicates
    report2 = await sync_service.sync_instrument_candles(
        instrument_id=in_inst.id,
        interval="1d",
        range_code="1m",
        acting_user_email="owner@tradewise.dev",
        now=now_after,
    )
    assert report2.inserted_count == 0
    assert report2.updated_count == 0
    assert report2.skipped_duplicate_count == 3

    # Verify DB contains exactly 3 non-sample rows (no invented bar for 2026-04-16!)
    rows = (
        await db_session.execute(
            select(MarketCandle).where(
                MarketCandle.instrument_id == in_inst.id,
                MarketCandle.is_sample.is_(False),
                MarketCandle.data_source == "Upstox Personal (Test)",
            )
        )
    ).scalars().all()
    assert len(rows) == 3


async def test_stale_data_rejected_by_paper_trading_and_persisted_in_health(
    db_session: AsyncSession,
) -> None:
    """Stale real-time quote must NOT execute simulated orders and must update provider health."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    us_inst = (await repo.list_instruments(market="US", asset_class="EQUITY"))[0]

    owner = User(
        email="owner@tradewise.dev",
        full_name="Owner User",
        password_hash="not-used",
        is_active=True,
        is_email_verified=True,
    )
    db_session.add(owner)
    await db_session.commit()

    # Quote is 10 minutes old during an OPEN US session -> exceeds 90s REALTIME stale threshold
    stale_ts = US_OPEN_UTC - timedelta(minutes=10)
    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        US_MARKET_PROVIDER="alpaca_personal",
        QUOTE_STALE_REALTIME_SECONDS=90,
    )
    stale_adapter = _ScriptedProvider(
        provider_key="alpaca_personal",
        provider_name="Alpaca Personal",
        market=MarketCode.US,
        instruments={us_inst.id: us_inst},
        quote_factory=lambda inst, _n: _make_quote(
            inst,
            provider_key="alpaca_personal",
            provider_name="Alpaca Personal",
            as_of=stale_ts,
            data_mode="REALTIME",
        ),
    )
    engine = MarketDataEngine(cfg)
    registry = MarketDataProviderRegistry(
        db_session,
        cfg,
        adapters={"alpaca_personal": stale_adapter},
    )

    # 1. QuoteService flags quote as stale, persists DEGRADED health with stale detection,
    #    and does NOT cache it as fresh.
    quote_svc = QuoteService(db_session, cfg, registry=registry, engine=engine)
    quote = await quote_svc.get_quote(
        instrument_id=us_inst.id,
        acting_user_email="owner@tradewise.dev",
        now=US_OPEN_UTC,
    )
    assert quote is not None
    assert quote.provenance.is_stale is True
    assert quote.provenance.stale_reason is not None

    ops_repo = MarketDataOpsRepository(db_session)
    health_row = await ops_repo.get_provider_health("alpaca_personal")
    assert health_row is not None
    assert health_row.status == "DEGRADED"
    assert health_row.last_success_at is not None

    market_svc = MarketService(db_session, cfg, registry=registry, engine=engine)
    status_resp = await market_svc.get_providers_status(acting_user_email="owner@tradewise.dev")
    us_health = next(p for p in status_resp.providers if p.market == "US")
    assert us_health.status == "DEGRADED"
    assert us_health.stale_data_detected is True

    # 2. PaperTradingService must REJECT simulated order on stale quote (never silently fill!)
    paper_svc = PaperTradingService(db_session, cfg, registry=registry, engine=engine)
    account = await paper_svc.create_account(
        user_id=owner.id,
        payload=CreatePaperAccountRequest(
            name="US Paper Account",
            market="US",
            initial_capital=Decimal("50000.00"),
        ),
    )
    order = await paper_svc.place_order(
        user_id=owner.id,
        account_id=account.id,
        acting_user_email="owner@tradewise.dev",
        payload=PlacePaperOrderRequest(
            instrument_id=us_inst.id,
            side="BUY",
            order_type="MARKET",
            quantity=Decimal("5"),
            confirmed=True,
        ),
    )
    assert order.status == "REJECTED"
    assert order.rejection_reason is not None
    assert "REFERENCE_PRICE_STALE" in order.rejection_reason

    # Verify cash balance was untouched by the rejected order
    refreshed_acct = await paper_svc.get_account(user_id=owner.id, account_id=account.id)
    assert refreshed_acct.cash_balance == Decimal("50000.0000")


async def test_watchlist_batched_quotes_and_user_isolation(
    db_session: AsyncSession,
) -> None:
    """WatchlistService uses ONE batch quote lookup and enforces strict owner/user isolation."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    us_equities = await repo.list_instruments(market="US", asset_class="EQUITY")
    assert len(us_equities) >= 2
    inst1, inst2 = us_equities[0], us_equities[1]

    owner = User(
        email="owner@tradewise.dev",
        full_name="Owner",
        password_hash="x",
        is_active=True,
        is_email_verified=True,
    )
    other = User(
        email="other@tradewise.dev",
        full_name="Other",
        password_hash="y",
        is_active=True,
        is_email_verified=True,
    )
    db_session.add_all([owner, other])
    await db_session.commit()

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        US_MARKET_PROVIDER="alpaca_personal",
    )
    us_adapter = _ScriptedProvider(
        provider_key="alpaca_personal",
        provider_name="Alpaca Personal",
        market=MarketCode.US,
        instruments={inst1.id: inst1, inst2.id: inst2},
    )
    engine = MarketDataEngine(cfg)
    registry = MarketDataProviderRegistry(db_session, cfg, adapters={"alpaca_personal": us_adapter})
    wl_svc = WatchlistService(db_session, cfg, registry=registry, engine=engine)

    # Owner creates watchlist with 2 US stocks
    wl_owner = await wl_svc.create_watchlist(
        user_id=owner.id,
        acting_user_email=owner.email,
        payload=CreateWatchlistRequest(name="US Tech", market="US"),
    )
    await wl_svc.add_item(
        user_id=owner.id,
        watchlist_id=wl_owner.id,
        acting_user_email=owner.email,
        payload=AddWatchlistItemRequest(instrument_id=inst1.id),
    )
    await wl_svc.add_item(
        user_id=owner.id,
        watchlist_id=wl_owner.id,
        acting_user_email=owner.email,
        payload=AddWatchlistItemRequest(instrument_id=inst2.id),
    )

    # Reset cache and verify list_watchlists triggers only ONE batch call for both items
    engine.quote_cache.clear()
    us_adapter.batch_calls = 0
    owner_lists = await wl_svc.list_watchlists(
        user_id=owner.id,
        market="US",
        acting_user_email=owner.email,
    )
    assert len(owner_lists) == 1
    assert len(owner_lists[0].items) == 2
    assert us_adapter.batch_calls == 1
    assert owner_lists[0].items[0].instrument.provenance.provider_key == "alpaca_personal"

    # Second list_watchlists within TTL hits cache -> 0 additional upstream batch calls!
    owner_lists_cached = await wl_svc.list_watchlists(
        user_id=owner.id,
        market="US",
        acting_user_email=owner.email,
    )
    assert us_adapter.batch_calls == 1
    assert owner_lists_cached[0].items[0].instrument.provenance.is_cached is True

    # Other user creates their own US watchlist -> MUST receive sample data only (0 personal calls!)
    wl_other = await wl_svc.create_watchlist(
        user_id=other.id,
        acting_user_email=other.email,
        payload=CreateWatchlistRequest(name="Other US", market="US"),
    )
    await wl_svc.add_item(
        user_id=other.id,
        watchlist_id=wl_other.id,
        acting_user_email=other.email,
        payload=AddWatchlistItemRequest(instrument_id=inst1.id),
    )
    other_lists = await wl_svc.list_watchlists(
        user_id=other.id,
        market="US",
        acting_user_email=other.email,
    )
    assert len(other_lists) == 1
    assert other_lists[0].items[0].instrument.provenance.provider_key == "sample"
    assert other_lists[0].items[0].instrument.provenance.is_sample is True
    assert us_adapter.batch_calls == 1


async def test_batch_quotes_and_provider_health_api_endpoints(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Verify /markets/quotes/batch and /markets/providers/health work end-to-end."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    in_inst = (await repo.list_instruments(market="IN", asset_class="EQUITY"))[0]
    us_inst = (await repo.list_instruments(market="US", asset_class="EQUITY"))[0]

    batch_res = await client.get(
        "/api/v1/markets/quotes/batch",
        params={"instrument_ids": f"{in_inst.id},{us_inst.id}"},
    )
    assert batch_res.status_code == 200
    quotes = batch_res.json()["quotes"]
    assert len(quotes) == 2
    by_id = {q["instrument_id"]: q for q in quotes}
    assert by_id[str(in_inst.id)]["currency"] == "INR"
    assert by_id[str(us_inst.id)]["currency"] == "USD"
    assert by_id[str(in_inst.id)]["provenance"]["is_cached"] is False

    # Second call returns cached quotes cleanly
    batch_res_2 = await client.get(
        "/api/v1/markets/quotes/batch",
        params={"instrument_ids": f"{in_inst.id},{us_inst.id}"},
    )
    assert batch_res_2.status_code == 200
    quotes_2 = batch_res_2.json()["quotes"]
    assert all(q["provenance"]["is_cached"] is True for q in quotes_2)

    # Provider health endpoint exposes persisted telemetry without secrets
    health_res = await client.get("/api/v1/markets/providers/health")
    assert health_res.status_code == 200
    body = health_res.json()
    assert body["data_license_mode"] == "sample"
    assert len(body["providers"]) == 2
    assert all(p["last_success_at"] is not None for p in body["providers"])
