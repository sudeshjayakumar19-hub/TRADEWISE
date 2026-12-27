from __future__ import annotations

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


async def test_watchlists_require_authentication(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/watchlists")).status_code == 401
    assert (
        await client.post("/api/v1/watchlists", json={"name": "Anon", "market": "IN"})
    ).status_code == 401


async def test_watchlist_crud_market_separation_and_cross_user_isolation(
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
                "email": "watch_a@example.com",
                "full_name": "Watchlist A",
                "password": "PasswordAlpha123",
            },
        )
        await client_b.post(
            "/api/v1/auth/register",
            json={
                "email": "watch_b@example.com",
                "full_name": "Watchlist B",
                "password": "PasswordBeta123",
            },
        )

        in_stocks = (await client_a.get("/api/v1/markets/IN/instruments?asset_class=EQUITY")).json()
        us_stocks = (await client_a.get("/api/v1/markets/US/instruments?asset_class=EQUITY")).json()
        reliance = next(s for s in in_stocks if s["symbol"] == "RELIANCE")
        aapl = next(s for s in us_stocks if s["symbol"] == "AAPL")

        # User A creates separate India (INR) and US (USD) watchlists
        wl_in_res = await client_a.post(
            "/api/v1/watchlists",
            json={"name": "India Large Caps", "market": "IN"},
            headers=csrf_headers(client_a),
        )
        assert wl_in_res.status_code == 201
        wl_in = wl_in_res.json()
        assert wl_in["market"] == "IN"
        assert wl_in["currency"] == "INR"

        wl_us_res = await client_a.post(
            "/api/v1/watchlists",
            json={"name": "US Tech", "market": "US"},
            headers=csrf_headers(client_a),
        )
        assert wl_us_res.status_code == 201
        wl_us = wl_us_res.json()
        assert wl_us["market"] == "US"
        assert wl_us["currency"] == "USD"

        # Add India stock to India watchlist succeeds
        add_in = await client_a.post(
            f"/api/v1/watchlists/{wl_in['id']}/items",
            json={"instrument_id": reliance["id"]},
            headers=csrf_headers(client_a),
        )
        assert add_in.status_code == 201
        assert len(add_in.json()["items"]) == 1
        assert add_in.json()["items"][0]["instrument"]["symbol"] == "RELIANCE"
        assert add_in.json()["items"][0]["instrument"]["provenance"]["is_sample"] is True

        # Duplicate item rejected with 409
        dup_item = await client_a.post(
            f"/api/v1/watchlists/{wl_in['id']}/items",
            json={"instrument_id": reliance["id"]},
            headers=csrf_headers(client_a),
        )
        assert dup_item.status_code == 409

        # Cross-market addition (US stock into IN watchlist) rejected with 422
        cross_market = await client_a.post(
            f"/api/v1/watchlists/{wl_in['id']}/items",
            json={"instrument_id": aapl["id"]},
            headers=csrf_headers(client_a),
        )
        assert cross_market.status_code == 422

        # Rename watchlist
        rename_res = await client_a.patch(
            f"/api/v1/watchlists/{wl_in['id']}",
            json={"name": "NSE Core"},
            headers=csrf_headers(client_a),
        )
        assert rename_res.status_code == 200
        assert rename_res.json()["name"] == "NSE Core"

        # Cross-user isolation: User B sees zero watchlists and gets 404 on User A's watchlist ID
        assert (await client_b.get("/api/v1/watchlists")).json() == []
        assert (
            await client_b.patch(
                f"/api/v1/watchlists/{wl_in['id']}",
                json={"name": "Hacked"},
                headers=csrf_headers(client_b),
            )
        ).status_code == 404
        assert (
            await client_b.post(
                f"/api/v1/watchlists/{wl_in['id']}/items",
                json={"instrument_id": reliance["id"]},
                headers=csrf_headers(client_b),
            )
        ).status_code == 404
        assert (
            await client_b.delete(
                f"/api/v1/watchlists/{wl_in['id']}/items/{reliance['id']}",
                headers=csrf_headers(client_b),
            )
        ).status_code == 404
        assert (
            await client_b.delete(
                f"/api/v1/watchlists/{wl_in['id']}",
                headers=csrf_headers(client_b),
            )
        ).status_code == 404

        # User A removes item and deletes watchlist cleanly
        rem_res = await client_a.delete(
            f"/api/v1/watchlists/{wl_in['id']}/items/{reliance['id']}",
            headers=csrf_headers(client_a),
        )
        assert rem_res.status_code == 200
        assert rem_res.json()["items"] == []

        del_res = await client_a.delete(
            f"/api/v1/watchlists/{wl_in['id']}",
            headers=csrf_headers(client_a),
        )
        assert del_res.status_code == 200
        remaining_in = (await client_a.get("/api/v1/watchlists?market=IN")).json()
        assert remaining_in == []
        remaining_us = (await client_a.get("/api/v1/watchlists?market=US")).json()
        assert len(remaining_us) == 1
