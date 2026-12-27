from __future__ import annotations

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import utc_now
from app.models.user import EmailVerificationToken, PasswordResetToken, User, UserSession
from app.services.email_service import dev_email_outbox
from tests.conftest import csrf_headers


async def test_registration_stores_hashed_secrets_and_blocks_duplicates(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    payload = {
        "email": "Alice.Investor@Example.com",
        "full_name": "Alice Investor",
        "password": "StrongPassword123",
        "default_market": "US",
        "theme": "dark",
    }

    res = await client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "alice.investor@example.com"
    assert body["user"]["is_email_verified"] is False
    assert body["user"]["preferences"]["default_market"] == "US"
    assert body["user"]["preferences"]["default_currency"] == "USD"
    assert body["user"]["preferences"]["theme"] == "dark"
    # Honest local dev email delivery notice (never pretends SMTP sent an email)
    assert body["email_sent"] is False
    assert body["email_delivery_mode"] == "local_outbox"
    assert "password_hash" not in body["user"]

    # Cookies set securely
    settings = get_settings()
    raw_session_cookie = client.cookies.get(settings.SESSION_COOKIE_NAME)
    raw_csrf_cookie = client.cookies.get(settings.CSRF_COOKIE_NAME)
    assert raw_session_cookie
    assert raw_csrf_cookie
    set_cookie_headers = res.headers.get_list("set-cookie")
    session_cookie_header = next(
        h for h in set_cookie_headers if h.startswith(f"{settings.SESSION_COOKIE_NAME}=")
    )
    assert "httponly" in session_cookie_header.lower()
    assert "samesite=lax" in session_cookie_header.lower()

    # Verify DB never stores plain-text password or raw tokens
    db_user = (
        await db_session.execute(select(User).where(User.email == "alice.investor@example.com"))
    ).scalar_one()
    assert db_user.password_hash.startswith("$argon2id$")
    assert "StrongPassword123" not in db_user.password_hash

    db_session_row = (await db_session.execute(select(UserSession))).scalar_one()
    assert db_session_row.token_hash != raw_session_cookie
    assert db_session_row.csrf_token_hash != raw_csrf_cookie

    outbox_msgs = dev_email_outbox.list_messages(recipient="alice.investor@example.com")
    assert len(outbox_msgs) == 1
    assert outbox_msgs[0].category == "email_verification"
    db_verify_token = (await db_session.execute(select(EmailVerificationToken))).scalar_one()
    assert db_verify_token.token_hash != outbox_msgs[0].token

    # Duplicate email rejected (case-insensitive)
    dup_res = await client.post(
        "/api/v1/auth/register",
        json={**payload, "email": "alice.investor@example.com"},
    )
    assert dup_res.status_code == 409


async def test_login_logout_and_invalid_credentials(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "bob@example.com",
            "full_name": "Bob Trader",
            "password": "ValidPassword123",
        },
    )

    # Logout current session
    logout_res = await client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    assert logout_res.status_code == 200

    # Protected endpoint now rejected
    me_after_logout = await client.get("/api/v1/users/me")
    assert me_after_logout.status_code == 401

    # Wrong password fails with generic 401
    wrong_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "WrongPassword999"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["detail"] == "Invalid email or password."

    # Non-existent email returns identical generic 401
    unknown_email = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword999"},
    )
    assert unknown_email.status_code == 401
    assert unknown_email.json()["detail"] == "Invalid email or password."

    # Correct credentials succeed
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "BOB@example.com", "password": "ValidPassword123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["email"] == "bob@example.com"

    me_res = await client.get("/api/v1/users/me")
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "bob@example.com"


async def test_email_verification_and_expiry(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "verifyme@example.com",
            "full_name": "Verify User",
            "password": "VerifyPassword123",
        },
    )

    initial_token = dev_email_outbox.list_messages(recipient="verifyme@example.com")[0].token

    # Expire the initial token manually in DB to test expiry handling
    token_row = (await db_session.execute(select(EmailVerificationToken))).scalar_one()
    token_row.expires_at = utc_now() - timedelta(minutes=5)
    await db_session.commit()

    expired_res = await client.post("/api/v1/auth/verify-email", json={"token": initial_token})
    assert expired_res.status_code == 400

    # Resend verification and verify with the fresh token
    resend_res = await client.post(
        "/api/v1/auth/resend-verification",
        json={},
        headers=csrf_headers(client),
    )
    assert resend_res.status_code == 200
    assert resend_res.json()["email_delivery_mode"] == "local_outbox"

    fresh_token = dev_email_outbox.list_messages(recipient="verifyme@example.com")[0].token
    assert fresh_token != initial_token

    verify_res = await client.post("/api/v1/auth/verify-email", json={"token": fresh_token})
    assert verify_res.status_code == 200
    assert verify_res.json()["user"]["is_email_verified"] is True

    # Replaying the same verification token must fail
    replay_res = await client.post("/api/v1/auth/verify-email", json={"token": fresh_token})
    assert replay_res.status_code == 400


