from __future__ import annotations

import uuid
from decimal import ROUND_HALF_UP, Decimal

from app.brokers.base import ExecutionContext, ExecutionDecision, OrderSide, ReferencePriceSnapshot

ZERO = Decimal("0.0000")
BPS_DIVISOR = Decimal("10000")
MONEY_QUANT = Decimal("0.0001")


def quantize_money(value: Decimal) -> Decimal:
    """Round monetary Decimal values deterministically to 4 decimal places."""
    return value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def quantize_tick(price: Decimal, tick_size: Decimal) -> Decimal:
    """Round a price to the instrument's valid tick size (strictly >= tick_size)."""
    if tick_size <= ZERO:
        return quantize_money(price)
    steps = (price / tick_size).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    snapped = steps * tick_size
    if snapped < tick_size:
        snapped = tick_size
    return quantize_money(snapped)


def calculate_simulated_fee(
    *,
    gross_amount: Decimal,
    fee_bps: Decimal,
    flat_fee: Decimal,
) -> Decimal:
    """Compute simulated brokerage fee = flat_fee + gross_amount * (fee_bps / 10000)."""
    percentage_fee = (gross_amount * fee_bps) / BPS_DIVISOR
    return quantize_money(flat_fee + percentage_fee)


def calculate_market_fill_price(
    *,
    side: OrderSide,
    reference_price: Decimal,
    slippage_bps: Decimal,
    tick_size: Decimal,
) -> tuple[Decimal, Decimal]:
    """Compute deterministic market-order execution price including adverse simulated slippage.

    Returns (executed_price, per_unit_slippage_magnitude).
    """
    raw_slip = (reference_price * slippage_bps) / BPS_DIVISOR
    if raw_slip > ZERO and tick_size > ZERO:
        # Snap slippage increment to tick size so executed_price stays on a valid price tick.
        steps = (raw_slip / tick_size).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        slip_per_unit = quantize_money(steps * tick_size)
    else:
        slip_per_unit = quantize_money(raw_slip)

    if side == "BUY":
        executed = quantize_tick(reference_price + slip_per_unit, tick_size)
        effective_slip = quantize_money(max(ZERO, executed - reference_price))
    else:
        executed = quantize_tick(max(tick_size, reference_price - slip_per_unit), tick_size)
        effective_slip = quantize_money(max(ZERO, reference_price - executed))

    return executed, effective_slip


def validate_reference_price(
    reference: ReferencePriceSnapshot,
    *,
    now_ts: object,
    max_staleness_seconds: int,
    simulated_trade_date: object | None = None,
) -> str | None:
    """Validate reference price availability, freshness, and historical range boundaries."""
    from datetime import datetime

    if reference.is_stale:
        detail = reference.stale_reason or "Reference market price is stale."
        return f"REFERENCE_PRICE_STALE: {detail}"

    if reference.price is None or reference.price <= ZERO or reference.as_of is None:
        return "REFERENCE_PRICE_UNAVAILABLE: No valid reference market price is available."

    if simulated_trade_date is not None and isinstance(simulated_trade_date, datetime):
        if reference.earliest_available and simulated_trade_date < reference.earliest_available:
            return (
                "OUTSIDE_HISTORICAL_DATA_RANGE: Requested trade timestamp precedes available "
                "historical sample data."
            )
        if reference.latest_available and simulated_trade_date > reference.latest_available:
            return (
                "OUTSIDE_HISTORICAL_DATA_RANGE: Requested trade timestamp is beyond available "
                "historical sample data."
            )

    if not reference.is_sample and isinstance(now_ts, datetime):
        age_seconds = (now_ts - reference.as_of).total_seconds()
        if age_seconds > max_staleness_seconds:
            return (
                f"REFERENCE_PRICE_STALE: Reference price is {int(age_seconds)}s old "
                f"(max allowed: {max_staleness_seconds}s)."
            )

    return None


