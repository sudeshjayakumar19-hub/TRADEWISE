from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_db
from app.main import create_app
from scripts.seed_sample_data import seed_sample_market_data
from tests.conftest import csrf_headers


async def _make_client(test_engine: AsyncEngine) -> AsyncClient:
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    app = create_app()

    async def _override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:5173")


async def _register_and_login(
    client: AsyncClient,
    *,
    email: str,
    full_name: str,
    password: str = "WorkstationPass123",
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text


async def test_stock_workstation_overview_india_us_and_error_handling(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    # 1. India equity (RELIANCE -> NSE, IN, INR)
    in_resp = await client.get("/api/v1/stocks/RELIANCE")
    assert in_resp.status_code == 200, in_resp.text
    in_data = in_resp.json()
    assert in_data["symbol"] == "RELIANCE"
    assert in_data["exchange"] == "NSE"
    assert in_data["market"] == "IN"
    assert in_data["currency"] == "INR"
    assert Decimal(in_data["latest_close"]) > Decimal("0")
    assert in_data["trading_days_available"] > 0
    assert in_data["earliest_candle_at"] is not None
    assert in_data["latest_candle_at"] is not None
    assert in_data["provenance"]["is_sample"] is True
    assert in_data["provenance"]["data_mode"] == "SAMPLE"
    assert in_data["provenance"]["redistribution_scope"] == "SAMPLE_ONLY"
    # Full Phase 4 capabilities (profile, fundamentals, financial statements & news feed enabled)
    assert in_data["capabilities"]["supports_intraday"] is False
    assert in_data["capabilities"]["has_company_profile"] is True
    assert in_data["capabilities"]["has_fundamentals"] is True
    assert in_data["capabilities"]["has_financial_statements"] is True
    assert in_data["capabilities"]["has_news_feed"] is True
    assert in_data["profile_summary"] is not None
    assert in_data["profile_summary"]["reporting_currency"] == "INR"
    assert "1d" in in_data["capabilities"]["supported_intervals"]

    # 2. EXCHANGE:SYMBOL syntax works deterministically
    prefixed = await client.get("/api/v1/stocks/NSE:RELIANCE")
    assert prefixed.status_code == 200
    assert prefixed.json()["id"] == in_data["id"]

    # 3. US equity (AAPL -> NASDAQ, US, USD)
    us_resp = await client.get("/api/v1/stocks/AAPL?market=US")
    assert us_resp.status_code == 200, us_resp.text
    us_data = us_resp.json()
    assert us_data["symbol"] == "AAPL"
    assert us_data["exchange"] == "NASDAQ"
    assert us_data["market"] == "US"
    assert us_data["currency"] == "USD"
    assert Decimal(us_data["latest_close"]) > Decimal("0")
    assert us_data["provenance"]["is_sample"] is True

    # 4. Cross-market mismatch returns 404 (never silently swaps IN <-> US)
    mismatch = await client.get("/api/v1/stocks/AAPL?market=IN")
    assert mismatch.status_code == 404

    # 5. Unknown ticker returns 404 (never fabricates instrument)
    missing = await client.get("/api/v1/stocks/NOTAREALTICKER")
    assert missing.status_code == 404

    # 6. Invalid market filter returns 422
    invalid_market = await client.get("/api/v1/stocks/RELIANCE?market=EU")
    assert invalid_market.status_code == 422


async def test_stock_my_activity_requires_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    resp = await client.get("/api/v1/stocks/RELIANCE/my-activity")
    assert resp.status_code == 401


async def test_stock_my_activity_aggregation_and_strict_tenant_isolation(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    async with (
        await _make_client(test_engine) as user_a,
        await _make_client(test_engine) as user_b,
    ):
        await _register_and_login(
            user_a,
            email="ws-user-a@example.com",
            full_name="Workstation User A",
        )
        await _register_and_login(
            user_b,
            email="ws-user-b@example.com",
            full_name="Workstation User B",
        )

        # Fetch RELIANCE overview to get instrument_id and date window
        rel_overview = (await user_a.get("/api/v1/stocks/RELIANCE")).json()
        rel_id = rel_overview["id"]
        start_date = rel_overview["earliest_candle_at"][:10]
        end_date = rel_overview["latest_candle_at"][:10]

        # 1. User A adds RELIANCE to an IN watchlist
        wl_resp = await user_a.post(
            "/api/v1/watchlists",
            json={"name": "India Core", "market": "IN"},
            headers=csrf_headers(user_a),
        )
        assert wl_resp.status_code == 201, wl_resp.text
        wl_id = wl_resp.json()["id"]

        add_item_resp = await user_a.post(
            f"/api/v1/watchlists/{wl_id}/items",
            json={"instrument_id": rel_id},
            headers=csrf_headers(user_a),
        )
        assert add_item_resp.status_code == 201, add_item_resp.text

        # 2. User A creates IN paper account and buys 5 RELIANCE shares
        acct_resp = await user_a.post(
            "/api/v1/paper/accounts",
            json={"market": "IN", "name": "India Virtual", "initial_capital": "500000.00"},
            headers=csrf_headers(user_a),
        )
        assert acct_resp.status_code == 201, acct_resp.text
        acct_id = acct_resp.json()["id"]

        order_resp = await user_a.post(
            f"/api/v1/paper/accounts/{acct_id}/orders",
            json={
                "instrument_id": rel_id,
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": "5",
                "confirmed": True,
            },
            headers=csrf_headers(user_a),
        )
        assert order_resp.status_code == 201, order_resp.text
        assert order_resp.json()["status"] == "FILLED"

        # 3. User A logs a Trading Journal entry for RELIANCE
        journal_resp = await user_a.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "RELIANCE",
                "market": "IN",
                "strategy_name": "Trend Pullback",
                "entry_date": datetime.now(UTC).isoformat(),
                "entry_price": "1250.00",
                "quantity": "5",
                "notes": "Clean higher low near SMA 20.",
            },
            headers=csrf_headers(user_a),
        )
        assert journal_resp.status_code == 201, journal_resp.text

        # 4. User A runs and saves a historical backtest on RELIANCE
        bt_resp = await user_a.post(
            "/api/v1/backtest/run",
            json={
                "instrument_id": rel_id,
                "strategy_key": "sma_crossover",
                "strategy_params": {"fast_period": 10, "slow_period": 30},
                "timeframe": "1d",
                "start_date": start_date,
                "end_date": end_date,
                "initial_capital": "100000.00",
                "fee_bps": "10.00",
                "flat_fee": "0.00",
                "slippage_bps": "5.00",
                "save_run": True,
            },
            headers=csrf_headers(user_a),
        )
        assert bt_resp.status_code in (200, 201), bt_resp.text

        # Verify User A sees all aggregated personal activity for RELIANCE
        a_activity_resp = await user_a.get("/api/v1/stocks/RELIANCE/my-activity")
        assert a_activity_resp.status_code == 200, a_activity_resp.text
        a_act = a_activity_resp.json()
        assert a_act["symbol"] == "RELIANCE"
        assert a_act["market"] == "IN"
        assert a_act["currency"] == "INR"
        assert a_act["is_watchlisted"] is True
        assert len(a_act["watchlists"]) == 1
        assert a_act["watchlists"][0]["contains_instrument"] is True
        assert a_act["paper_account"]["account_id"] == acct_id
        assert a_act["paper_account"]["currency"] == "INR"
        assert Decimal(a_act["paper_position"]["quantity"]) == Decimal("5")
        assert Decimal(a_act["paper_position"]["average_cost"]) > Decimal("0")
        assert a_act["paper_position"]["reference_price"] is not None
        assert len(a_act["recent_orders"]) == 1
        assert a_act["recent_orders"][0]["status"] == "FILLED"
        assert len(a_act["recent_trades"]) == 1
        assert len(a_act["journal_entries"]) == 1
        assert a_act["journal_entries"][0]["strategy_name"] == "Trend Pullback"
        assert len(a_act["backtest_runs"]) == 1
        assert a_act["backtest_runs"][0]["strategy_key"] == "sma_crossover"

        # Verify zero India -> US cross-market mixing for User A on AAPL
        a_us_resp = await user_a.get("/api/v1/stocks/AAPL/my-activity")
        assert a_us_resp.status_code == 200
        a_us = a_us_resp.json()
        assert a_us["market"] == "US"
        assert a_us["currency"] == "USD"
        assert a_us["is_watchlisted"] is False
        assert a_us["paper_account"] is None
        assert a_us["paper_position"] is None
        assert a_us["recent_orders"] == []
        assert a_us["journal_entries"] == []
        assert a_us["backtest_runs"] == []

        # Verify strict tenant isolation: User B sees ZERO of User A's RELIANCE activity
        b_activity_resp = await user_b.get("/api/v1/stocks/RELIANCE/my-activity")
        assert b_activity_resp.status_code == 200
        b_act = b_activity_resp.json()
        assert b_act["is_watchlisted"] is False
        assert b_act["watchlists"] == []
        assert b_act["paper_account"] is None
        assert b_act["paper_position"] is None
        assert b_act["recent_orders"] == []
        assert b_act["recent_trades"] == []
        assert b_act["journal_entries"] == []
        assert b_act["backtest_runs"] == []
