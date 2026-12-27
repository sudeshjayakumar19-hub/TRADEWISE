from __future__ import annotations

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_db
from app.main import create_app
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


async def test_protected_endpoints_reject_unauthenticated_requests(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/users/me")).status_code == 401
    assert (await client.patch("/api/v1/users/me", json={"full_name": "Anon"})).status_code == 401
    assert (await client.get("/api/v1/users/me/preferences")).status_code == 401
    assert (await client.get("/api/v1/auth/sessions")).status_code == 401
    assert (await client.post("/api/v1/auth/logout")).status_code == 401


async def test_cross_user_session_revocation_and_profile_isolation(
    test_engine: AsyncEngine,
) -> None:
    async with (
        await _make_client(test_engine) as client_a,
        await _make_client(test_engine) as client_b,
    ):
        reg_a = await client_a.post(
            "/api/v1/auth/register",
            json={
                "email": "usera@example.com",
                "full_name": "User Alpha",
                "password": "AlphaPassword123",
                "default_market": "IN",
            },
        )
        assert reg_a.status_code == 201
        user_a_id = reg_a.json()["user"]["id"]

        reg_b = await client_b.post(
            "/api/v1/auth/register",
            json={
                "email": "userb@example.com",
                "full_name": "User Beta",
                "password": "BetaPassword123",
                "default_market": "US",
            },
        )
        assert reg_b.status_code == 201
        user_b_id = reg_b.json()["user"]["id"]
        assert user_a_id != user_b_id

        # Each user sees ONLY their own active sessions
        sessions_a = (await client_a.get("/api/v1/auth/sessions")).json()
        sessions_b = (await client_b.get("/api/v1/auth/sessions")).json()
        assert len(sessions_a) == 1
        assert len(sessions_b) == 1
        session_b_id = sessions_b[0]["id"]
        assert sessions_a[0]["id"] != session_b_id

        # User A attempts to revoke User B's session -> 404 (no info leak)
        cross_revoke = await client_a.delete(
            f"/api/v1/auth/sessions/{session_b_id}",
            headers=csrf_headers(client_a),
        )
        assert cross_revoke.status_code == 404
        assert cross_revoke.json()["detail"] == "Session not found."

        # User B's session must remain active
        me_b = await client_b.get("/api/v1/users/me")
        assert me_b.status_code == 200
        assert me_b.json()["id"] == user_b_id

        # Mass-assignment / user_id spoofing rejected with 422
        spoof_res = await client_a.patch(
            "/api/v1/users/me",
            json={"full_name": "Hijacked", "user_id": user_b_id},
            headers=csrf_headers(client_a),
        )
        assert spoof_res.status_code == 422

        # User A updates own preferences -> only User A changes; User B stays intact
        pref_update = await client_a.patch(
            "/api/v1/users/me/preferences",
            json={"theme": "dark", "default_market": "US"},
            headers=csrf_headers(client_a),
        )
        assert pref_update.status_code == 200
        assert pref_update.json()["default_market"] == "US"
        assert pref_update.json()["default_currency"] == "USD"

        # User A can revoke own session and is immediately locked out
        own_revoke = await client_a.delete(
            f"/api/v1/auth/sessions/{sessions_a[0]['id']}",
            headers=csrf_headers(client_a),
        )
        assert own_revoke.status_code == 200
        assert (await client_a.get("/api/v1/users/me")).status_code == 401

        # User B remains completely unaffected
        me_b_after = await client_b.get("/api/v1/users/me")
        assert me_b_after.status_code == 200
        assert me_b_after.json()["full_name"] == "User Beta"
