"""Pydantic v2 request and response schemas."""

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
from app.schemas.health import HealthResponse, ReadinessResponse
from app.schemas.user import (
    UpdatePreferencesRequest,
    UpdateProfileRequest,
    UserPreferencesResponse,
    UserResponse,
)

__all__ = [
    "AuthResponse",
    "ChangePasswordRequest",
    "DevOutboxMessageResponse",
    "EmailActionResponse",
    "ForgotPasswordRequest",
    "HealthResponse",
    "LoginRequest",
    "MessageResponse",
    "ReadinessResponse",
    "RegisterRequest",
    "ResendVerificationRequest",
    "ResetPasswordRequest",
    "SessionResponse",
    "UpdatePreferencesRequest",
    "UpdateProfileRequest",
    "UserPreferencesResponse",
    "UserResponse",
    "VerifyEmailRequest",
]
