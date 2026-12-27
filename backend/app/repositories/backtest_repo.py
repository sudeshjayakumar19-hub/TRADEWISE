from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.backtest import BacktestRun
from app.models.market import Instrument, MarketCandle


class BacktestRepository:
    """Strictly user-scoped persistence for saved backtest runs and trades."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_tradable_instruments(
        self,
        *,
        market: str | None = None,
    ) -> list[Instrument]:
        stmt = select(Instrument).where(
            Instrument.is_active.is_(True),
            Instrument.asset_class == "EQUITY",
        )
        if market:
            stmt = stmt.where(Instrument.market == market)
        stmt = stmt.order_by(Instrument.market.asc(), Instrument.symbol.asc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_instrument_by_id(self, instrument_id: uuid.UUID) -> Instrument | None:
        stmt = select(Instrument).where(Instrument.id == instrument_id)
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_benchmark_instrument(self, *, market: str) -> Instrument | None:
        symbol = "NIFTY50" if market == "IN" else "SPX"
        stmt = select(Instrument).where(
            Instrument.market == market,
            Instrument.symbol == symbol,
            Instrument.is_active.is_(True),
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def get_daily_sample_candles(self, instrument_id: uuid.UUID) -> list[MarketCandle]:
        stmt = (
            select(MarketCandle)
            .where(
                MarketCandle.instrument_id == instrument_id,
                MarketCandle.interval == "1d",
                MarketCandle.is_sample.is_(True),
            )
            .order_by(MarketCandle.timestamp.asc())
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def list_runs_for_user(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
        instrument_id: uuid.UUID | None = None,
        strategy_key: str | None = None,
    ) -> list[BacktestRun]:
        stmt = select(BacktestRun).where(BacktestRun.user_id == user_id)
        if market:
            stmt = stmt.where(BacktestRun.market == market)
        if instrument_id:
            stmt = stmt.where(BacktestRun.instrument_id == instrument_id)
        if strategy_key:
            stmt = stmt.where(BacktestRun.strategy_key == strategy_key)
        stmt = stmt.order_by(BacktestRun.created_at.desc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_run_for_user(
        self,
        *,
        user_id: uuid.UUID,
        run_id: uuid.UUID,
    ) -> BacktestRun | None:
        stmt = (
            select(BacktestRun)
            .where(BacktestRun.id == run_id, BacktestRun.user_id == user_id)
            .options(selectinload(BacktestRun.trades))
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()
