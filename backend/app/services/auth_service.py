from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.core.security import (
    generate_opaque_token,
    hash_password,
    hash_token,
    needs_password_rehash,
    normalize_email,
    utc_now,
    verify_dummy_password,
    verify_password,
)
from app.models.user import User, UserSession
from app.repositories.auth_repo import AuthRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.services.email_service import EmailDeliveryResult, EmailService


@dataclass(frozen=True, slots=True)
class SessionCredentials:
    session: UserSession
    raw_session_token: str
    raw_csrf_token: str


@dataclass(frozen=True, slots=True)
class RegisterOutcome:
    user: User
    credentials: SessionCredentials
    email_result: EmailDeliveryResult


@dataclass(frozen=True, slots=True)
class LoginOutcome:
    user: User
    credentials: SessionCredentials


class AuthService:
    """Core authentication lifecycle, session management, and token workflows."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        email_service: EmailService,
    ) -> None:
        self._db = db
        self._settings = app_settings
        self._email_service = email_service
        self._users = UserRepository(db)
        self._auth = AuthRepository(db)

    async def register(
        self,
        payload: RegisterRequest,
        *,
        user_agent: str | None,
        ip_address: str | None,
    ) -> RegisterOutcome:
        normalized_email = normalize_email(str(payload.email))
        existing = await self._users.get_by_email(normalized_email)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            )

        market_def = MARKET_REGISTRY[MarketCode(payload.default_market)]
        password_hash = hash_password(payload.password)

        try:
            user = await self._users.create_user_with_preferences(
                email=normalized_email,
                full_name=payload.full_name,
                password_hash=password_hash,
                default_market=market_def.code.value,
                default_currency=market_def.currency.value,
                theme=payload.theme,
            )

            now = utc_now()
            raw_verification_token = generate_opaque_token(32)
            await self._auth.create_verification_token(
                user_id=user.id,
                token_hash=hash_token(raw_verification_token),
                expires_at=now + timedelta(hours=self._settings.EMAIL_VERIFICATION_TTL_HOURS),
            )

            credentials = await self._issue_session(
                user_id=user.id,
                user_agent=user_agent,
                ip_address=ip_address,
            )
            await self._db.commit()
        except IntegrityError as exc:
            await self._db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            ) from exc

        await self._db.refresh(user)
        email_result = await self._email_service.send_verification_email(
            recipient=user.email,
            full_name=user.full_name,
            raw_token=raw_verification_token,
        )
        return RegisterOutcome(user=user, credentials=credentials, email_result=email_result)

    async def login(
        self,
        payload: LoginRequest,
        *,
        user_agent: str | None,
        ip_address: str | None,
    ) -> LoginOutcome:
        normalized_email = normalize_email(str(payload.email))
        user = await self._users.get_by_email(normalized_email)

        if user is None:
            verify_dummy_password(payload.password)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        if not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is inactive.",
            )

        if needs_password_rehash(user.password_hash):
            await self._users.update_password_hash(user, hash_password(payload.password))

        credentials = await self._issue_session(
            user_id=user.id,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        await self._db.commit()
        await self._db.refresh(user)
        return LoginOutcome(user=user, credentials=credentials)

    async def logout(self, *, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        await self._auth.revoke_session_for_user(
            session_id=session_id,
            user_id=user_id,
            revoked_at=utc_now(),
        )
        await self._db.commit()

    async def logout_all(self, *, user_id: uuid.UUID) -> int:
        revoked_count = await self._auth.revoke_all_sessions_for_user(
            user_id=user_id,
            revoked_at=utc_now(),
        )
        await self._db.commit()
        return revoked_count

    async def list_sessions(self, *, user_id: uuid.UUID) -> list[UserSession]:
        return await self._auth.list_active_sessions_for_user(user_id, now=utc_now())

    async def revoke_session(self, *, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        """Revoke a specific session belonging strictly to user_id; 404 otherwise."""
        revoked = await self._auth.revoke_session_for_user(
            session_id=session_id,
            user_id=user_id,
            revoked_at=utc_now(),
        )
        if not revoked:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found.",
            )
        await self._db.commit()

    async def verify_email(self, payload: VerifyEmailRequest) -> User:
        now = utc_now()
        token_record = await self._auth.get_verification_token_by_hash(hash_token(payload.token))
        if (
            token_record is None
            or token_record.consumed_at is not None
            or token_record.expires_at <= now
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification token is invalid or has expired.",
            )

        user = await self._users.get_by_id(token_record.user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification token is invalid or has expired.",
            )

        token_record.consumed_at = now
        await self._auth.invalidate_active_verification_tokens(user_id=user.id, now=now)
        await self._users.mark_email_verified(user, verified_at=now)
        await self._db.commit()
        await self._db.refresh(user)
        return user

    async def resend_verification(
        self,
        *,
        authenticated_user: User | None,
        email: str | None,
    ) -> EmailDeliveryResult:
        target_user: User | None = authenticated_user
        if target_user is None and email:
            target_user = await self._users.get_by_email(normalize_email(email))

        if target_user is None or not target_user.is_active or target_user.is_email_verified:
            return EmailDeliveryResult(
                email_sent=False,
                delivery_mode=self._settings.EMAIL_MODE,
                notice=(
                    "If an eligible unverified account exists, verification instructions "
                    "were processed according to the server email configuration."
                ),
            )

        now = utc_now()
        await self._auth.invalidate_active_verification_tokens(user_id=target_user.id, now=now)
        raw_token = generate_opaque_token(32)
        await self._auth.create_verification_token(
            user_id=target_user.id,
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(hours=self._settings.EMAIL_VERIFICATION_TTL_HOURS),
        )
        await self._db.commit()

        return await self._email_service.send_verification_email(
            recipient=target_user.email,
            full_name=target_user.full_name,
            raw_token=raw_token,
        )

    async def forgot_password(self, payload: ForgotPasswordRequest) -> EmailDeliveryResult:
        normalized_email = normalize_email(str(payload.email))
        user = await self._users.get_by_email(normalized_email)

        if user is None or not user.is_active:
            # Neutral response avoids disclosing whether an account exists.
            return EmailDeliveryResult(
                email_sent=False,
                delivery_mode=self._settings.EMAIL_MODE,
                notice=(
                    "If an active account matches that email, password reset instructions "
                    "were processed according to the server email configuration."
                ),
            )

        now = utc_now()
        await self._auth.invalidate_active_password_reset_tokens(user_id=user.id, now=now)
        raw_token = generate_opaque_token(32)
        await self._auth.create_password_reset_token(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(minutes=self._settings.PASSWORD_RESET_TTL_MINUTES),
        )
        await self._db.commit()

        return await self._email_service.send_password_reset_email(
            recipient=user.email,
            full_name=user.full_name,
            raw_token=raw_token,
        )

    async def reset_password(self, payload: ResetPasswordRequest) -> None:
        now = utc_now()
        token_record = await self._auth.get_password_reset_token_by_hash(hash_token(payload.token))
        if (
            token_record is None
            or token_record.consumed_at is not None
            or token_record.expires_at <= now
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password reset token is invalid or has expired.",
            )

        user = await self._users.get_by_id(token_record.user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password reset token is invalid or has expired.",
            )

        token_record.consumed_at = now
        await self._auth.invalidate_active_password_reset_tokens(user_id=user.id, now=now)
        await self._users.update_password_hash(user, hash_password(payload.new_password))
        # Immediately revoke all active sessions after password reset.
        await self._auth.revoke_all_sessions_for_user(user_id=user.id, revoked_at=now)
        await self._db.commit()

    async def change_password(
        self,
        *,
        user: User,
        payload: ChangePasswordRequest,
        user_agent: str | None,
        ip_address: str | None,
    ) -> SessionCredentials:
        if not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )

        if verify_password(payload.new_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New password must be different from your current password.",
            )

        now = utc_now()
        await self._users.update_password_hash(user, hash_password(payload.new_password))
        # Revoke all existing sessions and issue a fresh rotated session for the current user.
        await self._auth.revoke_all_sessions_for_user(user_id=user.id, revoked_at=now)
        credentials = await self._issue_session(
            user_id=user.id,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        await self._db.commit()
        return credentials

    async def _issue_session(
        self,
        *,
        user_id: uuid.UUID,
        user_agent: str | None,
        ip_address: str | None,
    ) -> SessionCredentials:
        now = utc_now()
        raw_session_token = generate_opaque_token(32)
        raw_csrf_token = generate_opaque_token(32)
        session_obj = await self._auth.create_session(
            user_id=user_id,
            token_hash=hash_token(raw_session_token),
            csrf_token_hash=hash_token(raw_csrf_token),
            expires_at=now + timedelta(days=self._settings.SESSION_TTL_DAYS),
            now=now,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        return SessionCredentials(
            session=session_obj,
            raw_session_token=raw_session_token,
            raw_csrf_token=raw_csrf_token,
        )