async def test_forgot_and_reset_password_revokes_sessions_and_checks_expiry(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "resetuser@example.com",
            "full_name": "Reset User",
            "password": "InitialPassword123",
        },
    )

    # Neutral response for unknown email
    unknown_forgot = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "doesnotexist@example.com"},
    )
    assert unknown_forgot.status_code == 200

    # Request reset for existing account
    forgot_res = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "resetuser@example.com"},
    )
    assert forgot_res.status_code == 200
    assert forgot_res.json()["email_sent"] is False

    reset_msgs = [
        m
        for m in dev_email_outbox.list_messages(recipient="resetuser@example.com")
        if m.category == "password_reset"
    ]
    assert len(reset_msgs) == 1
    first_reset_token = reset_msgs[0].token

    # Force expiry to verify expired reset tokens are rejected
    token_row = (await db_session.execute(select(PasswordResetToken))).scalar_one()
    token_row.expires_at = utc_now() - timedelta(minutes=1)
    await db_session.commit()

    expired_reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": first_reset_token, "new_password": "BrandNewPassword123"},
    )
    assert expired_reset.status_code == 400

    # Request fresh token & complete password reset
    await client.post("/api/v1/auth/forgot-password", json={"email": "resetuser@example.com"})
    fresh_reset_token = [
        m
        for m in dev_email_outbox.list_messages(recipient="resetuser@example.com")
        if m.category == "password_reset"
    ][0].token

    # Save existing session cookie to verify revocation after password reset
    old_session_cookie = client.cookies.get(get_settings().SESSION_COOKIE_NAME)
    assert old_session_cookie

    reset_res = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": fresh_reset_token, "new_password": "BrandNewPassword123"},
    )
    assert reset_res.status_code == 200

    # Old session cookie must no longer authenticate
    client.cookies.set(get_settings().SESSION_COOKIE_NAME, old_session_cookie)
    assert (await client.get("/api/v1/users/me")).status_code == 401

    # Old password fails; new password succeeds
    old_pw_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "resetuser@example.com", "password": "InitialPassword123"},
    )
    assert old_pw_login.status_code == 401

    new_pw_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "resetuser@example.com", "password": "BrandNewPassword123"},
    )
    assert new_pw_login.status_code == 200


async def test_change_password_and_csrf_enforcement(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "csrfuser@example.com",
            "full_name": "CSRF User",
            "password": "PasswordOne123",
        },
    )

    # Missing CSRF header rejected
    no_csrf = await client.patch("/api/v1/users/me", json={"full_name": "Blocked"})
    assert no_csrf.status_code == 403

    # Wrong CSRF header rejected
    bad_csrf = await client.patch(
        "/api/v1/users/me",
        json={"full_name": "Blocked"},
        headers={"X-CSRF-Token": "forged-token"},
    )
    assert bad_csrf.status_code == 403

    # Disallowed Origin rejected
    bad_origin = await client.patch(
        "/api/v1/users/me",
        json={"full_name": "Blocked"},
        headers={**csrf_headers(client), "Origin": "https://evil.example.com"},
    )
    assert bad_origin.status_code == 403

    # Valid change password rotates session & succeeds
    change_res = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "PasswordOne123", "new_password": "PasswordTwo456"},
        headers=csrf_headers(client),
    )
    assert change_res.status_code == 200

    # Still authenticated with rotated session
    assert (await client.get("/api/v1/users/me")).status_code == 200


async def test_rate_limiting_blocks_excessive_login_attempts(client: AsyncClient) -> None:
    for _ in range(10):
        res = await client.post(
            "/api/v1/auth/login",
            json={"email": "ratelimit@example.com", "password": "WrongPassword123"},
        )
        assert res.status_code == 401

    blocked = await client.post(
        "/api/v1/auth/login",
        json={"email": "ratelimit@example.com", "password": "WrongPassword123"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers
