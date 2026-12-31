from __future__ import annotations

from decimal import Decimal

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_db
from app.main import create_app
from app.models.market import Instrument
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


async def _auth_user(client: AsyncClient, email: str, name: str) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": name, "password": "PortfolioPass123"},
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "PortfolioPass123"},
    )
    assert login.status_code == 200, login.text


async def test_sip_projection_decimal_accuracy_and_disclaimer(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/portfolio/sip/calculate",
        json={
            "market": "IN",
            "initial_lump_sum": "100000",
            "monthly_sip_amount": "10000",
            "annual_step_up_pct": "0",
            "horizon_years": 10,
            "conservative_return_pct": "8",
            "moderate_return_pct": "12",
            "optimistic_return_pct": "15",
            "inflation_rate_pct": "5",
            "target_goal_amount": "3000000",
            "actual_invested_so_far": "250000",
            "actual_current_value": "300000",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["currency"] == "INR"
    assert Decimal(data["total_invested"]) == Decimal("1300000.00")
    assert len(data["scenarios"]) == 3
    assert len(data["yearly_schedule"]) == 10
    cons, mod, opt = data["scenarios"]
    assert Decimal(cons["projected_value"]) < Decimal(mod["projected_value"])
    assert Decimal(mod["projected_value"]) < Decimal(opt["projected_value"])
    assert Decimal(mod["inflation_adjusted_value"]) < Decimal(mod["projected_value"])
    assert Decimal(data["actual_vs_target_progress_pct"]) == Decimal("10.00")
    assert "never guaranteed" in data["disclaimer"].lower()


async def test_portfolio_analytics_rebalancer_sip_plans_and_user_isolation(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)
    rel = (
        await db_session.execute(
            select(Instrument).where(Instrument.symbol == "RELIANCE", Instrument.market == "IN")
        )
    ).scalar_one()

    async with (
        await _make_client(test_engine) as user_a,
        await _make_client(test_engine) as user_b,
    ):
        await _auth_user(user_a, "p3-user-a@example.com", "Portfolio A")
        await _auth_user(user_b, "p3-user-b@example.com", "Portfolio B")

        # User A creates INR paper account and executes simulated buy
        acc = await user_a.post(
            "/api/v1/paper/accounts",
            headers=csrf_headers(user_a),
            json={"market": "IN", "name": "India Growth", "initial_capital": "500000"},
        )
        assert acc.status_code == 201, acc.text
        acc_id = acc.json()["id"]

        order = await user_a.post(
            f"/api/v1/paper/accounts/{acc_id}/orders",
            headers=csrf_headers(user_a),
            json={
                "instrument_id": str(rel.id),
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": "50",
                "confirmed": True,
            },
        )
        assert order.status_code == 201, order.text

        # Add Target Allocation & Saved SIP Plan & Manual Tracked Holding for User A
        tgt = await user_a.post(
            "/api/v1/portfolio/targets",
            headers=csrf_headers(user_a),
            json={
                "market": "IN",
                "target_type": "HOLDING",
                "target_key": "RELIANCE",
                "target_weight_pct": "20",
            },
        )
        assert tgt.status_code == 201, tgt.text
        tgt_id = tgt.json()["id"]

        plan = await user_a.post(
            "/api/v1/portfolio/plans",
            headers=csrf_headers(user_a),
            json={
                "name": "Retirement Corpus",
                "market": "IN",
                "initial_lump_sum": "50000",
                "monthly_sip_amount": "15000",
                "horizon_years": 15,
                "target_goal_amount": "8000000",
            },
        )
        assert plan.status_code == 201, plan.text
        plan_id = plan.json()["id"]

        trk = await user_a.post(
            "/api/v1/portfolio/tracked-holdings",
            headers=csrf_headers(user_a),
            json={
                "symbol": "TCS",
                "exchange": "NSE",
                "market": "IN",
                "quantity": "12",
                "avg_cost_price": "3800",
            },
        )
        assert trk.status_code == 201, trk.text
        trk_id = trk.json()["id"]

        # Verify User A analytics
        ana_a = await user_a.get("/api/v1/portfolio/analytics?market=IN")
        assert ana_a.status_code == 200, ana_a.text
        data_a = ana_a.json()
        assert data_a["currency"] == "INR"
        assert data_a["has_paper_account"] is True
        assert data_a["benchmark_symbol"] == "NIFTY50"
        assert len(data_a["holdings"]) == 1
        assert data_a["holdings"][0]["symbol"] == "RELIANCE"
        assert len(data_a["rebalance_drift"]) == 1
        assert len(data_a["equity_curve"]) >= 2

        # Strict US separation: User A has no US account yet
        ana_us = await user_a.get("/api/v1/portfolio/analytics?market=US")
        assert ana_us.status_code == 200
        assert ana_us.json()["currency"] == "USD"
        assert ana_us.json()["has_paper_account"] is False

        # Strict cross-user isolation: User B cannot view or delete User A's plans/targets/holdings
        assert (await user_b.get("/api/v1/portfolio/plans")).json() == []
        assert (await user_b.get("/api/v1/portfolio/tracked-holdings")).json() == []
        assert (
            await user_b.delete(f"/api/v1/portfolio/plans/{plan_id}", headers=csrf_headers(user_b))
        ).status_code == 404
        assert (
            await user_b.delete(f"/api/v1/portfolio/targets/{tgt_id}", headers=csrf_headers(user_b))
        ).status_code == 404
        assert (
            await user_b.delete(
                f"/api/v1/portfolio/tracked-holdings/{trk_id}", headers=csrf_headers(user_b)
            )
        ).status_code == 404
