from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from app.providers.base import CandlePoint
from app.services.backtest.signals import CausalSignal

PRICE_Q = Decimal("0.0001")
MONEY_Q = Decimal("0.01")
PCT_Q = Decimal("0.01")
BPS_DIVISOR = Decimal("10000")
HUNDRED = Decimal("100")


def _q2(v: Decimal) -> Decimal:
    return v.quantize(MONEY_Q, rounding=ROUND_HALF_UP)


def _q4(v: Decimal) -> Decimal:
    return v.quantize(PRICE_Q, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class SimulatedBacktestTrade:
    trade_number: int
    entry_signal_time: datetime
    entry_time: datetime
    entry_reference_open: Decimal
    entry_price: Decimal
    entry_fee: Decimal
    entry_reason: str
    exit_signal_time: datetime
    exit_time: datetime
    exit_reference_price: Decimal
    exit_price: Decimal
    exit_fee: Decimal
    exit_reason: str
    quantity: int
    gross_pnl: Decimal
    total_fees: Decimal
    total_slippage: Decimal
    net_pnl: Decimal
    return_percent: Decimal
    holding_bars: int
    is_forced_final_exit: bool


@dataclass(frozen=True, slots=True)
class EquityCurveBar:
    timestamp: datetime
    equity: Decimal
    cash: Decimal
    position_value: Decimal
    drawdown_percent: Decimal
    close_price: Decimal


@dataclass(frozen=True, slots=True)
class SimulationOutput:
    trades: list[SimulatedBacktestTrade]
    equity_curve: list[EquityCurveBar]
    final_capital: Decimal
    bars_in_position: int
    total_evaluated_bars: int
    warnings: list[str]
    assumptions: list[str]


def run_deterministic_simulation(
    *,
    candles: list[CandlePoint],
    eval_start_index: int,
    signals: list[CausalSignal],
    initial_capital: Decimal,
    fee_bps: Decimal,
    flat_fee: Decimal,
    slippage_bps: Decimal,
) -> SimulationOutput:
    """Execute causal signals chronologically with Decimal accounting and next-candle OPEN fills.

    Core invariants:
    - A signal on bar ``i`` close executes strictly on bar ``i + 1`` OPEN (zero look-ahead).
    - Long-only whole shares (`ROUND_FLOOR`), zero leverage, zero negative cash.
    - Fees and slippage applied consistently on every entry and exit leg.
    - If still holding on the final candle, closes transparently at final candle CLOSE with
      exit slippage + fees so final capital reconciles cleanly.
    """
    signal_by_bar: dict[int, CausalSignal] = {}
    for sig in signals:
        # Keep first signal per bar (each strategy emits at most one action per bar).
        signal_by_bar.setdefault(sig.bar_index, sig)

    fee_rate = fee_bps / BPS_DIVISOR
    slip_rate = slippage_bps / BPS_DIVISOR

    cash = _q2(initial_capital)
    held_qty = 0
    entry_bar_idx: int | None = None
    entry_sig_time: datetime | None = None
    entry_fill_time: datetime | None = None
    entry_ref_open = Decimal("0")
    entry_fill_price = Decimal("0")
    entry_fee = Decimal("0")
    entry_slip_total = Decimal("0")
    entry_reason = ""

    pending_signal: CausalSignal | None = None
    trades: list[SimulatedBacktestTrade] = []
    equity_curve: list[EquityCurveBar] = []
    warnings: list[str] = []

    peak_equity = cash
    bars_in_position = 0
    last_bar_idx = len(candles) - 1

    for i in range(eval_start_index, len(candles)):
        bar = candles[i]

        # 1. Execute any pending signal from previous candle's close at THIS candle's OPEN
        if pending_signal is not None:
            if pending_signal.action == "BUY" and held_qty == 0:
                ref_open = _q4(bar.open)
                fill_price = _q4(ref_open * (Decimal("1") + slip_rate))
                cost_per_share = fill_price * (Decimal("1") + fee_rate)
                avail_for_shares = cash - flat_fee
                if avail_for_shares > 0 and cost_per_share > 0:
                    qty = int(
                        (avail_for_shares / cost_per_share).to_integral_value(rounding=ROUND_FLOOR)
                    )
                else:
                    qty = 0

                if qty >= 1:
                    gross_cost = _q2(fill_price * Decimal(qty))
                    fee_amt = _q2(flat_fee + (gross_cost * fee_rate))
                    total_debit = _q2(gross_cost + fee_amt)
                    # Guard against rounding pushing debit 1 cent over cash
                    while total_debit > cash and qty > 0:
                        qty -= 1
                        gross_cost = _q2(fill_price * Decimal(qty))
                        fee_amt = (
                            _q2(flat_fee + (gross_cost * fee_rate))
                            if qty > 0
                            else Decimal("0.00")
                        )
                        total_debit = _q2(gross_cost + fee_amt)

                    if qty >= 1:
                        cash = _q2(cash - total_debit)
                        held_qty = qty
                        entry_bar_idx = i
                        entry_sig_time = pending_signal.signal_time
                        entry_fill_time = bar.timestamp
                        entry_ref_open = ref_open
                        entry_fill_price = fill_price
                        entry_fee = fee_amt
                        entry_slip_total = _q2((fill_price - ref_open) * Decimal(qty))
                        entry_reason = pending_signal.reason
                    else:
                        warnings.append(
                            f"Skipped BUY on {bar.timestamp.date()}: insufficient cash after "
                            "fees/slippage for 1 whole share."
                        )
                else:
                    warnings.append(
                        f"Skipped BUY on {bar.timestamp.date()}: available cash ({cash}) "
                        f"insufficient to purchase 1 whole share at open ({fill_price})."
                    )

            elif pending_signal.action == "SELL" and held_qty > 0:
                ref_open = _q4(bar.open)
                fill_price = max(Decimal("0.0001"), _q4(ref_open * (Decimal("1") - slip_rate)))
                gross_proceeds = _q2(fill_price * Decimal(held_qty))
                exit_fee_amt = _q2(flat_fee + (gross_proceeds * fee_rate))
                net_proceeds = max(Decimal("0.00"), _q2(gross_proceeds - exit_fee_amt))
                cash = _q2(cash + net_proceeds)

                exit_slip_total = _q2((ref_open - fill_price) * Decimal(held_qty))
                gross_pnl = _q2((fill_price - entry_fill_price) * Decimal(held_qty))
                total_fees = _q2(entry_fee + exit_fee_amt)
                total_slip = _q2(entry_slip_total + exit_slip_total)
                net_pnl = _q2(gross_pnl - total_fees)
                invested = _q2((entry_fill_price * Decimal(held_qty)) + entry_fee)
                ret_pct = (
                    _q2((net_pnl / invested) * HUNDRED) if invested > 0 else Decimal("0.00")
                )

                assert entry_bar_idx is not None
                assert entry_sig_time is not None
                assert entry_fill_time is not None
                trades.append(
                    SimulatedBacktestTrade(
                        trade_number=len(trades) + 1,
                        entry_signal_time=entry_sig_time,
                        entry_time=entry_fill_time,
                        entry_reference_open=entry_ref_open,
                        entry_price=entry_fill_price,
                        entry_fee=entry_fee,
                        entry_reason=entry_reason,
                        exit_signal_time=pending_signal.signal_time,
                        exit_time=bar.timestamp,
                        exit_reference_price=ref_open,
                        exit_price=fill_price,
                        exit_fee=exit_fee_amt,
                        exit_reason=pending_signal.reason,
                        quantity=held_qty,
                        gross_pnl=gross_pnl,
                        total_fees=total_fees,
                        total_slippage=total_slip,
                        net_pnl=net_pnl,
                        return_percent=ret_pct,
                        holding_bars=max(1, i - entry_bar_idx),
                        is_forced_final_exit=False,
                    )
                )
                held_qty = 0
                entry_bar_idx = None

            pending_signal = None

        # Track whether capital is exposed on this bar
        if held_qty > 0:
            bars_in_position += 1

        # 2. Final candle liquidation if a position remains open at the end of the date window
        if i == last_bar_idx and held_qty > 0:
            ref_close = _q4(bar.close)
            fill_price = max(Decimal("0.0001"), _q4(ref_close * (Decimal("1") - slip_rate)))
            gross_proceeds = _q2(fill_price * Decimal(held_qty))
            exit_fee_amt = _q2(flat_fee + (gross_proceeds * fee_rate))
            net_proceeds = max(Decimal("0.00"), _q2(gross_proceeds - exit_fee_amt))
            cash = _q2(cash + net_proceeds)

            exit_slip_total = _q2((ref_close - fill_price) * Decimal(held_qty))
            gross_pnl = _q2((fill_price - entry_fill_price) * Decimal(held_qty))
            total_fees = _q2(entry_fee + exit_fee_amt)
            total_slip = _q2(entry_slip_total + exit_slip_total)
            net_pnl = _q2(gross_pnl - total_fees)
            invested = _q2((entry_fill_price * Decimal(held_qty)) + entry_fee)
            ret_pct = _q2((net_pnl / invested) * HUNDRED) if invested > 0 else Decimal("0.00")

            assert entry_bar_idx is not None
            assert entry_sig_time is not None
            assert entry_fill_time is not None
            trades.append(
                SimulatedBacktestTrade(
                    trade_number=len(trades) + 1,
                    entry_signal_time=entry_sig_time,
                    entry_time=entry_fill_time,
                    entry_reference_open=entry_ref_open,
                    entry_price=entry_fill_price,
                    entry_fee=entry_fee,
                    entry_reason=entry_reason,
                    exit_signal_time=bar.timestamp,
                    exit_time=bar.timestamp,
                    exit_reference_price=ref_close,
                    exit_price=fill_price,
                    exit_fee=exit_fee_amt,
                    exit_reason="Closed at final historical candle close (end of backtest window)",
                    quantity=held_qty,
                    gross_pnl=gross_pnl,
                    total_fees=total_fees,
                    total_slippage=total_slip,
                    net_pnl=net_pnl,
                    return_percent=ret_pct,
                    holding_bars=max(1, i - entry_bar_idx + 1),
                    is_forced_final_exit=True,
                )
            )
            warnings.append(
                "An open position remained on the final candle and was liquidated at the final "
                "historical close (with exit slippage & fees) to reconcile final capital."
            )
            held_qty = 0
            entry_bar_idx = None

        # 3. Record end-of-bar mark-to-market equity and drawdown
        pos_val = _q2(Decimal(held_qty) * _q4(bar.close)) if held_qty > 0 else Decimal("0.00")
        equity = _q2(cash + pos_val)
        if equity > peak_equity:
            peak_equity = equity
        dd_pct = (
            _q2(((peak_equity - equity) / peak_equity) * HUNDRED)
            if peak_equity > 0
            else Decimal("0.00")
        )
        equity_curve.append(
            EquityCurveBar(
                timestamp=bar.timestamp,
                equity=equity,
                cash=cash,
                position_value=pos_val,
                drawdown_percent=dd_pct,
                close_price=_q4(bar.close),
            )
        )

        # 4. Evaluate causal signal at THIS candle's CLOSE for NEXT candle's OPEN
        bar_sig = signal_by_bar.get(i)
        if bar_sig is not None:
            if i == last_bar_idx:
                if bar_sig.action == "BUY" and held_qty == 0:
                    warnings.append(
                        f"A BUY signal fired on the final candle ({bar.timestamp.date()}), "
                        "but was not executed because no subsequent candle exists."
                    )
            else:
                if (bar_sig.action == "BUY" and held_qty == 0) or (
                    bar_sig.action == "SELL" and held_qty > 0
                ):
                    pending_signal = bar_sig

    total_evaluated = len(candles) - eval_start_index
    final_capital = equity_curve[-1].equity if equity_curve else _q2(initial_capital)

    assumptions = [
        "Strictly causal signal evaluation: indicators at bar t use only closes from bars <= t.",
        "Next-candle execution: signals generated on bar t close execute at bar t+1 OPEN "
        "(zero look-ahead bias; signals on the final candle are unexecuted).",
        "Long-only whole-share equity sizing using Python Decimal arithmetic (no short selling, "
        "fractional shares, leverage, F&O, or negative cash balances).",
        f"Simulated transaction costs applied to every leg: {fee_bps} bps brokerage + "
        f"{flat_fee} flat fee per order + {slippage_bps} bps adverse slippage on OPEN/CLOSE fills.",
        "Overnight price gaps between bar t close and bar t+1 open are naturally reflected in "
        "the next-candle open execution price.",
        "Any position still open on the final historical candle is closed at the final candle "
        "CLOSE (with exit slippage and fees) and explicitly flagged in the trade ledger.",
    ]

    return SimulationOutput(
        trades=trades,
        equity_curve=equity_curve,
        final_capital=final_capital,
        bars_in_position=bars_in_position,
        total_evaluated_bars=total_evaluated,
        warnings=warnings,
        assumptions=assumptions,
    )
