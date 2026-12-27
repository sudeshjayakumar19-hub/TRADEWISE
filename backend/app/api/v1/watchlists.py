from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthContext, get_current_auth, get_watchlist_service, require_csrf
from app.schemas.auth import MessageResponse
from app.schemas.watchlist import (
    AddWatchlistItemRequest,
    CreateWatchlistRequest,
    UpdateWatchlistRequest,
    WatchlistResponse,
)
from app.services.watchlist_service import WatchlistService

router = APIRouter(prefix="/watchlists", tags=["Watchlists"])


@router.get(
    "",
    response_model=list[WatchlistResponse],
    summary="List watchlists owned by the authenticated user",
)
async def list_watchlists(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    watchlist_service: Annotated[WatchlistService, Depends(get_watchlist_service)],
    market: str | None = Query(default=None),
) -> list[WatchlistResponse]:
    return await watchlist_service.list_watchlists(
        user_id=auth_context.user.id,
        market=market,
        acting_user_email=auth_context.user.email,
    )


@router.post(
    "",
    response_model=WatchlistResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a market-scoped watchlist for the authenticated user",
)
async def create_watchlist(
    payload: CreateWatchlistRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    watchlist_service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistResponse:
    return await watchlist_service.create_watchlist(
        user_id=auth_context.user.id,
        payload=payload,
        acting_user_email=auth_context.user.email,
    )


@router.patch(
    "/{watchlist_id}",
    response_model=WatchlistResponse,
    summary="Rename a watchlist owned by the authenticated user",
)
async def update_watchlist(
    watchlist_id: uuid.UUID,
    payload: UpdateWatchlistRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    watchlist_service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistResponse:
    return await watchlist_service.update_watchlist(
        user_id=auth_context.user.id,
        watchlist_id=watchlist_id,
        payload=payload,
        acting_user_email=auth_context.user.email,
    )


@router.delete(
    "/{watchlist_id}",
    response_model=MessageResponse,
    summary="Delete a watchlist owned by the authenticated user",
)
async def delete_watchlist(
    watchlist_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    watchlist_service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> MessageResponse:
    await watchlist_service.delete_watchlist(
        user_id=auth_context.user.id,
        watchlist_id=watchlist_id,
    )
    return MessageResponse(message="Watchlist deleted successfully.")


@router.post(
    "/{watchlist_id}/items",
    response_model=WatchlistResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a market-matched instrument to a user's watchlist",
)
async def add_watchlist_item(
    watchlist_id: uuid.UUID,
    payload: AddWatchlistItemRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    watchlist_service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistResponse:
    return await watchlist_service.add_item(
        user_id=auth_context.user.id,
        watchlist_id=watchlist_id,
        payload=payload,
        acting_user_email=auth_context.user.email,
    )


@router.delete(
    "/{watchlist_id}/items/{instrument_id}",
    response_model=WatchlistResponse,
    summary="Remove an instrument from a user's watchlist",
)
async def remove_watchlist_item(
    watchlist_id: uuid.UUID,
    instrument_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    watchlist_service: Annotated[WatchlistService, Depends(get_watchlist_service)],
) -> WatchlistResponse:
    return await watchlist_service.remove_item(
        user_id=auth_context.user.id,
        watchlist_id=watchlist_id,
        instrument_id=instrument_id,
        acting_user_email=auth_context.user.email,
    )
