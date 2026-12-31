from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.api.deps import get_app_settings, get_db
from app.core.config import Settings
from app.main import create_app
from app.services.alerts_service import AlertsAndNotificationsService
from scripts.seed_sample_data import seed_sample_market_data
from tests.conftest import csrf_headers


async def _make_client(
    test_engine: AsyncEngine,
    *,
    owner_email: str | None = "owner@example.com",
) -> AsyncClient:
    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    app = create_app()
    custom_settings = Settings(
        DATA_LICENSE_MODE="sample",
        PERSONAL_DATA_OWNER_EMAIL=owner_email,
    )

    async def _override_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_app_settings] = lambda: custom_settings
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")


async def _auth_user(client: AsyncClient, email: str, name: str) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200, login.text


@pytest.mark.asyncio
async def test_smart_alerts_lifecycle_cooldown_quiet_hours_and_user_isolation(
    test_engine: AsyncEngine,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    async with (
        await _make_client(test_engine) as user_a,
        await _make_client(test_engine) as user_b,
    ):
        await _auth_user(user_a, "alerts-a@example.com", "Alerts A")
        await _auth_user(user_b, "alerts-b@example.com", "Alerts B")

        # Non-owner cannot create PROVIDER_TOKEN_EXPIRY rule
        deny_tok = await user_a.post(
            "/api/v1/alerts",
            headers=csrf_headers(user_a),
            json={"market": "IN", "rule_type": "PROVIDER_TOKEN_EXPIRY"},
        )
        assert deny_tok.status_code == 403

        # User A creates price alert guaranteed to trigger (RELIANCE > INR 100)
        created = await user_a.post(
            "/api/v1/alerts",
            headers=csrf_headers(user_a),
            json={
                "market": "IN",
                "symbol": "RELIANCE",
                "rule_type": "PRICE_ABOVE",
                "threshold_value": "100",
                "cooldown_minutes": 120,
                "notes": "Breakout monitor",
            },
        )
        assert created.status_code == 201, created.text
        rule_id = created.json()["id"]

        # Evaluate triggers notification
        eval1 = await user_a.post("/api/v1/alerts/evaluate", headers=csrf_headers(user_a))
        assert eval1.status_code == 200, eval1.text
        e1 = eval1.json()
        assert e1["rules_evaluated"] == 1
        assert e1["triggered_count"] == 1
        notif_id = e1["created_notifications"][0]["id"]

        # Second evaluation immediately suppressed by cooldown
        eval2 = await user_a.post("/api/v1/alerts/evaluate", headers=csrf_headers(user_a))
        assert eval2.status_code == 200
        assert eval2.json()["triggered_count"] == 0
        assert eval2.json()["suppressed_cooldown_or_quiet_count"] == 1

        # Notification inbox shows 1 unread for User A, 0 for User B
        inbox_a = await user_a.get("/api/v1/notifications")
        assert inbox_a.status_code == 200
        assert inbox_a.json()["unread_count"] == 1

        inbox_b = await user_b.get("/api/v1/notifications")
        assert inbox_b.status_code == 200
        assert inbox_b.json()["unread_count"] == 0

        # Cross-user isolation: User B cannot update/delete User A's rule or mark A's notif read
        assert (
            await user_b.patch(
                f"/api/v1/alerts/{rule_id}",
                headers=csrf_headers(user_b),
                json={"is_active": False},
            )
        ).status_code == 404
        assert (
            await user_b.delete(f"/api/v1/alerts/{rule_id}", headers=csrf_headers(user_b))
        ).status_code == 404
        assert (
            await user_b.post(
                f"/api/v1/notifications/{notif_id}/read",
                headers=csrf_headers(user_b),
            )
        ).status_code == 404

        # User A marks notification read and updates quiet hours + push subscription
        rd = await user_a.post(
            f"/api/v1/notifications/{notif_id}/read",
            headers=csrf_headers(user_a),
        )
        assert rd.status_code == 200
        assert rd.json()["is_read"] is True

        prefs = await user_a.patch(
            "/api/v1/notifications/preferences",
            headers=csrf_headers(user_a),
            json={
                "quiet_hours_enabled": True,
                "quiet_start_hour_utc": 0,
                "quiet_end_hour_utc": 23,
                "max_notifications_per_hour": 10,
            },
        )
        assert prefs.status_code == 200
        assert prefs.json()["quiet_hours_enabled"] is True

        # Push subscription encrypts auth secret & increments subscription count
        sub = await user_a.post(
            "/api/v1/push/subscribe",
            headers=csrf_headers(user_a),
            json={
                "endpoint": "https://push.example.org/sub/abc123456789",
                "p256dh_key": "BNcRdreALRFXTkOOUHK1EtK2wtaz5Ry4YfYCA_0QTpQ",
                "auth_secret": "tBHItJI5svbpez7KI4CCXg",
            },
        )
        assert sub.status_code == 200
        assert sub.json()["push_subscriptions_count"] == 1


@pytest.mark.asyncio
async def test_quiet_hours_suppresses_evaluation(db_session: AsyncSession) -> None:
    await seed_sample_market_data(db_session)
    from app.models.user import User
    from app.schemas.alerts import CreateAlertRuleRequest, UpdateNotificationPreferenceRequest

    user = User(
        email="quiet-test@example.com",
        password_hash="not-used",
        full_name="Quiet User",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    svc = AlertsAndNotificationsService(db=db_session, app_settings=Settings())
    await svc.create_rule(
        user_id=user.id,
        acting_user_email=user.email,
        payload=CreateAlertRuleRequest(
            market="IN",
            symbol="RELIANCE",
            rule_type="PRICE_ABOVE",
            threshold_value="10",
        ),
    )
    await svc.update_preferences(
        user_id=user.id,
        payload=UpdateNotificationPreferenceRequest(
            quiet_hours_enabled=True,
            quiet_start_hour_utc=22,
            quiet_end_hour_utc=6,
        ),
    )
    res = await svc.evaluate_alerts_for_user(
        user_id=user.id,
        acting_user_email=user.email,
        now_utc=datetime(2026, 1, 10, 23, 30, tzinfo=UTC),
    )
    assert res.triggered_count == 0
    assert res.suppressed_cooldown_or_quiet_count == 1
