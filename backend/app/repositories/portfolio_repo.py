from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.portfolio import (
    InvestmentPlan,
    PortfolioAllocationTarget,
    PortfolioTrackedHolding,
)


class PortfolioRepository:
    """Strictly user-isolated repository for tracked holdings, allocation targets & SIP plans."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # --- Manual Tracked Holdings ---

    async def list_tracked_holdings(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[PortfolioTrackedHolding]:
        stmt = select(PortfolioTrackedHolding).where(PortfolioTrackedHolding.user_id == user_id)
        if market:
            stmt = stmt.where(PortfolioTrackedHolding.market == market)
        stmt = stmt.order_by(PortfolioTrackedHolding.created_at.desc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_tracked_holding(
        self,
        *,
        holding_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> PortfolioTrackedHolding | None:
        stmt = select(PortfolioTrackedHolding).where(
            PortfolioTrackedHolding.id == holding_id,
            PortfolioTrackedHolding.user_id == user_id,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def create_tracked_holding(
        self,
        holding: PortfolioTrackedHolding,
    ) -> PortfolioTrackedHolding:
        self._db.add(holding)
        await self._db.flush()
        return holding

    async def delete_tracked_holding(self, holding: PortfolioTrackedHolding) -> None:
        await self._db.delete(holding)
        await self._db.flush()

    # --- Target Allocation Weights ---

    async def list_allocation_targets(
        self,
        *,
        user_id: uuid.UUID,
        market: str,
    ) -> list[PortfolioAllocationTarget]:
        stmt = (
            select(PortfolioAllocationTarget)
            .where(
                PortfolioAllocationTarget.user_id == user_id,
                PortfolioAllocationTarget.market == market,
            )
            .order_by(
                PortfolioAllocationTarget.target_type.asc(),
                PortfolioAllocationTarget.target_key.asc(),
            )
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def upsert_allocation_target(
        self,
        *,
        user_id: uuid.UUID,
        market: str,
        currency: str,
        target_type: str,
        target_key: str,
        target_weight_pct,
    ) -> PortfolioAllocationTarget:
        stmt = select(PortfolioAllocationTarget).where(
            PortfolioAllocationTarget.user_id == user_id,
            PortfolioAllocationTarget.market == market,
            PortfolioAllocationTarget.target_type == target_type,
            PortfolioAllocationTarget.target_key == target_key,
        )
        existing = (await self._db.execute(stmt)).scalar_one_or_none()
        if existing is None:
            existing = PortfolioAllocationTarget(
                user_id=user_id,
                market=market,
                currency=currency,
                target_type=target_type,
                target_key=target_key,
                target_weight_pct=target_weight_pct,
            )
            self._db.add(existing)
        else:
            existing.target_weight_pct = target_weight_pct
        await self._db.flush()
        return existing

    async def get_allocation_target(
        self,
        *,
        target_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> PortfolioAllocationTarget | None:
        stmt = select(PortfolioAllocationTarget).where(
            PortfolioAllocationTarget.id == target_id,
            PortfolioAllocationTarget.user_id == user_id,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def delete_allocation_target(self, target: PortfolioAllocationTarget) -> None:
        await self._db.delete(target)
        await self._db.flush()

    # --- Investment & SIP Plans ---

    async def list_investment_plans(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[InvestmentPlan]:
        stmt = select(InvestmentPlan).where(InvestmentPlan.user_id == user_id)
        if market:
            stmt = stmt.where(InvestmentPlan.market == market)
        stmt = stmt.order_by(InvestmentPlan.updated_at.desc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_investment_plan(
        self,
        *,
        plan_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> InvestmentPlan | None:
        stmt = select(InvestmentPlan).where(
            InvestmentPlan.id == plan_id,
            InvestmentPlan.user_id == user_id,
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def create_investment_plan(self, plan: InvestmentPlan) -> InvestmentPlan:
        self._db.add(plan)
        await self._db.flush()
        return plan

    async def delete_investment_plan(self, plan: InvestmentPlan) -> None:
        await self._db.delete(plan)
        await self._db.flush()
