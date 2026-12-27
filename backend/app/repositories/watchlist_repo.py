from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.watchlist import Watchlist, WatchlistItem


class WatchlistRepository:
    """User-scoped data access layer for Watchlist and WatchlistItem."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_for_user(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[Watchlist]:
        stmt = select(Watchlist).where(Watchlist.user_id == user_id)
        if market:
            stmt = stmt.where(Watchlist.market == market)
        stmt = stmt.order_by(Watchlist.is_default.desc(), Watchlist.created_at.asc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id_for_user(
        self,
        *,
        watchlist_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Watchlist | None:
        stmt = select(Watchlist).where(
            Watchlist.id == watchlist_id,
            Watchlist.user_id == user_id,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name_for_user(
        self,
        *,
        user_id: uuid.UUID,
        market: str,
        name: str,
    ) -> Watchlist | None:
        stmt = select(Watchlist).where(
            Watchlist.user_id == user_id,
            Watchlist.market == market,
            Watchlist.name == name,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_watchlist(
        self,
        *,
        user_id: uuid.UUID,
        name: str,
        market: str,
        currency: str,
        is_default: bool = False,
    ) -> Watchlist:
        watchlist = Watchlist(
            user_id=user_id,
            name=name,
            market=market,
            currency=currency,
            is_default=is_default,
        )
        self._db.add(watchlist)
        await self._db.flush()
        return watchlist

    async def delete_watchlist_for_user(
        self,
        *,
        watchlist_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> bool:
        stmt = delete(Watchlist).where(
            Watchlist.id == watchlist_id,
            Watchlist.user_id == user_id,
        )
        result = await self._db.execute(stmt)
        return bool(result.rowcount and result.rowcount > 0)

    async def get_item(
        self,
        *,
        watchlist_id: uuid.UUID,
        user_id: uuid.UUID,
        instrument_id: uuid.UUID,
    ) -> WatchlistItem | None:
        stmt = select(WatchlistItem).where(
            WatchlistItem.watchlist_id == watchlist_id,
            WatchlistItem.user_id == user_id,
            WatchlistItem.instrument_id == instrument_id,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def add_item(
        self,
        *,
        watchlist_id: uuid.UUID,
        user_id: uuid.UUID,
        instrument_id: uuid.UUID,
        market: str,
        currency: str,
    ) -> WatchlistItem:
        max_order_stmt = select(func.coalesce(func.max(WatchlistItem.position_order), -1)).where(
            WatchlistItem.watchlist_id == watchlist_id,
            WatchlistItem.user_id == user_id,
        )
        next_order = int((await self._db.execute(max_order_stmt)).scalar_one()) + 1

        item = WatchlistItem(
            watchlist_id=watchlist_id,
            user_id=user_id,
            instrument_id=instrument_id,
            market=market,
            currency=currency,
            position_order=next_order,
        )
        self._db.add(item)
        await self._db.flush()
        return item

    async def remove_item(
        self,
        *,
        watchlist_id: uuid.UUID,
        user_id: uuid.UUID,
        instrument_id: uuid.UUID,
    ) -> bool:
        stmt = delete(WatchlistItem).where(
            WatchlistItem.watchlist_id == watchlist_id,
            WatchlistItem.user_id == user_id,
            WatchlistItem.instrument_id == instrument_id,
        )
        result = await self._db.execute(stmt)
        return bool(result.rowcount and result.rowcount > 0)
