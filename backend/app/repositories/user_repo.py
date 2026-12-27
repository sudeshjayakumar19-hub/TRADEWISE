from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserPreferences


class UserRepository:
    """Data access layer for User and UserPreferences scoped strictly by user_id."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(User.id == user_id)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, normalized_email: str) -> User | None:
        stmt = select(User).where(User.email == normalized_email)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_user_with_preferences(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        default_market: str = "IN",
        default_currency: str = "INR",
        theme: str = "system",
    ) -> User:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=password_hash,
            is_active=True,
            is_email_verified=False,
            role="user",
        )
        self._db.add(user)
        await self._db.flush()

        preferences = UserPreferences(
            user_id=user.id,
            theme=theme,
            default_market=default_market,
            default_currency=default_currency,
        )
        self._db.add(preferences)
        await self._db.flush()
        user.preferences = preferences
        return user

    async def get_preferences_for_user(self, user_id: uuid.UUID) -> UserPreferences | None:
        stmt = select(UserPreferences).where(UserPreferences.user_id == user_id)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def ensure_preferences_for_user(self, user_id: uuid.UUID) -> UserPreferences:
        existing = await self.get_preferences_for_user(user_id)
        if existing is not None:
            return existing
        created = UserPreferences(
            user_id=user_id,
            theme="system",
            default_market="IN",
            default_currency="INR",
        )
        self._db.add(created)
        await self._db.flush()
        return created

    async def mark_email_verified(self, user: User, verified_at: datetime) -> User:
        user.is_email_verified = True
        user.email_verified_at = verified_at
        await self._db.flush()
        return user

    async def update_password_hash(self, user: User, new_password_hash: str) -> User:
        user.password_hash = new_password_hash
        await self._db.flush()
        return user
