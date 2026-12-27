from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.brokers.base import ExecutionContext, ReferencePriceSnapshot
from app.brokers.paper_broker import (
    PaperExecutionEngine,
    calculate_market_fill_price,
    calculate_simulated_fee,
)


def _base_ctx(**overrides: object) -> ExecutionContext:
    now = datetime(2026, 1, 10, 12, 0, tzinfo=UTC)
    defaults: dict[str, object] = {
        "side": "BUY",
        "order_type": "MARKET",
        "quantity": Decimal("10"),
        "limit_price": None,
        "tick_size": Decimal("0.0500"),
        "available_cash": Decimal("50000.0000"),
        "available_shares": Decimal("0"),
        "avg_cost_price": Decimal("0.0000"),
        "simulated_fee_bps": Decimal("10.0000"),
        "simulated_flat_fee": Decimal("20.0000"),
        "simulated_slippage_bps": Decimal("5.0000"),
        "reference": ReferencePriceSnapshot(
            price=Decimal("1000.0000"),
            as_of=datetime(2025, 12, 19, 10, 0, tzinfo=UTC),
            price_source="tradewise_historical_sample_v1",
            is_sample=True,
            earliest_available=datetime(2025, 4, 1, 10, 0, tzinfo=UTC),
            latest_available=datetime(2025, 12, 19, 10, 0, tzinfo=UTC),
        ),
        "now": now,
    }
    defaults.update(overrides)
    return ExecutionContext(**defaults)  # type: ignore[arg-type]


def test_decimal_fee_and_slippage_precision() -> None:
    # 5 bps on 1000.00 = 0.50 (already on 0.05 tick)
    buy_px, buy_slip = calculate_market_fill_price(
        side="BUY",
        reference_price=Decimal("1000.0000"),
        slippage_bps=Decimal("5.0000"),
        tick_size=Decimal("0.0500"),
    )
    assert buy_px == Decimal("1000.5000")
    assert buy_slip == Decimal("0.5000")

    sell_px, sell_slip = calculate_market_fill_price(
        side="SELL",
        reference_price=Decimal("1000.0000"),
        slippage_bps=Decimal("5.0000"),
        tick_size=Decimal("0.0500"),
    )
    assert sell_px == Decimal("999.5000")
    assert sell_slip == Decimal("0.5000")

    # 10 bps on 10,005.00 = 10.0050 + 20.00 flat = 30.0050 (exact Decimal, zero float drift)
    fee = calculate_simulated_fee(
        gross_amount=Decimal("10005.0000"),
        fee_bps=Decimal("10.0000"),
        flat_fee=Decimal("20.0000"),
    )
    assert fee == Decimal("30.0050")


def test_limit_orders_never_violate_limit_price() -> None:
    engine = PaperExecutionEngine()

    # Buy Limit below reference -> PENDING with reserved cash
    pending_buy = engine.evaluate_order(
        _base_ctx(order_type="LIMIT", side="BUY", limit_price=Decimal("950.0000"))
    )
    assert pending_buy.status == "PENDING"
    assert pending_buy.reserved_cash_needed == Decimal("9529.5000")  # 9500 + (20 + 9.50)

    # Buy Limit above reference -> FILLED at ref_price (price improvement, <= limit)
    filled_buy = engine.evaluate_order(
        _base_ctx(order_type="LIMIT", side="BUY", limit_price=Decimal("1020.0000"))
    )
    assert filled_buy.status == "FILLED"
    assert filled_buy.executed_price == Decimal("1000.0000")
    assert filled_buy.executed_price <= Decimal("1020.0000")

    # Sell Limit above reference -> PENDING
    pending_sell = engine.evaluate_order(
        _base_ctx(
            order_type="LIMIT",
            side="SELL",
            limit_price=Decimal("1050.0000"),
            available_shares=Decimal("10"),
            avg_cost_price=Decimal("900.0000"),
        )
    )
    assert pending_sell.status == "PENDING"

    # Sell Limit below reference -> FILLED at ref_price (>= limit)
    filled_sell = engine.evaluate_order(
        _base_ctx(
            order_type="LIMIT",
            side="SELL",
            limit_price=Decimal("980.0000"),
            available_shares=Decimal("10"),
            avg_cost_price=Decimal("900.0000"),
        )
    )
    assert filled_sell.status == "FILLED"
    assert filled_sell.executed_price == Decimal("1000.0000")
    assert filled_sell.executed_price >= Decimal("980.0000")


def test_missing_stale_and_out_of_range_reference_prices_are_rejected() -> None:
    engine = PaperExecutionEngine()

    # Missing reference price
    missing = engine.evaluate_order(
        _base_ctx(
            reference=ReferencePriceSnapshot(
                price=None,
                as_of=None,
                price_source="missing",
                is_sample=True,
            )
        )
    )
    assert missing.status == "REJECTED"
    assert missing.rejection_reason and "REFERENCE_PRICE_UNAVAILABLE" in missing.rejection_reason

    # Stale non-sample reference price (> 900s old)
    now = datetime(2026, 1, 10, 12, 0, tzinfo=UTC)
    stale = engine.evaluate_order(
        _base_ctx(
            now=now,
            reference=ReferencePriceSnapshot(
                price=Decimal("1000.0000"),
                as_of=now - timedelta(minutes=30),
                price_source="future_delayed_feed",
                is_sample=False,
            ),
        )
    )
    assert stale.status == "REJECTED"
    assert stale.rejection_reason and "REFERENCE_PRICE_STALE" in stale.rejection_reason

    # Trading outside available historical sample date range
    out_of_range = engine.evaluate_order(
        _base_ctx(simulated_trade_date=datetime(2026, 1, 5, 10, 0, tzinfo=UTC))
    )
    assert out_of_range.status == "REJECTED"
    assert (
        out_of_range.rejection_reason
        and "OUTSIDE_HISTORICAL_DATA_RANGE" in out_of_range.rejection_reason
    )
