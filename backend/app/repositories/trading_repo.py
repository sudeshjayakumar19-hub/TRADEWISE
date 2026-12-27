from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trading import (
    PaperAccountResetAudit,
    PaperCashLedgerEntry,
    PaperOrder,
    PaperPosition,
    PaperTradeExecution,
    PaperTradingAccount,
)


class PaperTradingRepository:
    """User-isolated repository with PostgreSQL row-level locking (FOR UPDATE) support."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    def _supports_row_locking(self) -> bool:
        bind = self._db.get_bind()
        if bind is None:
            return False
        return bind.dialect.name != "sqlite"

    # --- Accounts ---

    async def list_accounts_for_user(
        self,
        *,
        user_id: uuid.UUID,
        market: str | None = None,
    ) -> list[PaperTradingAccount]:
        stmt = select(PaperTradingAccount).where(
            PaperTradingAccount.user_id == user_id,
            PaperTradingAccount.is_active.is_(True),
        )
        if market:
            stmt = stmt.where(PaperTradingAccount.market == market)
        stmt = stmt.order_by(PaperTradingAccount.market.asc(), PaperTradingAccount.created_at.asc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_account_for_user(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        for_update: bool = False,
    ) -> PaperTradingAccount | None:
        stmt = select(PaperTradingAccount).where(
            PaperTradingAccount.id == account_id,
            PaperTradingAccount.user_id == user_id,
            PaperTradingAccount.is_active.is_(True),
        )
        if for_update and self._supports_row_locking():
            stmt = stmt.with_for_update()
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_account_by_market_for_user(
        self,
        *,
        user_id: uuid.UUID,
        market: str,
    ) -> PaperTradingAccount | None:
        stmt = select(PaperTradingAccount).where(
            PaperTradingAccount.user_id == user_id,
            PaperTradingAccount.market == market,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def create_account(self, account: PaperTradingAccount) -> PaperTradingAccount:
        self._db.add(account)
        await self._db.flush()
        return account

    # --- Positions ---

    async def list_positions_for_account(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[PaperPosition]:
        stmt = (
            select(PaperPosition)
            .where(
                PaperPosition.account_id == account_id,
                PaperPosition.user_id == user_id,
                PaperPosition.quantity > 0,
            )
            .order_by(PaperPosition.updated_at.desc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def get_position_for_account(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        instrument_id: uuid.UUID,
        for_update: bool = False,
    ) -> PaperPosition | None:
        stmt = select(PaperPosition).where(
            PaperPosition.account_id == account_id,
            PaperPosition.user_id == user_id,
            PaperPosition.instrument_id == instrument_id,
        )
        if for_update and self._supports_row_locking():
            stmt = stmt.with_for_update()
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def delete_position(self, position: PaperPosition) -> None:
        await self._db.delete(position)
        await self._db.flush()

    # --- Orders ---

    async def get_order_by_client_id(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        client_order_id: str,
    ) -> PaperOrder | None:
        stmt = select(PaperOrder).where(
            PaperOrder.account_id == account_id,
            PaperOrder.user_id == user_id,
            PaperOrder.client_order_id == client_order_id,
        )
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_order_for_account(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        order_id: uuid.UUID,
        for_update: bool = False,
    ) -> PaperOrder | None:
        stmt = select(PaperOrder).where(
            PaperOrder.id == order_id,
            PaperOrder.account_id == account_id,
            PaperOrder.user_id == user_id,
        )
        if for_update and self._supports_row_locking():
            stmt = stmt.with_for_update()
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_pending_orders_fifo(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        for_update: bool = False,
    ) -> list[PaperOrder]:
        stmt = (
            select(PaperOrder)
            .where(
                PaperOrder.account_id == account_id,
                PaperOrder.user_id == user_id,
                PaperOrder.status == "PENDING",
            )
            .order_by(PaperOrder.created_at.asc(), PaperOrder.id.asc())
        )
        if for_update and self._supports_row_locking():
            stmt = stmt.with_for_update()
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def list_orders_for_account(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        status_filter: str | None = None,
        instrument_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[PaperOrder]:
        stmt = select(PaperOrder).where(
            PaperOrder.account_id == account_id,
            PaperOrder.user_id == user_id,
        )
        if status_filter:
            stmt = stmt.where(PaperOrder.status == status_filter.upper())
        if instrument_id:
            stmt = stmt.where(PaperOrder.instrument_id == instrument_id)
        if date_from:
            stmt = stmt.where(PaperOrder.created_at >= date_from)
        if date_to:
            stmt = stmt.where(PaperOrder.created_at <= date_to)
        stmt = stmt.order_by(PaperOrder.created_at.desc(), PaperOrder.id.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    # --- Trades ---

    async def list_trades_for_account(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        instrument_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[PaperTradeExecution]:
        stmt = select(PaperTradeExecution).where(
            PaperTradeExecution.account_id == account_id,
            PaperTradeExecution.user_id == user_id,
        )
        if instrument_id:
            stmt = stmt.where(PaperTradeExecution.instrument_id == instrument_id)
        if date_from:
            stmt = stmt.where(PaperTradeExecution.executed_at >= date_from)
        if date_to:
            stmt = stmt.where(PaperTradeExecution.executed_at <= date_to)
        stmt = stmt.order_by(PaperTradeExecution.executed_at.desc(), PaperTradeExecution.id.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    # --- Immutable Cash Ledger ---

    async def append_ledger_entry(self, entry: PaperCashLedgerEntry) -> PaperCashLedgerEntry:
        self._db.add(entry)
        await self._db.flush()
        return entry

    async def list_ledger_entries(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
        entry_type: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> list[PaperCashLedgerEntry]:
        stmt = select(PaperCashLedgerEntry).where(
            PaperCashLedgerEntry.account_id == account_id,
            PaperCashLedgerEntry.user_id == user_id,
        )
        if entry_type:
            stmt = stmt.where(PaperCashLedgerEntry.entry_type == entry_type.upper())
        if date_from:
            stmt = stmt.where(PaperCashLedgerEntry.created_at >= date_from)
        if date_to:
            stmt = stmt.where(PaperCashLedgerEntry.created_at <= date_to)
        stmt = stmt.order_by(PaperCashLedgerEntry.created_at.desc(), PaperCashLedgerEntry.id.desc())
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def sum_ledger_balance(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> Decimal:
        stmt = select(func.coalesce(func.sum(PaperCashLedgerEntry.amount), 0)).where(
            PaperCashLedgerEntry.account_id == account_id,
            PaperCashLedgerEntry.user_id == user_id,
        )
        raw = (await self._db.execute(stmt)).scalar_one()
        return Decimal(str(raw)).quantize(Decimal("0.0001"))

    # --- Reset helpers & Audit ---

    async def clear_active_trading_state(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[int, int, int]:
        """Remove active positions, orders, and trades on account reset (ledger & audits kept!)."""
        trades_res = await self._db.execute(
            delete(PaperTradeExecution).where(
                PaperTradeExecution.account_id == account_id,
                PaperTradeExecution.user_id == user_id,
            )
        )
        orders_res = await self._db.execute(
            delete(PaperOrder).where(
                PaperOrder.account_id == account_id,
                PaperOrder.user_id == user_id,
            )
        )
        positions_res = await self._db.execute(
            delete(PaperPosition).where(
                PaperPosition.account_id == account_id,
                PaperPosition.user_id == user_id,
            )
        )
        return (
            int(positions_res.rowcount or 0),
            int(orders_res.rowcount or 0),
            int(trades_res.rowcount or 0),
        )

    async def list_reset_audits(
        self,
        *,
        account_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> list[PaperAccountResetAudit]:
        stmt = (
            select(PaperAccountResetAudit)
            .where(
                PaperAccountResetAudit.account_id == account_id,
                PaperAccountResetAudit.user_id == user_id,
            )
            .order_by(PaperAccountResetAudit.reset_at.desc())
        )
        result = await self._db.execute(stmt)
        return list(result.scalars().all())
