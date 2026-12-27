from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.watchlist import Watchlist
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.market_repo import MarketRepository
from app.repositories.watchlist_repo import WatchlistRepository
from app.schemas.watchlist import (
    AddWatchlistItemRequest,
    CreateWatchlistRequest,
    UpdateWatchlistRequest,
    WatchlistItemResponse,
    WatchlistResponse,
)
from app.services.market_service import snapshot_to_response


class WatchlistService:
    """User-isolated, market-scoped watchlist service."""

    def __init__(self, db: AsyncSession, app_settings: Settings) -> None:
        self._db = db
        self._repo = WatchlistRepository(db)
        self._market_repo = MarketRepository(db)
        self._provider_registry = MarketDataProviderRegistry(db, app_settings)

    async def _serialize_watchlist(self, watchlist: Watchlist) -> WatchlistResponse:
        provider = self._provider_registry.get_provider(MarketCode(watchlist.market))
        snapshots = await provider.list_instrument_snapshots(market=MarketCode(watchlist.market))
        snapshot_by_id = {snap.id: snap for snap in snapshots}

        serialized_items: list[WatchlistItemResponse] = []
        for item in watchlist.items:
            snap = snapshot_by_id.get(item.instrument_id)
            if snap is None:
                continue
            serialized_items.append(
                WatchlistItemResponse(
                    id=item.id,
                    instrument_id=item.instrument_id,
                    market=item.market,  # type: ignore[arg-type]
                    currency=item.currency,  # type: ignore[arg-type]
                    position_order=item.position_order,
                    created_at=item.created_at,
                    instrument=snapshot_to_response(snap),
                )
            )

        return WatchlistResponse(
            id=watchlist.id,
            user_id=watchlist.user_id,
            name=watchlist.name,
            market=watchlist.market,  # type: ignore[arg-type]
            currency=watchlist.currency,  # type: ignore[arg-type]
            is_default=watchlist.is_default,
            created_at=watchlist.created_at,
            updated_at=watchlist.updated_at,
            items=serialized_items,
        )

    async def list_watchlists(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[WatchlistResponse]:
        normalized_market: str | None = None
        if market:
            try:
                normalized_market = MarketCode(market.upper()).value
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Invalid market filter. Use 'IN' or 'US'.",
                ) from exc

        watchlists = await self._repo.list_for_user(user_id=user_id, market=normalized_market)
        return [await self._serialize_watchlist(wl) for wl in watchlists]

    async def create_watchlist(
        self,
        *,
        user_id: uuid.UUID,
        payload: CreateWatchlistRequest,
    ) -> WatchlistResponse:
        market_def = MARKET_REGISTRY[MarketCode(payload.market)]
        existing = await self._repo.get_by_name_for_user(
            user_id=user_id,
            market=market_def.code.value,
            name=payload.name,
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A watchlist with this name already exists for this market.",
            )

        existing_for_market = await self._repo.list_for_user(
            user_id=user_id,
            market=market_def.code.value,
        )
        is_default = len(existing_for_market) == 0

        try:
            created = await self._repo.create_watchlist(
                user_id=user_id,
                name=payload.name,
                market=market_def.code.value,
                currency=market_def.currency.value,
                is_default=is_default,
            )
            await self._db.commit()
        except IntegrityError as exc:
            await self._db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A watchlist with this name already exists for this market.",
            ) from exc

        refreshed = await self._repo.get_by_id_for_user(watchlist_id=created.id, user_id=user_id)
        assert refreshed is not None
        return await self._serialize_watchlist(refreshed)

    async def update_watchlist(
        self,
        *,
        user_id: uuid.UUID,
        watchlist_id: uuid.UUID,
        payload: UpdateWatchlistRequest,
    ) -> WatchlistResponse:
        watchlist = await self._repo.get_by_id_for_user(
            watchlist_id=watchlist_id,
            user_id=user_id,
        )
        if watchlist is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist not found.",
            )

        duplicate = await self._repo.get_by_name_for_user(
            user_id=user_id,
            market=watchlist.market,
            name=payload.name,
        )
        if duplicate is not None and duplicate.id != watchlist.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A watchlist with this name already exists for this market.",
            )

        watchlist.name = payload.name
        await self._db.commit()
        await self._db.refresh(watchlist)
        return await self._serialize_watchlist(watchlist)

    async def delete_watchlist(
        self,
        *,
        user_id: uuid.UUID,
        watchlist_id: uuid.UUID,
    ) -> None:
        deleted = await self._repo.delete_watchlist_for_user(
            watchlist_id=watchlist_id,
            user_id=user_id,
        )
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist not found.",
            )
        await self._db.commit()

    async def add_item(
        self,
        *,
        user_id: uuid.UUID,
        watchlist_id: uuid.UUID,
        payload: AddWatchlistItemRequest,
    ) -> WatchlistResponse:
        watchlist = await self._repo.get_by_id_for_user(
            watchlist_id=watchlist_id,
            user_id=user_id,
        )
        if watchlist is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist not found.",
            )

        instrument = await self._market_repo.get_instrument_by_id(payload.instrument_id)
        if instrument is None or not instrument.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found.",
            )

        if instrument.market != watchlist.market or instrument.currency != watchlist.currency:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Cannot add {instrument.market} ({instrument.currency}) instrument "
                    f"to a {watchlist.market} ({watchlist.currency}) watchlist."
                ),
            )

        existing_item = await self._repo.get_item(
            watchlist_id=watchlist.id,
            user_id=user_id,
            instrument_id=instrument.id,
        )
        if existing_item is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Instrument is already in this watchlist.",
            )

        await self._repo.add_item(
            watchlist_id=watchlist.id,
            user_id=user_id,
            instrument_id=instrument.id,
            market=instrument.market,
            currency=instrument.currency,
        )
        await self._db.commit()

        refreshed = await self._repo.get_by_id_for_user(
            watchlist_id=watchlist.id,
            user_id=user_id,
        )
        assert refreshed is not None
        await self._db.refresh(refreshed, attribute_names=["items"])
        return await self._serialize_watchlist(refreshed)

    async def remove_item(
        self,
        *,
        user_id: uuid.UUID,
        watchlist_id: uuid.UUID,
        instrument_id: uuid.UUID,
    ) -> WatchlistResponse:
        watchlist = await self._repo.get_by_id_for_user(
            watchlist_id=watchlist_id,
            user_id=user_id,
        )
        if watchlist is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist not found.",
            )

        removed = await self._repo.remove_item(
            watchlist_id=watchlist.id,
            user_id=user_id,
            instrument_id=instrument_id,
        )
        if not removed:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Instrument not found in this watchlist.",
            )
        await self._db.commit()

        refreshed = await self._repo.get_by_id_for_user(
            watchlist_id=watchlist.id,
            user_id=user_id,
        )
        assert refreshed is not None
        await self._db.refresh(refreshed, attribute_names=["items"])
        return await self._serialize_watchlist(refreshed)
