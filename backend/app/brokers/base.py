from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal, Protocol

OrderSide = Literal["BUY", "SELL"]
OrderType = Literal["MARKET", "LIMIT"]
OrderOutcomeStatus = Literal["FILLED", "PENDING", "REJECTED"]


@dataclass(frozen=True, slots=True)
class ReferencePriceSnapshot:
    """Verified reference price snapshot used to evaluate a simulated paper order."""

    price: Decimal | None
    as_of: datetime | None
    price_source: str
    is_sample: bool
    earliest_available: datetime | None = None
    latest_available: datetime | None = None
    is_stale: bool = False
    stale_reason: str | None = None


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    """Immutable inputs required for deterministic order evaluation."""

    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    limit_price: Decimal | None
    tick_size: Decimal
    available_cash: Decimal
    available_shares: Decimal
    avg_cost_price: Decimal
    simulated_fee_bps: Decimal
    simulated_flat_fee: Decimal
    simulated_slippage_bps: Decimal
    reference: ReferencePriceSnapshot
    now: datetime
    max_staleness_seconds: int = 900
    simulated_trade_date: datetime | None = None


@dataclass(frozen=True, slots=True)
class ExecutionDecision:
    """Deterministic outcome returned by an ExecutionBrokerAdapter."""

    status: OrderOutcomeStatus
    rejection_reason: str | None = None
    executed_price: Decimal | None = None
    gross_amount: Decimal | None = None
    simulated_fee: Decimal | None = None
    simulated_slippage_total: Decimal | None = None
    net_amount: Decimal | None = None
    simulated_realized_pnl: Decimal | None = None
    reserved_cash_needed: Decimal = Decimal("0.0000")
    broker_order_ref: str | None = None


class ExecutionBrokerAdapter(Protocol):
    """Future-proof execution interface (Phase 1 binds strictly to PaperExecutionEngine)."""

    broker_type: str

    def evaluate_order(self, ctx: ExecutionContext) -> ExecutionDecision: ...
