from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MarketCode
from app.models.market import Instrument, MarketCandle
from app.models.market_data_ops import (
    InstrumentProviderMapping,
    MarketQuoteCache,
    ProviderHealthSnapshot,
    ProviderOAuthToken,
)
from app.providers.base import (
    CandleInterval,
    CandlePoint,
    CandleRange,
    CandleSeriesResult,
    DataProvenance,
    InstrumentSnapshot,
    ProviderHealthReport,
    ProviderUnavailableError,
    QuoteSnapshot,
    RedistributionScope,
)
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.market_repo import MarketRepository
from app.services.market_service import MarketService
from scripts.seed_sample_data import seed_sample_market_data


class _RecordingMarketProvider:
    """Deterministic test adapter verifying per-market routing & single-fetch indicators."""

    def __init__(
        self,
        *,
        provider_key: str,
        provider_name: str,
        market: MarketCode,
        redistribution_scope: RedistributionScope = "PERSONAL_ONLY",
    ) -> None:
        self.provider_key = provider_key
        self.provider_name = provider_name
        self.supported_markets = frozenset({market})
        self.redistribution_scope = redistribution_scope
        self.supported_intervals: frozenset[CandleInterval] = frozenset(
            {"1m", "5m", "15m", "1h", "1d", "1w", "1mo"}
        )
        self.supports_streaming = True
        self._market = market
        self.calls: list[tuple[str, uuid.UUID | str]] = []

    def _prov(self, exchange: str, currency: str) -> DataProvenance:
        now = datetime(2026, 4, 15, 10, 0, tzinfo=UTC)
        return DataProvenance(
            provider=self.provider_name,
            provider_key=self.provider_key,
            data_mode="DELAYED",
            is_sample=False,
            as_of=now,
            last_updated_at=now,
            fetched_at=now,
            exchange=exchange,
            currency=currency,
            market_status="OPEN",
            delay_minutes=15,
            is_stale=False,
            stale_reason=None,
            redistribution_scope=self.redistribution_scope,
            dataset_version="test-live-v1",
            disclaimer="Test delayed feed.",
        )

    async def list_instrument_snapshots(
        self,
        *,
        market: MarketCode,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[InstrumentSnapshot]:
        self.calls.append(("list_instrument_snapshots", market.value))
        return []

    async def get_instrument_snapshot(
        self,
        *,
        instrument_id: uuid.UUID,
    ) -> InstrumentSnapshot | None:
        self.calls.append(("get_instrument_snapshot", instrument_id))
        exchange = "NSE" if self._market == MarketCode.IN else "NASDAQ"
        currency = "INR" if self._market == MarketCode.IN else "USD"
        symbol = "RELIANCE" if self._market == MarketCode.IN else "AAPL"
        return InstrumentSnapshot(
            id=instrument_id,
            symbol=symbol,
            exchange=exchange,
            market=self._market.value,
            currency=currency,
            name=f"{symbol} Test",
            asset_class="EQUITY",
            sector="Technology",
            tick_size=Decimal("0.0500"),
            lot_size=1,
            latest_close=Decimal("100.0000"),
            previous_close=Decimal("99.0000"),
            change=Decimal("1.0000"),
            change_percent=Decimal("1.01"),
            latest_volume=500000,
            period_high=Decimal("110.0000"),
            period_low=Decimal("90.0000"),
            provenance=self._prov(exchange, currency),
        )

    async def get_quote(self, *, instrument_id: uuid.UUID) -> QuoteSnapshot | None:
        self.calls.append(("get_quote", instrument_id))
        exchange = "NSE" if self._market == MarketCode.IN else "NASDAQ"
        currency = "INR" if self._market == MarketCode.IN else "USD"
        symbol = "RELIANCE" if self._market == MarketCode.IN else "AAPL"
        return QuoteSnapshot(
            instrument_id=instrument_id,
            symbol=symbol,
            exchange=exchange,
            market=self._market.value,
            currency=currency,
            last_price=Decimal("101.2500"),
            previous_close=Decimal("100.0000"),
            open_price=Decimal("100.5000"),
            high_price=Decimal("102.0000"),
            low_price=Decimal("99.8000"),
            bid_price=Decimal("101.2000"),
            ask_price=Decimal("101.3000"),
            change=Decimal("1.2500"),
            change_percent=Decimal("1.25"),
            volume=250000,
            provenance=self._prov(exchange, currency),
        )

    async def get_quotes_batch(
        self,
        *,
        instrument_ids: Sequence[uuid.UUID],
    ) -> dict[uuid.UUID, QuoteSnapshot]:
        out: dict[uuid.UUID, QuoteSnapshot] = {}
        for iid in instrument_ids:
            q = await self.get_quote(instrument_id=iid)
            if q is not None:
                out[iid] = q
        return out

    async def get_candles(
        self,
        *,
        instrument_id: uuid.UUID,
        interval: CandleInterval = "1d",
        range_code: CandleRange = "6m",
    ) -> CandleSeriesResult | None:
        self.calls.append(("get_candles", instrument_id))
        exchange = "NSE" if self._market == MarketCode.IN else "NASDAQ"
        currency = "INR" if self._market == MarketCode.IN else "USD"
        symbol = "RELIANCE" if self._market == MarketCode.IN else "AAPL"
        base_dt = datetime(2026, 1, 1, 15, 30, tzinfo=UTC)
        candles = [
            CandlePoint(
                timestamp=base_dt + timedelta(days=i),
                open=Decimal("100.0000") + Decimal(i),
                high=Decimal("102.0000") + Decimal(i),
                low=Decimal("99.0000") + Decimal(i),
                close=Decimal("101.0000") + Decimal(i),
                volume=100000 + i * 1000,
            )
            for i in range(40)
        ]
        return CandleSeriesResult(
            instrument_id=instrument_id,
            symbol=symbol,
            exchange=exchange,
            market=self._market.value,
            currency=currency,
            interval=interval,
            range_code=range_code,
            candles=candles,
            provenance=self._prov(exchange, currency),
        )

    async def health_check(self, *, market: MarketCode) -> ProviderHealthReport:
        return ProviderHealthReport(
            provider_key=self.provider_key,
            provider_name=self.provider_name,
            market=market,
            status="HEALTHY",
            data_mode="DELAYED",
            redistribution_scope=self.redistribution_scope,
            supports_intraday=True,
            supports_streaming=True,
            ws_state="CONNECTED",
        )


def test_license_mode_fail_closed_guardrails() -> None:
    """Verify DATA_LICENSE_MODE blocks unauthorized personal or unconfirmed commercial configs."""
    default_cfg = Settings(_env_file=None)
    assert default_cfg.DATA_LICENSE_MODE == "sample"
    assert default_cfg.IN_MARKET_PROVIDER == "sample"
    assert default_cfg.US_MARKET_PROVIDER == "sample"

    # Sample mode must reject any non-sample provider.
    with pytest.raises(ValidationError, match="DATA_LICENSE_MODE='sample'"):
        Settings(_env_file=None, DATA_LICENSE_MODE="sample", IN_MARKET_PROVIDER="upstox_personal")

    # Personal mode requires an explicit owner email for single-user isolation.
    with pytest.raises(ValidationError, match="PERSONAL_DATA_OWNER_EMAIL"):
        Settings(
            _env_file=None,
            DATA_LICENSE_MODE="personal_single_user",
            IN_MARKET_PROVIDER="upstox_personal",
        )

    # Personal mode is strictly forbidden in public production.
    with pytest.raises(ValidationError, match="prohibited in public production"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            APP_SECRET_KEY="a" * 48,
            COOKIE_SECURE=True,
            EMAIL_MODE="unconfigured",
            DATA_LICENSE_MODE="personal_single_user",
            PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
            US_MARKET_PROVIDER="alpaca_personal",
        )

    # Valid personal single-user dev setup passes validation.
    personal_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="Owner@TradeWise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
        US_MARKET_PROVIDER="alpaca_personal",
    )
    assert personal_cfg.PERSONAL_DATA_OWNER_EMAIL == "owner@tradewise.dev"

    # Commercial mode must reject personal-only providers.
    with pytest.raises(ValidationError, match="personal-use only"):
        Settings(
            _env_file=None,
            DATA_LICENSE_MODE="commercial_licensed",
            IN_MARKET_PROVIDER="upstox_personal",
        )

    # Commercial mode requires explicit license confirmation flags.
    with pytest.raises(ValidationError, match="COMMERCIAL_US_LICENSE_CONFIRMED"):
        Settings(
            _env_file=None,
            DATA_LICENSE_MODE="commercial_licensed",
            US_MARKET_PROVIDER="commercial_us",
            COMMERCIAL_US_LICENSE_CONFIRMED=False,
        )


