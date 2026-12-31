from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market import Instrument, MarketCandle


class MarketRepository:
    """Read-only data access layer for instruments and historical market candles."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_instruments(
        self,
        *,
        market: str,
        exchange: str | None = None,
        asset_class: str | None = None,
        query: str | None = None,
    ) -> list[Instrument]:
        stmt = select(Instrument).where(
            Instrument.market == market,
            Instrument.is_active.is_(True),
        )
        if exchange:
            stmt = stmt.where(Instrument.exchange == exchange.upper())
        if asset_class:
            stmt = stmt.where(Instrument.asset_class == asset_class.upper())
        if query:
            pattern = f"%{query.strip()}%"
            stmt = stmt.where(
                or_(
                    Instrument.symbol.ilike(pattern),
                    Instrument.name.ilike(pattern),
                    Instrument.sector.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Instrument.asset_class.desc(), Instrument.symbol.asc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_instrument_by_id(self, instrument_id: uuid.UUID) -> Instrument | None:
        stmt = select(Instrument).where(Instrument.id == instrument_id)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def find_instruments_by_symbol(
        self,
        symbol: str,
        *,
        exchange: str | None = None,
        market: str | None = None,
    ) -> list[Instrument]:
        """Find active instruments by symbol (case-insensitive) with optional exchange/market."""
        cleaned = symbol.strip().upper()
        if not cleaned:
            return []
        stmt = select(Instrument).where(
            Instrument.symbol == cleaned,
            Instrument.is_active.is_(True),
        )
        if exchange:
            stmt = stmt.where(Instrument.exchange == exchange.strip().upper())
        if market:
            stmt = stmt.where(Instrument.market == market.strip().upper())
        stmt = stmt.order_by(Instrument.market.asc(), Instrument.exchange.asc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_instruments_by_ids(
        self,
        instrument_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, Instrument]:
        if not instrument_ids:
            return {}
        stmt = select(Instrument).where(
            Instrument.id.in_(instrument_ids),
            Instrument.is_active.is_(True),
        )
        result = await self._db.execute(stmt)
        return {inst.id: inst for inst in result.scalars().all()}

    async def get_daily_candles(
        self,
        instrument_id: uuid.UUID,
        *,
        is_sample: bool = True,
    ) -> list[MarketCandle]:
        stmt = (
            select(MarketCandle)
            .where(
                MarketCandle.instrument_id == instrument_id,
                MarketCandle.interval == "1d",
                MarketCandle.is_sample.is_(is_sample),
            )
            .order_by(MarketCandle.timestamp.asc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_daily_candles_for_instruments(
        self,
        instrument_ids: list[uuid.UUID],
        *,
        is_sample: bool = True,
    ) -> dict[uuid.UUID, list[MarketCandle]]:
        if not instrument_ids:
            return {}
        stmt = (
            select(MarketCandle)
            .where(
                MarketCandle.instrument_id.in_(instrument_ids),
                MarketCandle.interval == "1d",
                MarketCandle.is_sample.is_(is_sample),
            )
            .order_by(MarketCandle.instrument_id.asc(), MarketCandle.timestamp.asc())
        )
        result = await self._db.execute(stmt)
        grouped: dict[uuid.UUID, list[MarketCandle]] = defaultdict(list)
        for candle in result.scalars().all():
            grouped[candle.instrument_id].append(candle)
        return grouped
