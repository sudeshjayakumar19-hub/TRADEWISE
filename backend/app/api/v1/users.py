from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, get_current_auth, get_user_service, require_csrf
from app.schemas.user import (
    UpdatePreferencesRequest,
    UpdateProfileRequest,
    UserPreferencesResponse,
    UserResponse,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Retrieve the authenticated user's profile and preferences",
)
async def get_my_profile(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    user = await user_service.get_profile(user_id=auth_context.user.id)
    return UserResponse.model_validate(user)


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update the authenticated user's profile",
)
async def update_my_profile(
    payload: UpdateProfileRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    user = await user_service.update_profile(user_id=auth_context.user.id, payload=payload)
    return UserResponse.model_validate(user)


@router.get(
    "/me/preferences",
    response_model=UserPreferencesResponse,
    summary="Retrieve the authenticated user's preferences",
)
async def get_my_preferences(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserPreferencesResponse:
    preferences = await user_service.get_preferences(user_id=auth_context.user.id)
    return UserPreferencesResponse.model_validate(preferences)


@router.patch(
    "/me/preferences",
    response_model=UserPreferencesResponse,
    summary="Update the authenticated user's theme and default market preferences",
)
async def update_my_preferences(
    payload: UpdatePreferencesRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserPreferencesResponse:
    preferences = await user_service.update_preferences(
        user_id=auth_context.user.id,
        payload=payload,
    )
    return UserPreferencesResponse.model_validate(preferences)
