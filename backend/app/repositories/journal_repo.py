from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.journal import JournalEntry, JournalEntryTag, JournalTag
from app.models.market import Instrument
from app.models.trading import PaperTradeExecution


class JournalRepository:
    """Strictly user-scoped data access for personal trading journal entries and tags."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_entries(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
        status: str | None = None,
        source_type: str | None = None,
        strategy: str | None = None,
        tag_slug: str | None = None,
        query: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[JournalEntry]:
        stmt = (
            select(JournalEntry)
            .where(JournalEntry.user_id == user_id)
            .options(
                selectinload(JournalEntry.tag_links).selectinload(JournalEntryTag.tag),
                selectinload(JournalEntry.linked_trade).selectinload(
                    PaperTradeExecution.instrument
                ),
            )
        )
        if market:
            stmt = stmt.where(JournalEntry.market == market)
        if status:
            stmt = stmt.where(JournalEntry.status == status)
        if source_type:
            stmt = stmt.where(JournalEntry.source_type == source_type)
        if strategy:
            stmt = stmt.where(func.lower(JournalEntry.strategy_name) == strategy.lower())
        if date_from:
            stmt = stmt.where(JournalEntry.entry_date >= date_from)
        if date_to:
            stmt = stmt.where(JournalEntry.entry_date <= date_to)
        if query:
            pattern = f"%{query.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(JournalEntry.symbol).like(pattern),
                    func.lower(func.coalesce(JournalEntry.strategy_name, "")).like(pattern),
                    func.lower(func.coalesce(JournalEntry.notes, "")).like(pattern),
                    func.lower(func.coalesce(JournalEntry.entry_reason, "")).like(pattern),
                    func.lower(func.coalesce(JournalEntry.lessons_learned, "")).like(pattern),
                )
            )
        if tag_slug:
            stmt = stmt.join(
                JournalEntryTag,
                (JournalEntryTag.entry_id == JournalEntry.id)
                & (JournalEntryTag.user_id == user_id),
            ).join(
                JournalTag,
                (JournalTag.id == JournalEntryTag.tag_id)
                & (JournalTag.user_id == user_id)
                & (JournalTag.slug == tag_slug),
            )

        stmt = stmt.order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().unique().all())

    async def get_entry_for_user(
        self,
        *,
        user_id: uuid.UUID,
        entry_id: uuid.UUID,
    ) -> JournalEntry | None:
        stmt = (
            select(JournalEntry)
            .where(JournalEntry.id == entry_id, JournalEntry.user_id == user_id)
            .options(
                selectinload(JournalEntry.tag_links).selectinload(JournalEntryTag.tag),
                selectinload(JournalEntry.linked_trade).selectinload(
                    PaperTradeExecution.instrument
                ),
            )
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_entry_by_linked_trade_for_user(
        self,
        *,
        user_id: uuid.UUID,
        trade_id: uuid.UUID,
    ) -> JournalEntry | None:
        stmt = select(JournalEntry).where(
            JournalEntry.user_id == user_id,
            JournalEntry.linked_trade_id == trade_id,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_paper_trade_for_user(
        self,
        *,
        user_id: uuid.UUID,
        trade_id: uuid.UUID,
    ) -> PaperTradeExecution | None:
        stmt = (
            select(PaperTradeExecution)
            .where(
                PaperTradeExecution.id == trade_id,
                PaperTradeExecution.user_id == user_id,
            )
            .options(selectinload(PaperTradeExecution.instrument))
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_paper_trades_for_user(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[PaperTradeExecution]:
        stmt = (
            select(PaperTradeExecution)
            .where(PaperTradeExecution.user_id == user_id)
            .options(selectinload(PaperTradeExecution.instrument))
        )
        if market:
            stmt = stmt.where(PaperTradeExecution.market == market)
        stmt = stmt.order_by(PaperTradeExecution.executed_at.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_linked_trade_map_for_user(
        self,
        *,
        user_id: uuid.UUID,
    ) -> dict[uuid.UUID, uuid.UUID]:
        stmt = select(JournalEntry.linked_trade_id, JournalEntry.id).where(
            JournalEntry.user_id == user_id,
            JournalEntry.linked_trade_id.is_not(None),
        )
        rows = (await self._db.execute(stmt)).all()
        return {row[0]: row[1] for row in rows if row[0] is not None}

    async def get_instrument_by_symbol_and_market(
        self,
        *,
        symbol: str,
        market: str,
    ) -> Instrument | None:
        stmt = select(Instrument).where(
            Instrument.symbol == symbol.upper(),
            Instrument.market == market,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_or_create_tag(
        self,
        *,
        user_id: uuid.UUID,
        name: str,
        slug: str,
    ) -> JournalTag:
        stmt = select(JournalTag).where(
            JournalTag.user_id == user_id,
            JournalTag.slug == slug,
        )
        existing = (await self._db.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            return existing
        tag = JournalTag(user_id=user_id, name=name, slug=slug)
        self._db.add(tag)
        await self._db.flush()
        return tag

    async def list_tags_with_counts(
        self,
        *,
        user_id: uuid.UUID,
    ) -> list[tuple[JournalTag, int]]:
        stmt = (
            select(JournalTag, func.count(JournalEntryTag.entry_id))
            .outerjoin(
                JournalEntryTag,
                (JournalEntryTag.tag_id == JournalTag.id)
                & (JournalEntryTag.user_id == user_id),
            )
            .where(JournalTag.user_id == user_id)
            .group_by(JournalTag.id)
            .order_by(func.count(JournalEntryTag.entry_id).desc(), JournalTag.name.asc())
        )
        rows = (await self._db.execute(stmt)).all()
        return [(row[0], int(row[1] or 0)) for row in rows]