def test_market_hours_calendar_ist_and_et() -> None:
    """Verify IN (IST) and US (ET with DST) session status classification."""
    # IN NSE/BSE: Wednesday 2026-04-15 10:30 IST == 05:00 UTC -> OPEN
    in_open = get_market_session_info(
        MarketCode.IN, now=datetime(2026, 4, 15, 5, 0, tzinfo=UTC)
    )
    assert in_open.status == "OPEN"
    assert in_open.is_trading_day is True

    # IN pre-open: 09:05 IST == 03:35 UTC -> PRE_MARKET
    in_pre = get_market_session_info(
        MarketCode.IN, now=datetime(2026, 4, 15, 3, 35, tzinfo=UTC)
    )
    assert in_pre.status == "PRE_MARKET"

    # IN post-close: 15:45 IST == 10:15 UTC -> POST_MARKET
    in_post = get_market_session_info(
        MarketCode.IN, now=datetime(2026, 4, 15, 10, 15, tzinfo=UTC)
    )
    assert in_post.status == "POST_MARKET"

    # IN holiday: Republic Day 2026-01-26 -> HOLIDAY
    in_holiday = get_market_session_info(
        MarketCode.IN, now=datetime(2026, 1, 26, 6, 0, tzinfo=UTC)
    )
    assert in_holiday.status == "HOLIDAY"
    assert in_holiday.holiday_name == "Republic Day"
    assert in_holiday.is_trading_day is False

    # US NYSE/NASDAQ summer EDT (UTC-4): 2026-07-08 11:00 EDT == 15:00 UTC -> OPEN
    us_edt_open = get_market_session_info(
        MarketCode.US, now=datetime(2026, 7, 8, 15, 0, tzinfo=UTC)
    )
    assert us_edt_open.status == "OPEN"

    # US winter EST (UTC-5): 2026-01-14 09:45 EST == 14:45 UTC -> OPEN
    us_est_open = get_market_session_info(
        MarketCode.US, now=datetime(2026, 1, 14, 14, 45, tzinfo=UTC)
    )
    assert us_est_open.status == "OPEN"

    # US weekend Sunday -> CLOSED
    us_weekend = get_market_session_info(
        MarketCode.US, now=datetime(2026, 4, 19, 15, 0, tzinfo=UTC)
    )
    assert us_weekend.status == "CLOSED"
    assert us_weekend.is_trading_day is False

    # US holiday: Independence Day (Observed) 2026-07-03 -> HOLIDAY
    us_holiday = get_market_session_info(
        MarketCode.US, now=datetime(2026, 7, 3, 15, 0, tzinfo=UTC)
    )
    assert us_holiday.status == "HOLIDAY"


