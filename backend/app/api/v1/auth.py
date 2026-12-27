from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.api.deps import (
    AuthContext,
    get_app_settings,
    get_auth_service,
    get_current_auth,
    get_optional_auth_context,
    require_csrf,
)
from app.core.config import Settings
from app.core.rate_limit import extract_client_ip, rate_limit_dependency
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    DevOutboxMessageResponse,
    EmailActionResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionResponse,
    VerifyEmailRequest,
)
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService, SessionCredentials
from app.services.email_service import dev_email_outbox

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_session_cookies(
    response: Response,
    credentials: SessionCredentials,
    app_settings: Settings,
) -> None:
    max_age = app_settings.SESSION_TTL_DAYS * 86400
    response.set_cookie(
        key=app_settings.SESSION_COOKIE_NAME,
        value=credentials.raw_session_token,
        max_age=max_age,
        httponly=True,
        secure=app_settings.COOKIE_SECURE,
        samesite=app_settings.COOKIE_SAMESITE,
        path="/",
    )
    response.set_cookie(
        key=app_settings.CSRF_COOKIE_NAME,
        value=credentials.raw_csrf_token,
        max_age=max_age,
        httponly=False,
        secure=app_settings.COOKIE_SECURE,
        samesite=app_settings.COOKIE_SAMESITE,
        path="/",
    )


