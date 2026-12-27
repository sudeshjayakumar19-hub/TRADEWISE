from __future__ import annotations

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
    password: str = "BacktestPass123",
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


async def test_backtest_api_strategies_date_validation_compare_and_user_isolation(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    async with (
        await _make_client(test_engine) as user_a,
        await _make_client(test_engine) as user_b,
    ):
        # Unauthenticated blocked
        assert (await user_a.get("/api/v1/backtest/instruments")).status_code == 401
        assert (await user_a.get("/api/v1/backtest/runs")).status_code == 401

        await _register_and_login(user_a, email="bt_a@example.com", full_name="Backtest A")
        await _register_and_login(user_b, email="bt_b@example.com", full_name="Backtest B")

        # 1. Verify strategies catalog lists all 4 supported strategies
        strats_res = await user_a.get("/api/v1/backtest/strategies")
        assert strats_res.status_code == 200
        strats = strats_res.json()
        assert {s["key"] for s in strats} == {
            "sma_crossover",
            "ema_crossover",
            "rsi_threshold",
            "bollinger_bands",
        }

        # 2. Verify instruments list exposes exact available historical windows for IN & US
        in_res = await user_a.get("/api/v1/backtest/instruments", params={"market": "IN"})
        us_res = await user_a.get("/api/v1/backtest/instruments", params={"market": "US"})
        in_insts = in_res.json()
        us_insts = us_res.json()
        assert len(in_insts) >= 5
        assert len(us_insts) >= 5
        rel = next(i for i in in_insts if i["symbol"] == "RELIANCE")
        aapl = next(i for i in us_insts if i["symbol"] == "AAPL")
        assert rel["currency"] == "INR"
        assert aapl["currency"] == "USD"

        # 3. Dates outside available sample dataset MUST be rejected (422), never substituted
        out_of_range = await user_a.post(
            "/api/v1/backtest/run",
            json={
                "instrument_id": rel["id"],
                "strategy_key": "sma_crossover",
                "strategy_params": {"fast_period": 10, "slow_period": 25},
                "timeframe": "1d",
                "start_date": "2020-01-01",
                "end_date": rel["available_end_date"],
                "initial_capital": "500000",
            },
            headers=csrf_headers(user_a),
        )
        assert out_of_range.status_code == 422
        assert "outside the available historical sample dataset" in out_of_range.json()["detail"]

        # 4. Run & save an India (INR) SMA Crossover backtest
        run_in = await user_a.post(
            "/api/v1/backtest/run",
            json={
                "instrument_id": rel["id"],
                "strategy_key": "sma_crossover",
                "strategy_params": {"fast_period": 8, "slow_period": 20},
                "timeframe": "1d",
                "start_date": rel["available_start_date"],
                "end_date": rel["available_end_date"],
                "initial_capital": "500000",
                "fee_bps": "10",
                "flat_fee": "20",
                "slippage_bps": "5",
                "save_run": True,
            },
            headers=csrf_headers(user_a),
        )
        assert run_in.status_code == 201, run_in.text
        bt_in = run_in.json()
        assert bt_in["currency"] == "INR"
        assert bt_in["benchmark_symbol"] == "NIFTY50"
        assert bt_in["benchmark_return_percent"] is not None
        assert bt_in["provenance"]["is_sample"] is True
        assert len(bt_in["provenance"]["disclaimers"]) >= 5
        assert len(bt_in["equity_curve"]) == bt_in["provenance"]["candles_evaluated"]
        assert len(bt_in["price_candles"]) == bt_in["provenance"]["candles_evaluated"]
        assert Decimal(bt_in["final_capital"]) >= Decimal("0")

        # 5. Run a US (USD) RSI Threshold backtest (unsaved preview)
        run_us = await user_a.post(
            "/api/v1/backtest/run",
            json={
                "instrument_id": aapl["id"],
                "strategy_key": "rsi_threshold",
                "strategy_params": {"period": 14, "oversold": 35, "overbought": 65},
                "timeframe": "1d",
                "start_date": aapl["available_start_date"],
                "end_date": aapl["available_end_date"],
                "initial_capital": "25000",
                "fee_bps": "2",
                "flat_fee": "1",
                "slippage_bps": "5",
                "save_run": False,
            },
            headers=csrf_headers(user_a),
        )
        assert run_us.status_code == 201, run_us.text
        bt_us = run_us.json()
        assert bt_us["currency"] == "USD"
        assert bt_us["benchmark_symbol"] == "SPX"
        assert bt_us["benchmark_return_percent"] is not None
        assert bt_us["is_saved"] is False

        # 6. Compare 3 strategies on the exact same instrument & window
        cmp_res = await user_a.post(
            "/api/v1/backtest/compare",
            json={
                "instrument_id": rel["id"],
                "timeframe": "1d",
                "start_date": rel["available_start_date"],
                "end_date": rel["available_end_date"],
                "initial_capital": "500000",
                "fee_bps": "10",
                "flat_fee": "20",
                "slippage_bps": "5",
                "strategies": [
                    {
                        "strategy_key": "sma_crossover",
                        "strategy_params": {"fast_period": 8, "slow_period": 20},
                    },
                    {
                        "strategy_key": "ema_crossover",
                        "strategy_params": {"fast_period": 9, "slow_period": 21},
                    },
                    {
                        "strategy_key": "bollinger_bands",
                        "strategy_params": {
                            "period": 20,
                            "std_dev": 2.0,
                            "exit_target": "middle_band",
                        },
                    },
                ],
            },
            headers=csrf_headers(user_a),
        )
        assert cmp_res.status_code == 200, cmp_res.text
        cmp_data = cmp_res.json()
        assert len(cmp_data["results"]) == 3
        assert cmp_data["benchmark_symbol"] == "NIFTY50"

        # 7. Saved history & strict user isolation
        runs_a = (await user_a.get("/api/v1/backtest/runs")).json()
        assert len(runs_a) == 1  # only the save_run=True backtest persisted
        saved_id = runs_a[0]["id"]

        detail_a = await user_a.get(f"/api/v1/backtest/runs/{saved_id}")
        assert detail_a.status_code == 200
        assert detail_a.json()["id"] == saved_id

        # User B must NEVER see, inspect, or delete User A's saved backtest
        assert (await user_b.get("/api/v1/backtest/runs")).json() == []
        assert (await user_b.get(f"/api/v1/backtest/runs/{saved_id}")).status_code == 404
        assert (
            await user_b.delete(
                f"/api/v1/backtest/runs/{saved_id}",
                headers=csrf_headers(user_b),
            )
        ).status_code == 404

        # User A deletes own saved run cleanly
        del_a = await user_a.delete(
            f"/api/v1/backtest/runs/{saved_id}",
            headers=csrf_headers(user_a),
        )
        assert del_a.status_code == 204
        assert (await user_a.get("/api/v1/backtest/runs")).json() == []
