from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.market import Instrument
from app.models.watchlist import Watchlist
from app.providers.base import ProviderUnavailableError, QuoteSnapshot
from app.providers.engine import MarketDataEngine, get_market_data_engine
from app.providers.registry import MarketDataProviderRegistry
from app.repositories.market_repo import MarketRepository
from app.repositories.watchlist_repo import WatchlistRepository
from app.schemas.market import InstrumentSnapshotResponse
from app.schemas.watchlist import (
    AddWatchlistItemRequest,
    CreateWatchlistRequest,
    UpdateWatchlistRequest,
    WatchlistItemResponse,
    WatchlistResponse,
)
from app.services.market_service import _to_provenance_response
from app.services.quote_service import QuoteService


def _instrument_and_quote_to_snapshot(
    instrument: Instrument,
    quote: QuoteSnapshot,
) -> InstrumentSnapshotResponse:
    return InstrumentSnapshotResponse(
        id=instrument.id,
        symbol=instrument.symbol,
        exchange=instrument.exchange,
        market=instrument.market,  # type: ignore[arg-type]
        currency=instrument.currency,  # type: ignore[arg-type]
        name=instrument.name,
        asset_class=instrument.asset_class,  # type: ignore[arg-type]
        sector=instrument.sector,
        tick_size=instrument.tick_size,
        lot_size=instrument.lot_size,
        latest_close=quote.last_price,
        previous_close=quote.previous_close,
        change=quote.change,
        change_percent=quote.change_percent,
        latest_volume=quote.volume,
        period_high=quote.high_price,
        period_low=quote.low_price,
        provenance=_to_provenance_response(quote.provenance),
    )


class WatchlistService:
    """User-isolated, market-scoped watchlist service backed by shared batched QuoteService."""

    def __init__(
        self,
        db: AsyncSession,
        app_settings: Settings,
        *,
        registry: MarketDataProviderRegistry | None = None,
        engine: MarketDataEngine | None = None,
    ) -> None:
        self._db = db
        self._repo = WatchlistRepository(db)
        self._market_repo = MarketRepository(db)
        self._registry = registry or MarketDataProviderRegistry(db, app_settings)
        self._engine = engine or get_market_data_engine(app_settings)
        self._quote_service = QuoteService(
            db,
            app_settings,
            registry=self._registry,
            engine=self._engine,
        )

    async def _serialize_watchlists(
        self,
        watchlists: list[Watchlist],
        *,
        acting_user_email: str | None = None,
    ) -> list[WatchlistResponse]:
        if not watchlists:
            return []

        all_item_ids: list[uuid.UUID] = []
        for wl in watchlists:
            for item in wl.items:
                all_item_ids.append(item.instrument_id)

        unique_ids = list(dict.fromkeys(all_item_ids))
        instruments_by_id = await self._market_repo.get_instruments_by_ids(unique_ids)
        try:
            quotes_by_id = await self._quote_service.get_quotes_batch(
                instrument_ids=unique_ids,
                acting_user_email=acting_user_email,
            )
        except ProviderUnavailableError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        responses: list[WatchlistResponse] = []
        for watchlist in watchlists:
            serialized_items: list[WatchlistItemResponse] = []
            for item in watchlist.items:
                inst = instruments_by_id.get(item.instrument_id)
                quote = quotes_by_id.get(item.instrument_id)
                if inst is None or quote is None:
                    continue
                serialized_items.append(
                    WatchlistItemResponse(
                        id=item.id,
                        instrument_id=item.instrument_id,
                        market=item.market,  # type: ignore[arg-type]
                        currency=item.currency,  # type: ignore[arg-type]
                        position_order=item.position_order,
                        created_at=item.created_at,
                        instrument=_instrument_and_quote_to_snapshot(inst, quote),
                    )
                )

            responses.append(
                WatchlistResponse(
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
            )
        return responses

    async def _serialize_watchlist(
        self,
        watchlist: Watchlist,
        *,
        acting_user_email: str | None = None,
    ) -> WatchlistResponse:
        results = await self._serialize_watchlists(
            [watchlist],
            acting_user_email=acting_user_email,
        )
        return results[0]

    async def list_watchlists(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
        acting_user_email: str | None = None,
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
        return await self._serialize_watchlists(
            watchlists,
            acting_user_email=acting_user_email,
        )

    async def create_watchlist(
        self,
        *,
        user_id: uuid.UUID,
        payload: CreateWatchlistRequest,
        acting_user_email: str | None = None,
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
        return await self._serialize_watchlist(refreshed, acting_user_email=acting_user_email)

    async def update_watchlist(
        self,
        *,
        user_id: uuid.UUID,
        watchlist_id: uuid.UUID,
        payload: UpdateWatchlistRequest,
        acting_user_email: str | None = None,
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
        return await self._serialize_watchlist(watchlist, acting_user_email=acting_user_email)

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
        acting_user_email: str | None = None,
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
        return await self._serialize_watchlist(refreshed, acting_user_email=acting_user_email)

    async def remove_item(
        self,
        *,
        user_id: uuid.UUID,
        watchlist_id: uuid.UUID,
        instrument_id: uuid.UUID,
        acting_user_email: str | None = None,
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
        return await self._serialize_watchlist(refreshed, acting_user_email=acting_user_email)
