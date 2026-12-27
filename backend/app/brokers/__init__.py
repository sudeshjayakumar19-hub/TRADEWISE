"""Execution broker adapter interfaces (strictly paper-only in Phase 1)."""

from app.brokers.base import (
    ExecutionBrokerAdapter,
    ExecutionContext,
    ExecutionDecision,
    OrderOutcomeStatus,
    OrderSide,
    OrderType,
    ReferencePriceSnapshot,
)
from app.brokers.paper_broker import (
    PaperExecutionEngine,
    calculate_market_fill_price,
    calculate_simulated_fee,
    quantize_money,
    quantize_tick,
    validate_reference_price,
)

__all__ = [
    "ExecutionBrokerAdapter",
    "ExecutionContext",
    "ExecutionDecision",
    "OrderOutcomeStatus",
    "OrderSide",
    "OrderType",
    "PaperExecutionEngine",
    "ReferencePriceSnapshot",
    "calculate_market_fill_price",
    "calculate_simulated_fee",
    "quantize_money",
    "quantize_tick",
    "validate_reference_price",
]
