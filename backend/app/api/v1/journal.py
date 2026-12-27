from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import AuthContext, get_current_auth, get_journal_service, require_csrf
from app.schemas.journal import (
    CreateJournalEntryRequest,
    EligiblePaperTradeResponse,
    JournalEntryResponse,
    JournalSourceType,
    JournalStatsResponse,
    JournalStatus,
    JournalTagResponse,
    LinkPaperTradeRequest,
    MarketValue,
    UpdateJournalEntryRequest,
)
from app.services.journal_service import JournalService

router = APIRouter(prefix="/journal", tags=["Personal Trading Journal"])


@router.get(
    "/entries",
    response_model=list[JournalEntryResponse],
    summary="List authenticated user's personal trading journal entries with filters",
)
async def list_journal_entries(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[JournalService, Depends(get_journal_service)],
    market: Annotated[MarketValue | None, Query()] = None,
    entry_status: Annotated[JournalStatus | None, Query(alias="status")] = None,
    source_type: Annotated[JournalSourceType | None, Query()] = None,
    strategy: Annotated[str | None, Query(max_length=80)] = None,
    tag: Annotated[str | None, Query(max_length=64)] = None,
    q: Annotated[str | None, Query(max_length=120)] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
) -> list[JournalEntryResponse]:
    return await service.list_entries(
        user_id=auth_context.user.id,
        market=market,
        status_filter=entry_status,
        source_type=source_type,
        strategy=strategy,
        tag=tag,
        query=q,
        date_from=date_from,
        date_to=date_to,
    )


@router.post(
    "/entries",
    response_model=JournalEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a manual or paper-trade-linked personal journal entry",
)
async def create_journal_entry(
    payload: CreateJournalEntryRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[JournalService, Depends(get_journal_service)],
) -> JournalEntryResponse:
    return await service.create_entry(user_id=auth_context.user.id, payload=payload)


@router.get(
    "/entries/{entry_id}",
    response_model=JournalEntryResponse,
    summary="Get a single owned journal entry with tags and linked execution metadata",
)
async def get_journal_entry(
    entry_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[JournalService, Depends(get_journal_service)],
) -> JournalEntryResponse:
    return await service.get_entry(user_id=auth_context.user.id, entry_id=entry_id)


@router.patch(
    "/entries/{entry_id}",
    response_model=JournalEntryResponse,
    summary="Update an owned journal entry, close an open trade, or edit notes/tags",
)
async def update_journal_entry(
    entry_id: uuid.UUID,
    payload: UpdateJournalEntryRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[JournalService, Depends(get_journal_service)],
) -> JournalEntryResponse:
    return await service.update_entry(
        user_id=auth_context.user.id,
        entry_id=entry_id,
        payload=payload,
    )


@router.delete(
    "/entries/{entry_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned journal entry",
)
async def delete_journal_entry(
    entry_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[JournalService, Depends(get_journal_service)],
) -> Response:
    await service.delete_entry(user_id=auth_context.user.id, entry_id=entry_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/entries/{entry_id}/link-trade",
    response_model=JournalEntryResponse,
    summary="Link an eligible owned paper-trade execution to an owned journal entry",
)
async def link_paper_trade_to_entry(
    entry_id: uuid.UUID,
    payload: LinkPaperTradeRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[JournalService, Depends(get_journal_service)],
) -> JournalEntryResponse:
    return await service.link_paper_trade(
        user_id=auth_context.user.id,
        entry_id=entry_id,
        payload=payload,
    )


@router.delete(
    "/entries/{entry_id}/link-trade",
    response_model=JournalEntryResponse,
    summary="Unlink a paper-trade execution and revert the journal entry to manual",
)
async def unlink_paper_trade_from_entry(
    entry_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[JournalService, Depends(get_journal_service)],
) -> JournalEntryResponse:
    return await service.unlink_paper_trade(
        user_id=auth_context.user.id,
        entry_id=entry_id,
    )


@router.get(
    "/eligible-trades",
    response_model=list[EligiblePaperTradeResponse],
    summary="List authenticated user's paper-trade executions eligible for journal linking",
)
async def list_eligible_paper_trades(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[JournalService, Depends(get_journal_service)],
    market: Annotated[MarketValue | None, Query()] = None,
) -> list[EligiblePaperTradeResponse]:
    return await service.list_eligible_paper_trades(
        user_id=auth_context.user.id,
        market=market,
    )


@router.get(
    "/stats",
    response_model=JournalStatsResponse,
    summary="Compute honest personal journal stats, strategies, mistakes, and equity curve",
)
async def get_journal_stats(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[JournalService, Depends(get_journal_service)],
    market: Annotated[Literal["ALL", "IN", "US"], Query()] = "ALL",
) -> JournalStatsResponse:
    return await service.get_stats(
        user_id=auth_context.user.id,
        market_filter=market,
    )


@router.get(
    "/tags",
    response_model=list[JournalTagResponse],
    summary="List authenticated user's personal journal tags and usage counts",
)
async def list_journal_tags(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[JournalService, Depends(get_journal_service)],
) -> list[JournalTagResponse]:
    return await service.list_tags(user_id=auth_context.user.id)
