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
    password: str = "JournalPass123",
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


async def test_journal_crud_paper_trade_linking_stats_and_user_isolation(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    async with (
        await _make_client(test_engine) as user_a,
        await _make_client(test_engine) as user_b,
    ):
        # Unauthenticated blocked
        assert (await user_a.get("/api/v1/journal/entries")).status_code == 401
        assert (await user_a.get("/api/v1/journal/stats")).status_code == 401

        await _register_and_login(user_a, email="journal_a@example.com", full_name="Journal A")
        await _register_and_login(user_b, email="journal_b@example.com", full_name="Journal B")

        # 1. User A creates a MANUAL OPEN India entry (must not count toward win rate)
        create_open = await user_a.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "RELIANCE",
                "market": "IN",
                "strategy_name": "Breakout Pullback",
                "status": "OPEN",
                "entry_date": "2026-12-20T09:30:00Z",
                "entry_price": "1250.00",
                "quantity": "10",
                "stop_loss": "1210.00",
                "target_price": "1330.00",
                "entry_reason": "Clean retest above 20 SMA",
                "emotional_state": "Calm & Disciplined",
                "tags": ["Swing", "Breakout"],
                "mistakes": [],
            },
            headers=csrf_headers(user_a),
        )
        assert create_open.status_code == 201, create_open.text
        open_entry = create_open.json()
        assert open_entry["source_type"] == "MANUAL"
        assert "Not Executed" in open_entry["source_label"]
        assert open_entry["currency"] == "INR"
        assert Decimal(open_entry["expected_rr"]) == Decimal("2.00")
        assert open_entry["actual_pnl"] is None

        # Open entry cannot specify actual_pnl
        bad_open = await user_a.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "TCS",
                "market": "IN",
                "status": "OPEN",
                "entry_date": "2026-12-20T09:30:00Z",
                "entry_price": "4000.00",
                "quantity": "2",
                "actual_pnl": "150.00",
            },
            headers=csrf_headers(user_a),
        )
        assert bad_open.status_code == 422

        # 2. User A creates a COMPLETED winning INR manual entry (auto-computed P&L from exit)
        win_res = await user_a.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "INFY",
                "market": "IN",
                "strategy_name": "Breakout Pullback",
                "status": "COMPLETED",
                "entry_date": "2026-12-18T09:30:00Z",
                "exit_date": "2026-12-19T14:30:00Z",
                "entry_price": "1800.00",
                "exit_price": "1860.00",
                "quantity": "10",
                "stop_loss": "1770.00",
                "target_price": "1860.00",
                "fees": "50.00",
                "tags": ["Swing"],
                "mistakes": ["Exited Too Early"],
            },
            headers=csrf_headers(user_a),
        )
        assert win_res.status_code == 201, win_res.text
        win_entry = win_res.json()
        # (1860 - 1800) * 10 - 50 = 550.00
        assert Decimal(win_entry["actual_pnl"]) == Decimal("550.00")

        # 3. User A creates a COMPLETED losing INR entry AND a COMPLETED entry missing P&L
        loss_res = await user_a.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "TCS",
                "market": "IN",
                "strategy_name": "EMA Crossover",
                "status": "COMPLETED",
                "entry_date": "2026-12-21T09:30:00Z",
                "exit_date": "2026-12-22T11:00:00Z",
                "entry_price": "4100.00",
                "exit_price": "4020.00",
                "quantity": "5",
                "fees": "40.00",
                "mistakes": ["Chased Extended Entry", "Exited Too Early"],
            },
            headers=csrf_headers(user_a),
        )
        assert loss_res.status_code == 201, loss_res.text
        # (4020 - 4100) * 5 - 40 = -440.00
        assert Decimal(loss_res.json()["actual_pnl"]) == Decimal("-440.00")

        missing_pnl_res = await user_a.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "HDFCBANK",
                "market": "IN",
                "strategy_name": "EMA Crossover",
                "status": "COMPLETED",
                "entry_date": "2026-12-22T09:30:00Z",
                "entry_price": "1700.00",
                "quantity": "5",
                "notes": "Closed manually without exit price recorded yet",
            },
            headers=csrf_headers(user_a),
        )
        assert missing_pnl_res.status_code == 201
        assert missing_pnl_res.json()["actual_pnl"] is None

        # 4. User A creates a COMPLETED US (USD) entry -> verify INR & USD are never mixed!
        us_res = await user_a.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "AAPL",
                "market": "US",
                "strategy_name": "Breakout Pullback",
                "status": "COMPLETED",
                "entry_date": "2026-12-23T14:30:00Z",
                "exit_date": "2026-12-24T19:00:00Z",
                "entry_price": "220.00",
                "exit_price": "230.00",
                "quantity": "10",
                "fees": "2.00",
                "tags": ["US-Tech"],
            },
            headers=csrf_headers(user_a),
        )
        assert us_res.status_code == 201
        assert us_res.json()["currency"] == "USD"
        assert Decimal(us_res.json()["actual_pnl"]) == Decimal("98.00")

        # 5. Execute a real simulated Paper Trading order for User A and link it to open_entry
        acc_res = await user_a.post(
            "/api/v1/paper/accounts",
            json={"market": "IN", "initial_capital": "500000"},
            headers=csrf_headers(user_a),
        )
        assert acc_res.status_code == 201, acc_res.text
        acc_id = acc_res.json()["id"]

        in_insts = (await user_a.get("/api/v1/markets/IN/instruments")).json()
        rel_inst = next(i for i in in_insts if i["symbol"] == "RELIANCE")

        buy_ord = await user_a.post(
            f"/api/v1/paper/accounts/{acc_id}/orders",
            json={
                "instrument_id": rel_inst["id"],
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": "5",
                "client_order_id": "journal-link-test-1",
                "confirmed": True,
            },
            headers=csrf_headers(user_a),
        )
        assert buy_ord.status_code == 201, buy_ord.text
        trade_id = buy_ord.json()["execution"]["id"]

        # Eligible trades endpoint lists User A's trade as unlinked
        elig_before = (await user_a.get("/api/v1/journal/eligible-trades")).json()
        assert len(elig_before) == 1
        assert elig_before[0]["id"] == trade_id
        assert elig_before[0]["already_linked"] is False

        # Link paper trade to open_entry
        link_res = await user_a.post(
            f"/api/v1/journal/entries/{open_entry['id']}/link-trade",
            json={"paper_trade_id": trade_id, "sync_trade_fields": True},
            headers=csrf_headers(user_a),
        )
        assert link_res.status_code == 200, link_res.text
        linked = link_res.json()
        assert linked["source_type"] == "PAPER_TRADE"
        assert linked["linked_trade_id"] == trade_id
        assert linked["linked_trade"]["is_simulated"] is True
        assert Decimal(linked["quantity"]) == Decimal("5")

        # Duplicate linking to a second entry fails with 409 Conflict
        dup_link = await user_a.post(
            f"/api/v1/journal/entries/{win_entry['id']}/link-trade",
            json={"paper_trade_id": trade_id, "sync_trade_fields": False},
            headers=csrf_headers(user_a),
        )
        assert dup_link.status_code == 409

        # 6. Check honest statistics:
        # ALL markets has mixed INR + USD -> average_pnl & equity_curve must NOT mix currencies!
        stats_all = (await user_a.get("/api/v1/journal/stats", params={"market": "ALL"})).json()
        assert stats_all["total_entries"] == 5
        assert stats_all["open_entries"] == 1
        assert stats_all["completed_entries"] == 4
        assert stats_all["completed_with_pnl_count"] == 3  # excludes 1 OPEN + 1 missing P&L
        assert stats_all["completed_missing_pnl_count"] == 1
        assert stats_all["winning_trades"] == 2  # INFY (+550 INR) + AAPL (+98 USD)
        assert stats_all["losing_trades"] == 1  # TCS (-440 INR)
        assert Decimal(stats_all["win_rate_percent"]) == Decimal("66.67")
        assert stats_all["currency"] is None
        assert stats_all["average_pnl"] is None
        assert stats_all["equity_curve"] == []
        assert len(stats_all["currency_summaries"]) == 2
        assert stats_all["common_mistakes"][0] == {"mistake": "Exited Too Early", "count": 2}

        # Filter IN -> single-currency INR equity curve & exact averages
        stats_in = (await user_a.get("/api/v1/journal/stats", params={"market": "IN"})).json()
        assert stats_in["currency"] == "INR"
        assert stats_in["completed_with_pnl_count"] == 2
        assert Decimal(stats_in["win_rate_percent"]) == Decimal("50.00")
        assert Decimal(stats_in["total_recorded_pnl"]) == Decimal("110.00")  # 550 - 440
        assert Decimal(stats_in["average_pnl"]) == Decimal("55.00")
        assert len(stats_in["equity_curve"]) == 2
        assert Decimal(stats_in["equity_curve"][0]["cumulative_pnl"]) == Decimal("550.00")
        assert Decimal(stats_in["equity_curve"][1]["cumulative_pnl"]) == Decimal("110.00")

        # 7. Tag search & unlink & edit & delete
        by_tag = (await user_a.get("/api/v1/journal/entries", params={"tag": "swing"})).json()
        assert len(by_tag) == 2

        unlink_res = await user_a.delete(
            f"/api/v1/journal/entries/{open_entry['id']}/link-trade",
            headers=csrf_headers(user_a),
        )
        assert unlink_res.status_code == 200
        assert unlink_res.json()["source_type"] == "MANUAL"
        assert unlink_res.json()["linked_trade_id"] is None

        # 8. Strict Cross-User Isolation: User B cannot read, update, delete, or link User A's data
        assert (await user_b.get("/api/v1/journal/entries")).json() == []
        assert (await user_b.get("/api/v1/journal/tags")).json() == []
        assert (await user_b.get("/api/v1/journal/eligible-trades")).json() == []
        assert (
            await user_b.get(f"/api/v1/journal/entries/{open_entry['id']}")
        ).status_code == 404
        assert (
            await user_b.patch(
                f"/api/v1/journal/entries/{open_entry['id']}",
                json={"notes": "hijacked"},
                headers=csrf_headers(user_b),
            )
        ).status_code == 404
        assert (
            await user_b.delete(
                f"/api/v1/journal/entries/{open_entry['id']}",
                headers=csrf_headers(user_b),
            )
        ).status_code == 404
        # User B cannot create an entry linked to User A's paper trade execution!
        hijack_link = await user_b.post(
            "/api/v1/journal/entries",
            json={
                "symbol": "RELIANCE",
                "market": "IN",
                "status": "OPEN",
                "entry_date": "2026-12-20T09:30:00Z",
                "entry_price": "1250.00",
                "quantity": "5",
                "linked_trade_id": trade_id,
            },
            headers=csrf_headers(user_b),
        )
        assert hijack_link.status_code == 404

        # User A deletes own entry cleanly
        del_res = await user_a.delete(
            f"/api/v1/journal/entries/{missing_pnl_res.json()['id']}",
            headers=csrf_headers(user_a),
        )
        assert del_res.status_code == 204