async def test_market_service_routes_in_and_us_independently_and_enforces_owner_lock(
    db_session: AsyncSession,
) -> None:
    """Regression test for Phase 1 IN hardcoding bug + strict personal-mode owner isolation."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    in_instruments = await repo.list_instruments(market="IN", asset_class="EQUITY")
    us_instruments = await repo.list_instruments(market="US", asset_class="EQUITY")
    assert in_instruments and us_instruments
    in_inst = in_instruments[0]
    us_inst = us_instruments[0]

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
        US_MARKET_PROVIDER="alpaca_personal",
    )
    in_adapter = _RecordingMarketProvider(
        provider_key="upstox_personal",
        provider_name="Upstox Personal (Test)",
        market=MarketCode.IN,
    )
    us_adapter = _RecordingMarketProvider(
        provider_key="alpaca_personal",
        provider_name="Alpaca Personal (Test)",
        market=MarketCode.US,
    )
    registry = MarketDataProviderRegistry(
        db_session,
        cfg,
        adapters={
            "upstox_personal": in_adapter,
            "alpaca_personal": us_adapter,
        },
    )
    service = MarketService(db_session, cfg, registry=registry)

    # 1. Owner accesses IN instrument -> routes ONLY to IN adapter
    in_snap = await service.get_instrument(
        instrument_id=in_inst.id,
        acting_user_email="owner@tradewise.dev",
    )
    assert in_snap.provenance.provider_key == "upstox_personal"
    assert in_snap.provenance.is_sample is False
    assert len(in_adapter.calls) == 1
    assert len(us_adapter.calls) == 0

    # 2. Owner accesses US instrument -> routes ONLY to US adapter (proves IN-hardcoding bug fixed!)
    us_snap = await service.get_instrument(
        instrument_id=us_inst.id,
        acting_user_email="OWNER@TRADEWISE.DEV",
    )
    assert us_snap.provenance.provider_key == "alpaca_personal"
    assert us_snap.provenance.currency == "USD"
    assert len(us_adapter.calls) == 1

    # 3. Owner fetches US quote, candles, and indicators -> all route to US adapter,
    #    and get_indicators fetches candles ONCE (not twice!).
    us_quote = await service.get_quote(
        instrument_id=us_inst.id,
        acting_user_email="owner@tradewise.dev",
    )
    assert us_quote.provenance.provider_key == "alpaca_personal"
    assert us_quote.last_price == Decimal("101.2500")

    candle_calls_before = sum(1 for name, _ in us_adapter.calls if name == "get_candles")
    indicators = await service.get_indicators(
        instrument_id=us_inst.id,
        requested=["sma", "rsi"],
        interval="1d",
        range_code="1m",
        acting_user_email="owner@tradewise.dev",
    )
    candle_calls_after = sum(1 for name, _ in us_adapter.calls if name == "get_candles")
    assert indicators.provenance.provider_key == "alpaca_personal"
    assert candle_calls_after - candle_calls_before == 1

    # 4. Non-owner authenticated user & unauthenticated user MUST NOT touch personal adapters!
    in_calls_snapshot = len(in_adapter.calls)
    us_calls_snapshot = len(us_adapter.calls)

    other_user_snap = await service.get_instrument(
        instrument_id=us_inst.id,
        acting_user_email="other-user@tradewise.dev",
    )
    assert other_user_snap.provenance.provider_key == "sample"
    assert other_user_snap.provenance.is_sample is True
    assert other_user_snap.provenance.redistribution_scope == "SAMPLE_ONLY"

    anon_quote = await service.get_quote(
        instrument_id=in_inst.id,
        acting_user_email=None,
    )
    assert anon_quote.provenance.provider_key == "sample"
    assert anon_quote.provenance.is_sample is True

    assert len(in_adapter.calls) == in_calls_snapshot
    assert len(us_adapter.calls) == us_calls_snapshot


async def test_uninitialized_personal_provider_fails_closed_for_owner(
    db_session: AsyncSession,
) -> None:
    """Owner must receive explicit 503 unavailability — never silent sample data as live."""
    await seed_sample_market_data(db_session)
    repo = MarketRepository(db_session)
    in_inst = (await repo.list_instruments(market="IN", asset_class="EQUITY"))[0]

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        DATA_LICENSE_MODE="personal_single_user",
        PERSONAL_DATA_OWNER_EMAIL="owner@tradewise.dev",
        IN_MARKET_PROVIDER="upstox_personal",
    )
    registry = MarketDataProviderRegistry(db_session, cfg)  # No upstox_personal adapter registered
    service = MarketService(db_session, cfg, registry=registry)

    with pytest.raises(ProviderUnavailableError):
        registry.get_provider(MarketCode.IN, acting_user_email="owner@tradewise.dev")

    with pytest.raises(HTTPException) as exc_info:
        await service.get_instrument(
            instrument_id=in_inst.id,
            acting_user_email="owner@tradewise.dev",
        )
    assert exc_info.value.status_code == 503

    # Non-owner still safely gets sample data.
    non_owner = await service.get_instrument(
        instrument_id=in_inst.id,
        acting_user_email="guest@tradewise.dev",
    )
    assert non_owner.provenance.is_sample is True


async def test_market_api_transparency_quote_and_provider_status_endpoints(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Verify new quote & provider status endpoints return full transparency and zero secrets."""
    await seed_sample_market_data(db_session)

    status_res = await client.get("/api/v1/markets/providers/status")
    assert status_res.status_code == 200
    status_body = status_res.json()
    assert status_body["data_license_mode"] == "sample"
    assert status_body["personal_owner_session_active"] is False
    assert {p["market"] for p in status_body["providers"]} == {"IN", "US"}
    for provider in status_body["providers"]:
        assert provider["provider_key"] == "sample"
        assert provider["status"] == "SAMPLE_ONLY"
        assert provider["redistribution_scope"] == "SAMPLE_ONLY"
        assert provider["market_status"] in {
            "OPEN",
            "CLOSED",
            "PRE_MARKET",
            "POST_MARKET",
            "HOLIDAY",
        }
    assert "SECRET" not in status_res.text.upper()

    overview_res = await client.get("/api/v1/markets/US/overview")
    assert overview_res.status_code == 200
    overview = overview_res.json()
    assert overview["market_status"] in {"OPEN", "CLOSED", "PRE_MARKET", "POST_MARKET", "HOLIDAY"}
    assert overview["provenance"]["provider_key"] == "sample"
    assert overview["provenance"]["currency"] == "USD"
    assert overview["provenance"]["is_sample"] is True
    assert overview["provenance"]["last_updated_at"] is not None

    first_us_id = overview["exchange_sections"][0]["instruments"][0]["id"]
    quote_res = await client.get(f"/api/v1/instruments/{first_us_id}/quote")
    assert quote_res.status_code == 200
    quote = quote_res.json()
    assert quote["market"] == "US"
    assert quote["currency"] == "USD"
    assert Decimal(quote["last_price"]) > 0
    assert quote["provenance"]["is_sample"] is True
    assert quote["provenance"]["exchange"] in {"NYSE", "NASDAQ"}

    # Requesting unsupported intraday interval on sample provider returns explicit 422
    intraday_res = await client.get(
        f"/api/v1/instruments/{first_us_id}/candles",
        params={"interval": "1m", "range": "1d"},
    )
    assert intraday_res.status_code == 422


