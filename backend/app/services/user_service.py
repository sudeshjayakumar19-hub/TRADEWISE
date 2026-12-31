from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.user import User, UserPreferences
from app.repositories.user_repo import UserRepository
from app.schemas.user import UpdatePreferencesRequest, UpdateProfileRequest


class UserService:
    """User profile and preferences operations strictly scoped to the authenticated user."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._users = UserRepository(db)

    async def get_profile(self, *, user_id: uuid.UUID) -> User:
        user = await self._users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User profile not found.",
            )
        if user.preferences is None:
            user.preferences = await self._users.ensure_preferences_for_user(user.id)
            await self._db.commit()
        return user

    async def update_profile(
        self,
        *,
        user_id: uuid.UUID,
        payload: UpdateProfileRequest,
    ) -> User:
        user = await self.get_profile(user_id=user_id)
        cleaned_name = payload.full_name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Full name must be at least 2 characters.",
            )
        user.full_name = cleaned_name
        await self._db.commit()
        await self._db.refresh(user)
        return user

    async def get_preferences(self, *, user_id: uuid.UUID) -> UserPreferences:
        preferences = await self._users.ensure_preferences_for_user(user_id)
        await self._db.commit()
        await self._db.refresh(preferences)
        return preferences

    async def update_preferences(
        self,
        *,
        user_id: uuid.UUID,
        payload: UpdatePreferencesRequest,
    ) -> UserPreferences:
        preferences = await self._users.ensure_preferences_for_user(user_id)
        if payload.theme is not None:
            preferences.theme = payload.theme
        if payload.default_market is not None:
            market_def = MARKET_REGISTRY[MarketCode(payload.default_market)]
            preferences.default_market = market_def.code.value
            preferences.default_currency = market_def.currency.value
        if payload.density_mode is not None:
            preferences.density_mode = payload.density_mode
        if payload.dashboard_config_json is not None:
            preferences.dashboard_config_json = payload.dashboard_config_json
        await self._db.commit()
        await self._db.refresh(preferences)
        return preferences
