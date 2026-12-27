from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import EmailVerificationToken, PasswordResetToken, UserSession


class AuthRepository:
    """Data access layer for UserSession, EmailVerificationToken, and PasswordResetToken."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # --- Sessions ---

    async def create_session(
        self,
        *,
        user_id: uuid.UUID,
        token_hash: str,
        csrf_token_hash: str,
        expires_at: datetime,
        now: datetime,
        user_agent: str | None = None,
        ip_address: str | None = None,
    ) -> UserSession:
        session_obj = UserSession(
            user_id=user_id,
            token_hash=token_hash,
            csrf_token_hash=csrf_token_hash,
            user_agent=user_agent[:512] if user_agent else None,
            ip_address=ip_address[:64] if ip_address else None,
            expires_at=expires_at,
            last_seen_at=now,
        )
        self._db.add(session_obj)
        await self._db.flush()
        return session_obj

    async def get_active_session_by_token_hash(
        self,
        token_hash: str,
        *,
        now: datetime,
    ) -> UserSession | None:
        stmt = select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_active_sessions_for_user(
        self,
        user_id: uuid.UUID,
        *,
        now: datetime,
    ) -> list[UserSession]:
        stmt = (
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
            .order_by(UserSession.last_seen_at.desc(), UserSession.created_at.desc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_session_by_id_for_user(
        self,
        *,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> UserSession | None:
        """Fetch a session ONLY if it belongs to the specified user_id."""
        stmt = select(UserSession).where(
            UserSession.id == session_id,
            UserSession.user_id == user_id,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def revoke_session_for_user(
        self,
        *,
        session_id: uuid.UUID,
        user_id: uuid.UUID,
        revoked_at: datetime,
    ) -> bool:
        """Revoke a session strictly scoped by (session_id, user_id). Returns True if updated."""
        stmt = (
            update(UserSession)
            .where(
                UserSession.id == session_id,
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )
        result = await self._db.execute(stmt)
        return bool(result.rowcount and result.rowcount > 0)

    async def revoke_all_sessions_for_user(
        self,
        *,
        user_id: uuid.UUID,
        revoked_at: datetime,
        exclude_session_id: uuid.UUID | None = None,
    ) -> int:
        stmt = update(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
        if exclude_session_id is not None:
            stmt = stmt.where(UserSession.id != exclude_session_id)
        stmt = stmt.values(revoked_at=revoked_at)
        result = await self._db.execute(stmt)
        return int(result.rowcount or 0)

    # --- Email Verification Tokens ---

    async def invalidate_active_verification_tokens(
        self,
        *,
        user_id: uuid.UUID,
        now: datetime,
    ) -> None:
        stmt = (
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.consumed_at.is_(None),
            )
            .values(consumed_at=now)
        )
        await self._db.execute(stmt)

    async def create_verification_token(
        self,
        *,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> EmailVerificationToken:
        token = EmailVerificationToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._db.add(token)
        await self._db.flush()
        return token

    async def get_verification_token_by_hash(
        self,
        token_hash: str,
    ) -> EmailVerificationToken | None:
        stmt = select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == token_hash
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    # --- Password Reset Tokens ---

    async def invalidate_active_password_reset_tokens(
        self,
        *,
        user_id: uuid.UUID,
        now: datetime,
    ) -> None:
        stmt = (
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.consumed_at.is_(None),
            )
            .values(consumed_at=now)
        )
        await self._db.execute(stmt)

    async def create_password_reset_token(
        self,
        *,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> PasswordResetToken:
        token = PasswordResetToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._db.add(token)
        await self._db.flush()
        return token

    async def get_password_reset_token_by_hash(
        self,
        token_hash: str,
    ) -> PasswordResetToken | None:
        stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()