async def test_phase2_db_models_intraday_coexistence_and_constraints(
    db_session: AsyncSession,
) -> None:
    """Verify real and sample candles coexist and Phase 2 ops tables enforce constraints."""
    inst = Instrument(
        symbol="INFY",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="Infosys Limited",
        isin="INE009A01021",
        asset_class="EQUITY",
        sector="IT Services",
    )
    db_session.add(inst)
    await db_session.flush()

    ts = datetime(2026, 4, 15, 9, 20, tzinfo=UTC)
    sample_bar = MarketCandle(
        instrument_id=inst.id,
        interval="5m",
        timestamp=ts,
        open=Decimal("1500.0000"),
        high=Decimal("1510.0000"),
        low=Decimal("1495.0000"),
        close=Decimal("1505.0000"),
        volume=12000,
        data_source="TRADEWISE Historical Sample",
        is_sample=True,
    )
    real_bar = MarketCandle(
        instrument_id=inst.id,
        interval="5m",
        timestamp=ts,
        open=Decimal("1501.0000"),
        high=Decimal("1512.0000"),
        low=Decimal("1498.0000"),
        close=Decimal("1508.5000"),
        volume=15400,
        data_source="upstox_personal",
        is_sample=False,
    )
    db_session.add_all([sample_bar, real_bar])

    mapping = InstrumentProviderMapping(
        instrument_id=inst.id,
        provider_key="upstox_personal",
        provider_symbol="INFY",
        provider_token="NSE_EQ|INE009A01021",
        exchange_segment="NSE_EQ",
    )
    quote_cache = MarketQuoteCache(
        instrument_id=inst.id,
        provider_key="upstox_personal",
        exchange="NSE",
        currency="INR",
        data_mode="REALTIME",
        is_sample=False,
        last_price=Decimal("1508.5000"),
        previous_close=Decimal("1499.0000"),
        volume=15400,
        delay_minutes=0,
        quoted_at=ts,
    )
    health = ProviderHealthSnapshot(
        provider_key="upstox_personal",
        market="IN",
        status="HEALTHY",
        ws_state="CONNECTED",
        avg_latency_ms=42,
        error_count_1h=0,
    )
    oauth = ProviderOAuthToken(
        provider_key="upstox_personal",
        encrypted_access_token="gAAAAAB_encrypted_placeholder_ciphertext",
        token_type="Bearer",
    )
    db_session.add_all([mapping, quote_cache, health, oauth])
    await db_session.commit()

    # Duplicate provider token mapping must be blocked by unique constraint.
    dup_mapping = InstrumentProviderMapping(
        instrument_id=inst.id,
        provider_key="upstox_personal",
        provider_symbol="INFY_DUP",
        provider_token="NSE_EQ|INE009A01021",
        exchange_segment="NSE_EQ",
    )
    db_session.add(dup_mapping)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


def test_alembic_migration_0007_upgrade_downgrade_roundtrip(tmp_path: Path) -> None:
    """Verify Alembic migration 7f4a2e9c1b08 cleanly upgrades, downgrades, and re-upgrades."""
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_exe = Path(sys.executable).parent / "alembic.exe"
    if not alembic_exe.exists():
        alembic_exe = Path(sys.executable).parent / "alembic"

    db_file = tmp_path / "alembic_m1_1_check.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    for cmd in (
        [str(alembic_exe), "upgrade", "head"],
        [str(alembic_exe), "downgrade", "3458b7ecd5e6"],
        [str(alembic_exe), "upgrade", "head"],
    ):
        result = subprocess.run(
            cmd,
            cwd=str(backend_dir),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"Command {cmd} failed:\n{result.stdout}\n{result.stderr}"