class PaperExecutionEngine:
    """Deterministic long-only equity paper execution adapter (zero real-money execution)."""

    broker_type: str = "PAPER"

    def evaluate_order(self, ctx: ExecutionContext) -> ExecutionDecision:
        """Deterministically decide FILLED, PENDING, or REJECTED using exact Decimal arithmetic."""
        if ctx.quantity <= ZERO or ctx.quantity != ctx.quantity.to_integral_value():
            return ExecutionDecision(
                status="REJECTED",
                rejection_reason=(
                    "INVALID_QUANTITY: Long-only equity quantity must be a whole number >= 1."
                ),
            )

        if ctx.order_type == "LIMIT" and (ctx.limit_price is None or ctx.limit_price <= ZERO):
            return ExecutionDecision(
                status="REJECTED",
                rejection_reason=(
                    "INVALID_LIMIT_PRICE: Limit orders require a positive limit price."
                ),
            )

        # Always require a valid, fresh reference price before evaluating execution.
        price_error = validate_reference_price(
            ctx.reference,
            now_ts=ctx.now,
            max_staleness_seconds=ctx.max_staleness_seconds,
            simulated_trade_date=ctx.simulated_trade_date,
        )
        if price_error is not None:
            return ExecutionDecision(status="REJECTED", rejection_reason=price_error)

        assert ctx.reference.price is not None
        ref_price = quantize_money(ctx.reference.price)

        if ctx.order_type == "MARKET":
            return self._evaluate_market_order(ctx, ref_price)
        return self._evaluate_limit_order(ctx, ref_price)

    def _evaluate_market_order(
        self,
        ctx: ExecutionContext,
        ref_price: Decimal,
    ) -> ExecutionDecision:
        executed_price, slip_per_unit = calculate_market_fill_price(
            side=ctx.side,
            reference_price=ref_price,
            slippage_bps=ctx.simulated_slippage_bps,
            tick_size=ctx.tick_size,
        )
        gross_amount = quantize_money(ctx.quantity * executed_price)
        fee = calculate_simulated_fee(
            gross_amount=gross_amount,
            fee_bps=ctx.simulated_fee_bps,
            flat_fee=ctx.simulated_flat_fee,
        )
        slippage_total = quantize_money(slip_per_unit * ctx.quantity)

        if ctx.side == "BUY":
            total_debit = quantize_money(gross_amount + fee)
            if ctx.available_cash < total_debit:
                return ExecutionDecision(
                    status="REJECTED",
                    rejection_reason=(
                        f"INSUFFICIENT_FUNDS: Available cash ({ctx.available_cash:.2f}) is below "
                        f"total cost ({total_debit:.2f}, including simulated fee {fee:.2f})."
                    ),
                )
            return ExecutionDecision(
                status="FILLED",
                executed_price=executed_price,
                gross_amount=gross_amount,
                simulated_fee=fee,
                simulated_slippage_total=slippage_total,
                net_amount=total_debit,
                simulated_realized_pnl=None,
                broker_order_ref=f"PAPER-{uuid.uuid4().hex[:12].upper()}",
            )

        # SELL MARKET (strictly long-only)
        if ctx.available_shares < ctx.quantity:
            return ExecutionDecision(
                status="REJECTED",
                rejection_reason=(
                    f"INSUFFICIENT_HOLDINGS: Available shares ({int(ctx.available_shares)}) "
                    f"below requested sell qty ({int(ctx.quantity)}). Short selling is disabled."
                ),
            )
        net_proceeds = quantize_money(gross_amount - fee)
        if net_proceeds < ZERO:
            return ExecutionDecision(
                status="REJECTED",
                rejection_reason=(
                    "FEE_EXCEEDS_PROCEEDS: Simulated brokerage fee exceeds gross sell proceeds."
                ),
            )
        realized_pnl = quantize_money(
            ((executed_price - ctx.avg_cost_price) * ctx.quantity) - fee
        )
        return ExecutionDecision(
            status="FILLED",
            executed_price=executed_price,
            gross_amount=gross_amount,
            simulated_fee=fee,
            simulated_slippage_total=slippage_total,
            net_amount=net_proceeds,
            simulated_realized_pnl=realized_pnl,
            broker_order_ref=f"PAPER-{uuid.uuid4().hex[:12].upper()}",
        )

    def _evaluate_limit_order(
        self,
        ctx: ExecutionContext,
        ref_price: Decimal,
    ) -> ExecutionDecision:
        assert ctx.limit_price is not None
        limit_price = quantize_money(ctx.limit_price)

        if ctx.side == "BUY":
            worst_case_gross = quantize_money(ctx.quantity * limit_price)
            worst_case_fee = calculate_simulated_fee(
                gross_amount=worst_case_gross,
                fee_bps=ctx.simulated_fee_bps,
                flat_fee=ctx.simulated_flat_fee,
            )
            reserve_needed = quantize_money(worst_case_gross + worst_case_fee)
            if ctx.available_cash < reserve_needed:
                return ExecutionDecision(
                    status="REJECTED",
                    rejection_reason=(
                        f"INSUFFICIENT_FUNDS: Available cash ({ctx.available_cash:.2f}) is below "
                        f"required limit reservation ({reserve_needed:.2f})."
                    ),
                )

            # Buy Limit fills ONLY if reference_price <= limit_price (never worse than limit).
            if ref_price <= limit_price:
                executed_price = min(limit_price, ref_price)
                gross_amount = quantize_money(ctx.quantity * executed_price)
                fee = calculate_simulated_fee(
                    gross_amount=gross_amount,
                    fee_bps=ctx.simulated_fee_bps,
                    flat_fee=ctx.simulated_flat_fee,
                )
                total_debit = quantize_money(gross_amount + fee)
                return ExecutionDecision(
                    status="FILLED",
                    executed_price=executed_price,
                    gross_amount=gross_amount,
                    simulated_fee=fee,
                    simulated_slippage_total=ZERO,
                    net_amount=total_debit,
                    simulated_realized_pnl=None,
                    reserved_cash_needed=ZERO,
                    broker_order_ref=f"PAPER-{uuid.uuid4().hex[:12].upper()}",
                )

            return ExecutionDecision(
                status="PENDING",
                reserved_cash_needed=reserve_needed,
            )

        # SELL LIMIT (strictly long-only)
        if ctx.available_shares < ctx.quantity:
            return ExecutionDecision(
                status="REJECTED",
                rejection_reason=(
                    f"INSUFFICIENT_HOLDINGS: Available shares ({int(ctx.available_shares)}) "
                    f"below requested sell qty ({int(ctx.quantity)}). Short selling is disabled."
                ),
            )

        # Sell Limit fills ONLY if reference_price >= limit_price (never worse than limit).
        if ref_price >= limit_price:
            executed_price = max(limit_price, ref_price)
            gross_amount = quantize_money(ctx.quantity * executed_price)
            fee = calculate_simulated_fee(
                gross_amount=gross_amount,
                fee_bps=ctx.simulated_fee_bps,
                flat_fee=ctx.simulated_flat_fee,
            )
            net_proceeds = quantize_money(gross_amount - fee)
            if net_proceeds < ZERO:
                return ExecutionDecision(
                    status="REJECTED",
                    rejection_reason=(
                    "FEE_EXCEEDS_PROCEEDS: Simulated brokerage fee exceeds gross sell proceeds."
                ),
                )
            realized_pnl = quantize_money(
                ((executed_price - ctx.avg_cost_price) * ctx.quantity) - fee
            )
            return ExecutionDecision(
                status="FILLED",
                executed_price=executed_price,
                gross_amount=gross_amount,
                simulated_fee=fee,
                simulated_slippage_total=ZERO,
                net_amount=net_proceeds,
                simulated_realized_pnl=realized_pnl,
                broker_order_ref=f"PAPER-{uuid.uuid4().hex[:12].upper()}",
            )

        return ExecutionDecision(status="PENDING")