def _clear_session_cookies(response: Response, app_settings: Settings) -> None:
    response.delete_cookie(
        key=app_settings.SESSION_COOKIE_NAME,
        path="/",
        secure=app_settings.COOKIE_SECURE,
        samesite=app_settings.COOKIE_SAMESITE,
        httponly=True,
    )
    response.delete_cookie(
        key=app_settings.CSRF_COOKIE_NAME,
        path="/",
        secure=app_settings.COOKIE_SECURE,
        samesite=app_settings.COOKIE_SAMESITE,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(rate_limit_dependency("auth_register", max_requests=10, window_seconds=60))
    ],
    summary="Register a new user account",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthResponse:
    outcome = await auth_service.register(
        payload,
        user_agent=request.headers.get("user-agent"),
        ip_address=extract_client_ip(request),
    )
    _set_session_cookies(response, outcome.credentials, app_settings)
    return AuthResponse(
        user=UserResponse.model_validate(outcome.user),
        message="Account created. Please verify your email address.",
        email_sent=outcome.email_result.email_sent,
        email_delivery_mode=outcome.email_result.delivery_mode,
        delivery_notice=outcome.email_result.notice,
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(rate_limit_dependency("auth_login", max_requests=10, window_seconds=60))],
    summary="Authenticate user and establish an HttpOnly session cookie",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> AuthResponse:
    outcome = await auth_service.login(
        payload,
        user_agent=request.headers.get("user-agent"),
        ip_address=extract_client_ip(request),
    )
    _set_session_cookies(response, outcome.credentials, app_settings)
    return AuthResponse(
        user=UserResponse.model_validate(outcome.user),
        message="Signed in successfully.",
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke current session and clear cookies",
)
async def logout(
    response: Response,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> MessageResponse:
    await auth_service.logout(
        user_id=auth_context.user.id,
        session_id=auth_context.session.id,
    )
    _clear_session_cookies(response, app_settings)
    return MessageResponse(message="Signed out successfully.")


@router.post(
    "/logout-all",
    response_model=MessageResponse,
    summary="Revoke all active sessions for the authenticated user",
)
async def logout_all(
    response: Response,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> MessageResponse:
    revoked_count = await auth_service.logout_all(user_id=auth_context.user.id)
    _clear_session_cookies(response, app_settings)
    return MessageResponse(message=f"Signed out of {revoked_count} active session(s).")


@router.post(
    "/verify-email",
    response_model=AuthResponse,
    dependencies=[
        Depends(rate_limit_dependency("auth_verify", max_requests=15, window_seconds=60))
    ],
    summary="Verify email address using a single-use token",
)
async def verify_email(
    payload: VerifyEmailRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> AuthResponse:
    user = await auth_service.verify_email(payload)
    return AuthResponse(
        user=UserResponse.model_validate(user),
        message="Email address verified successfully.",
    )


@router.post(
    "/resend-verification",
    response_model=EmailActionResponse,
    dependencies=[
        Depends(rate_limit_dependency("auth_resend_verify", max_requests=5, window_seconds=60))
    ],
    summary="Issue a fresh email verification token",
)
async def resend_verification(
    request: Request,
    optional_auth: Annotated[AuthContext | None, Depends(get_optional_auth_context)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
    payload: ResendVerificationRequest | None = None,
) -> EmailActionResponse:
    # If authenticated via cookie, require valid CSRF token before mutating user tokens.
    if optional_auth is not None:
        await require_csrf(request, optional_auth, app_settings)

    email = str(payload.email) if payload and payload.email else None
    result = await auth_service.resend_verification(
        authenticated_user=optional_auth.user if optional_auth else None,
        email=email,
    )
    return EmailActionResponse(
        message="Verification request processed.",
        email_sent=result.email_sent,
        email_delivery_mode=result.delivery_mode,
        delivery_notice=result.notice,
    )


@router.post(
    "/forgot-password",
    response_model=EmailActionResponse,
    dependencies=[Depends(rate_limit_dependency("auth_forgot", max_requests=5, window_seconds=60))],
    summary="Initiate password reset workflow (enumeration-safe)",
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> EmailActionResponse:
    result = await auth_service.forgot_password(payload)
    return EmailActionResponse(
        message="Password reset request processed.",
        email_sent=result.email_sent,
        email_delivery_mode=result.delivery_mode,
        delivery_notice=result.notice,
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_dependency("auth_reset", max_requests=10, window_seconds=60))],
    summary="Reset password with a single-use token and revoke all existing sessions",
)
async def reset_password(
    payload: ResetPasswordRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> MessageResponse:
    await auth_service.reset_password(payload)
    _clear_session_cookies(response, app_settings)
    return MessageResponse(
        message="Password reset successfully. Please sign in with your new password."
    )


@router.post(
    "/change-password",
    response_model=MessageResponse,
    dependencies=[
        Depends(rate_limit_dependency("auth_change_password", max_requests=5, window_seconds=60))
    ],
    summary="Change password for the authenticated user and rotate session cookies",
)
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> MessageResponse:
    new_credentials = await auth_service.change_password(
        user=auth_context.user,
        payload=payload,
        user_agent=request.headers.get("user-agent"),
        ip_address=extract_client_ip(request),
    )
    _set_session_cookies(response, new_credentials, app_settings)
    return MessageResponse(
        message="Password updated successfully. Other active sessions have been revoked."
    )


@router.get(
    "/sessions",
    response_model=list[SessionResponse],
    summary="List active sessions for the authenticated user",
)
async def list_sessions(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> list[SessionResponse]:
    sessions = await auth_service.list_sessions(user_id=auth_context.user.id)
    return [
        SessionResponse(
            id=item.id,
            user_agent=item.user_agent,
            ip_address=item.ip_address,
            created_at=item.created_at,
            last_seen_at=item.last_seen_at,
            expires_at=item.expires_at,
            is_current=item.id == auth_context.session.id,
        )
        for item in sessions
    ]


@router.delete(
    "/sessions/{session_id}",
    response_model=MessageResponse,
    summary="Revoke a specific active session owned by the authenticated user",
)
async def revoke_session(
    session_id: uuid.UUID,
    response: Response,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    app_settings: Annotated[Settings, Depends(get_app_settings)],
) -> MessageResponse:
    await auth_service.revoke_session(user_id=auth_context.user.id, session_id=session_id)
    if session_id == auth_context.session.id:
        _clear_session_cookies(response, app_settings)
    return MessageResponse(message="Session revoked successfully.")


@router.get(
    "/dev-outbox",
    response_model=list[DevOutboxMessageResponse],
    summary="Local development email outbox inspection (disabled outside development/test)",
)
async def get_dev_outbox(
    app_settings: Annotated[Settings, Depends(get_app_settings)],
    recipient: str | None = Query(default=None),
) -> list[DevOutboxMessageResponse]:
    if not app_settings.dev_outbox_enabled:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not found.",
        )
    messages = dev_email_outbox.list_messages(recipient=recipient)
    return [
        DevOutboxMessageResponse(
            id=m.id,
            recipient=m.recipient,
            subject=m.subject,
            category=m.category,
            action_url=m.action_url,
            token=m.token,
            created_at=m.created_at,
        )
        for m in messages
    ]
