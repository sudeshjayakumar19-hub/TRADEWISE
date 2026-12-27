from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from decimal import Decimal

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_app_settings, get_db, get_paper_trading_service
from app.brokers.base import ReferencePriceSnapshot
from app.main import create_app
from app.models.market import Instrument
from app.models.trading import PaperAccountResetAudit
from app.services.paper_trading_service import PaperTradingService
from scripts.seed_sample_data import seed_sample_market_data
from tests.conftest import csrf_headers


async def _make_client(
    test_engine: AsyncEngine,
    *,
    price_override: dict[str, Decimal | None] | None = None,
) -> AsyncClient:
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

    if price_override is not None:

        async def _override_paper_service():
            async with session_factory() as session:

                async def _resolver(instrument: Instrument) -> ReferencePriceSnapshot:
                    px = price_override.get(instrument.symbol, Decimal("1000.0000"))
                    return ReferencePriceSnapshot(
                        price=px,
                        as_of=datetime(2025, 12, 19, 10, 0, tzinfo=UTC) if px else None,
                        price_source="test_deterministic_feed",
                        is_sample=True,
                    )

                yield PaperTradingService(
                    db=session,
                    app_settings=get_app_settings(),
                    reference_price_resolver=_resolver,
                )

        app.dependency_overrides[get_paper_trading_service] = _override_paper_service

    return AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:5173")


async def test_multi_currency_accounts_trades_limit_orders_ledger_and_reset(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    async with await _make_client(test_engine) as client:
        # Unauthenticated rejected
        assert (await client.get("/api/v1/paper/accounts")).status_code == 401

        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "paper_trader@example.com",
                "full_name": "Paper Trader",
                "password": "TraderPassword123",
            },
        )
        headers = csrf_headers(client)

        # Create separate India (INR) and US (USD) accounts with custom capital
        in_acc_res = await client.post(
            "/api/v1/paper/accounts",
            json={
                "market": "IN",
                "initial_capital": "500000.00",
                "simulated_fee_bps": "10",
                "simulated_flat_fee": "20",
                "simulated_slippage_bps": "5",
            },
            headers=headers,
        )
        assert in_acc_res.status_code == 201
        in_acc = in_acc_res.json()
        assert in_acc["currency"] == "INR"
        assert Decimal(in_acc["cash_balance"]) == Decimal("500000.0000")

        us_acc_res = await client.post(
            "/api/v1/paper/accounts",
            json={"market": "US", "initial_capital": "25000.00"},
            headers=headers,
        )
        assert us_acc_res.status_code == 201
        us_acc = us_acc_res.json()
        assert us_acc["currency"] == "USD"
        assert Decimal(us_acc["cash_balance"]) == Decimal("25000.0000")

        in_equities = (await client.get("/api/v1/markets/IN/instruments?asset_class=EQUITY")).json()
        in_indices = (await client.get("/api/v1/markets/IN/instruments?asset_class=INDEX")).json()
        us_equities = (await client.get("/api/v1/markets/US/instruments?asset_class=EQUITY")).json()
        reliance = next(i for i in in_equities if i["symbol"] == "RELIANCE")
        nifty = next(i for i in in_indices if i["symbol"] == "NIFTY50")
        aapl = next(i for i in us_equities if i["symbol"] == "AAPL")

        # Cross-currency order (US stock in IN account) rejected with 422
        cross_res = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json={
                "instrument_id": aapl["id"],
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": "1",
                "confirmed": True,
            },
            headers=headers,
        )
        assert cross_res.status_code == 422

        # Index instrument rejected with 422
        index_res = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json={
                "instrument_id": nifty["id"],
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": "1",
                "confirmed": True,
            },
            headers=headers,
        )
        assert index_res.status_code == 422

        # Invalid fractional quantity & unconfirmed order rejected with 422
        assert (
            await client.post(
                f"/api/v1/paper/accounts/{in_acc['id']}/orders",
                json={
                    "instrument_id": reliance["id"],
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": "1.5",
                    "confirmed": True,
                },
                headers=headers,
            )
        ).status_code == 422
        assert (
            await client.post(
                f"/api/v1/paper/accounts/{in_acc['id']}/orders",
                json={
                    "instrument_id": reliance["id"],
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": "1",
                    "confirmed": False,
                },
                headers=headers,
            )
        ).status_code == 422

        # Market BUY with idempotency key (client_order_id)
        buy_payload = {
            "instrument_id": reliance["id"],
            "side": "BUY",
            "order_type": "MARKET",
            "quantity": "10",
            "client_order_id": "idemp-buy-0001",
            "confirmed": True,
        }
        buy_res = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json=buy_payload,
            headers=headers,
        )
        assert buy_res.status_code == 201
        buy_order = buy_res.json()
        assert buy_order["status"] == "FILLED"
        assert buy_order["execution"] is not None
        assert Decimal(buy_order["execution"]["simulated_fee"]) > Decimal("0")

        # Duplicate execution prevention: re-submitting same client_order_id returns identical order
        dup_buy = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json=buy_payload,
            headers=headers,
        )
        assert dup_buy.status_code == 201
        assert dup_buy.json()["id"] == buy_order["id"]

        # Insufficient funds order -> REJECTED without affecting cash or ledger
        pf_before_reject = (
            await client.get(f"/api/v1/paper/accounts/{in_acc['id']}/portfolio")
        ).json()
        reject_buy = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json={
                "instrument_id": reliance["id"],
                "side": "BUY",
                "order_type": "MARKET",
                "quantity": "10000",
                "confirmed": True,
            },
            headers=headers,
        )
        assert reject_buy.status_code == 201
        assert reject_buy.json()["status"] == "REJECTED"
        assert "INSUFFICIENT_FUNDS" in reject_buy.json()["rejection_reason"]

        # Insufficient holdings (short selling blocked) -> REJECTED
        reject_sell = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json={
                "instrument_id": reliance["id"],
                "side": "SELL",
                "order_type": "MARKET",
                "quantity": "25",
                "confirmed": True,
            },
            headers=headers,
        )
        assert reject_sell.status_code == 201
        assert reject_sell.json()["status"] == "REJECTED"
        assert "INSUFFICIENT_HOLDINGS" in reject_sell.json()["rejection_reason"]

        pf_after_reject = (
            await client.get(f"/api/v1/paper/accounts/{in_acc['id']}/portfolio")
        ).json()
        assert pf_after_reject["cash_balance"] == pf_before_reject["cash_balance"]
        assert pf_after_reject["ledger_reconciled"] is True

        # Pending Buy Limit order reserves cash; cancelling releases reserved cash cleanly
        low_limit = (Decimal(reliance["latest_close"]) * Decimal("0.80")).quantize(Decimal("0.05"))
        limit_res = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json={
                "instrument_id": reliance["id"],
                "side": "BUY",
                "order_type": "LIMIT",
                "quantity": "5",
                "limit_price": str(low_limit),
                "confirmed": True,
            },
            headers=headers,
        )
        assert limit_res.status_code == 201
        limit_order = limit_res.json()
        assert limit_order["status"] == "PENDING"
        assert Decimal(limit_order["reserved_cash_amount"]) > Decimal("0")

        cancel_res = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders/{limit_order['id']}/cancel",
            headers=headers,
        )
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == "CANCELLED"

        acc_after_cancel = (await client.get(f"/api/v1/paper/accounts/{in_acc['id']}")).json()
        assert Decimal(acc_after_cancel["reserved_cash"]) == Decimal("0.0000")

        # Market SELL of 4 shares updates holdings, realized P&L, and ledger
        sell_res = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/orders",
            json={
                "instrument_id": reliance["id"],
                "side": "SELL",
                "order_type": "MARKET",
                "quantity": "4",
                "confirmed": True,
            },
            headers=headers,
        )
        assert sell_res.status_code == 201
        assert sell_res.json()["status"] == "FILLED"
        assert sell_res.json()["execution"]["simulated_realized_pnl"] is not None

        # Verify ledger reconciliation holds exactly
        ledger = (await client.get(f"/api/v1/paper/accounts/{in_acc['id']}/ledger")).json()
        assert ledger["ledger_reconciled"] is True
        assert Decimal(ledger["ledger_balance"]) == Decimal(ledger["cash_balance"])
        assert len(ledger["entries"]) >= 5

        # Reset requires explicit confirmation; restores capital & preserves audit + reconciliation
        bad_reset = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/reset",
            json={"confirm_reset": False},
            headers=headers,
        )
        assert bad_reset.status_code == 422

        reset_res = await client.post(
            f"/api/v1/paper/accounts/{in_acc['id']}/reset",
            json={
                "confirm_reset": True,
                "new_initial_capital": "750000.00",
                "reason": "Fresh practice run",
            },
            headers=headers,
        )
        assert reset_res.status_code == 200
        assert Decimal(reset_res.json()["account"]["cash_balance"]) == Decimal("750000.0000")
        assert reset_res.json()["audit"]["cleared_positions_count"] == 1

        # Ledger remains reconciled after reset AND audit record is persisted
        ledger_after_reset = (
            await client.get(f"/api/v1/paper/accounts/{in_acc['id']}/ledger")
        ).json()
        assert ledger_after_reset["ledger_reconciled"] is True
        assert Decimal(ledger_after_reset["ledger_balance"]) == Decimal("750000.0000")

        audits = (await db_session.execute(select(PaperAccountResetAudit))).scalars().all()
        assert len(audits) == 1
        assert audits[0].reason == "Fresh practice run"


async def test_limit_order_fill_evaluation_and_concurrent_order_safety(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    # Mutable deterministic price book to test limit fills and concurrency
    prices: dict[str, Decimal | None] = {"AAPL": Decimal("200.0000")}

    async with await _make_client(test_engine, price_override=prices) as client:
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": "concurrent@example.com",
                "full_name": "Concurrent Trader",
                "password": "ConcurrentPass123",
            },
        )
        headers = csrf_headers(client)

        acc = (
            await client.post(
                "/api/v1/paper/accounts",
                json={
                    "market": "US",
                    "initial_capital": "1000.00",
                    "simulated_fee_bps": "0",
                    "simulated_flat_fee": "0",
                    "simulated_slippage_bps": "0",
                },
                headers=headers,
            )
        ).json()

        us_stocks = (await client.get("/api/v1/markets/US/instruments?asset_class=EQUITY")).json()
        aapl = next(s for s in us_stocks if s["symbol"] == "AAPL")

        # Place Buy Limit @ 190 while ref=200 -> PENDING
        lim = (
            await client.post(
                f"/api/v1/paper/accounts/{acc['id']}/orders",
                json={
                    "instrument_id": aapl["id"],
                    "side": "BUY",
                    "order_type": "LIMIT",
                    "quantity": "2",
                    "limit_price": "190.00",
                    "confirmed": True,
                },
                headers=headers,
            )
        ).json()
        assert lim["status"] == "PENDING"

        # Drop reference price to 185 -> evaluate fills at 185 (<= 190) and releases excess reserve
        prices["AAPL"] = Decimal("185.0000")
        eval_res = (
            await client.post(
                f"/api/v1/paper/accounts/{acc['id']}/orders/evaluate",
                headers=headers,
            )
        ).json()
        assert eval_res["filled_count"] == 1
        assert Decimal(eval_res["filled_orders"][0]["executed_price"]) == Decimal("185.0000")

        # Remaining cash is 630. Fire 4 concurrent Market BUY orders of 2 shares ($370 each).
        # Only 1 can succeed ($370 <= $630); 3 must be REJECTED so cash never goes negative.
        results = await asyncio.gather(
            *[
                client.post(
                    f"/api/v1/paper/accounts/{acc['id']}/orders",
                    json={
                        "instrument_id": aapl["id"],
                        "side": "BUY",
                        "order_type": "MARKET",
                        "quantity": "2",
                        "confirmed": True,
                    },
                    headers=headers,
                )
                for _ in range(4)
            ]
        )
        statuses = [r.json()["status"] for r in results]
        assert statuses.count("FILLED") == 1
        assert statuses.count("REJECTED") == 3

        pf = (await client.get(f"/api/v1/paper/accounts/{acc['id']}/portfolio")).json()
        assert Decimal(pf["cash_balance"]) == Decimal("260.0000")
        assert Decimal(pf["cash_balance"]) >= Decimal("0")
        assert pf["ledger_reconciled"] is True


async def test_cross_user_paper_account_isolation(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    async with (
        await _make_client(test_engine) as client_a,
        await _make_client(test_engine) as client_b,
    ):
        await client_a.post(
            "/api/v1/auth/register",
            json={
                "email": "iso_a@example.com",
                "full_name": "Iso A",
                "password": "PasswordAlpha123",
            },
        )
        await client_b.post(
            "/api/v1/auth/register",
            json={
                "email": "iso_b@example.com",
                "full_name": "Iso B",
                "password": "PasswordBeta123",
            },
        )

        acc_a = (
            await client_a.post(
                "/api/v1/paper/accounts",
                json={"market": "IN", "initial_capital": "200000.00"},
                headers=csrf_headers(client_a),
            )
        ).json()

        in_stocks = (await client_a.get("/api/v1/markets/IN/instruments?asset_class=EQUITY")).json()
        reliance = next(s for s in in_stocks if s["symbol"] == "RELIANCE")

        # User B cannot read, trade, config, view ledger, or reset User A's account -> 404
        headers_b = csrf_headers(client_b)
        assert (await client_b.get("/api/v1/paper/accounts")).json() == []
        assert (await client_b.get(f"/api/v1/paper/accounts/{acc_a['id']}")).status_code == 404
        assert (
            await client_b.get(f"/api/v1/paper/accounts/{acc_a['id']}/portfolio")
        ).status_code == 404
        assert (
            await client_b.get(f"/api/v1/paper/accounts/{acc_a['id']}/ledger")
        ).status_code == 404
        assert (
            await client_b.post(
                f"/api/v1/paper/accounts/{acc_a['id']}/orders",
                json={
                    "instrument_id": reliance["id"],
                    "side": "BUY",
                    "order_type": "MARKET",
                    "quantity": "1",
                    "confirmed": True,
                },
                headers=headers_b,
            )
        ).status_code == 404
        assert (
            await client_b.post(
                f"/api/v1/paper/accounts/{acc_a['id']}/reset",
                json={"confirm_reset": True},
                headers=headers_b,
            )
        ).status_code == 404
