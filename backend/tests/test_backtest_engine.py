from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.providers.base import CandlePoint
from app.services.backtest.metrics import compute_backtest_metrics
from app.services.backtest.signals import CausalSignal, generate_causal_signals
from app.services.backtest.simulator import run_deterministic_simulation
from app.services.backtest.strategies import validate_strategy_params


def _make_candles(prices: list[tuple[str, str]]) -> list[CandlePoint]:
    """Build synthetic daily candles from (open, close) string pairs."""
    start = datetime(2025, 1, 2, 10, 0, tzinfo=UTC)
    out: list[CandlePoint] = []
    for idx, (op_s, cl_s) in enumerate(prices):
        op = Decimal(op_s)
        cl = Decimal(cl_s)
        hi = max(op, cl) + Decimal("2.00")
        lo = max(Decimal("1.00"), min(op, cl) - Decimal("2.00"))
        out.append(
            CandlePoint(
                timestamp=start + timedelta(days=idx),
                open=op,
                high=hi,
                low=lo,
                close=cl,
                volume=100_000,
            )
        )
    return out


def test_strategy_parameter_validation_rejects_impossible_configs() -> None:
    # Valid defaults
    p_sma = validate_strategy_params("sma_crossover", {"fast_period": 5, "slow_period": 20})
    assert p_sma == {"fast_period": 5, "slow_period": 20}

    # Fast >= Slow rejected
    with pytest.raises(HTTPException) as exc1:
        validate_strategy_params("sma_crossover", {"fast_period": 20, "slow_period": 20})
    assert exc1.value.status_code == 422

    # RSI oversold >= overbought rejected
    with pytest.raises(HTTPException) as exc2:
        validate_strategy_params("rsi_threshold", {"period": 14, "oversold": 45, "overbought": 45})
    assert exc2.value.status_code == 422

    # Unknown parameter rejected
    with pytest.raises(HTTPException) as exc3:
        validate_strategy_params("bollinger_bands", {"period": 20, "hack": 99})
    assert exc3.value.status_code == 422

    # Invalid Bollinger exit target rejected
    with pytest.raises(HTTPException) as exc4:
        validate_strategy_params("bollinger_bands", {"exit_target": "lower_band"})
    assert exc4.value.status_code == 422


def test_causal_signals_have_zero_lookahead_bias() -> None:
    """Mutating future candles after index k must NEVER alter signals at or before index k."""
    base_prices = [
        ("100", "100"),
        ("100", "99"),
        ("99", "98"),
        ("98", "97"),
        ("97", "96"),
        ("96", "101"),
        ("101", "106"),
        ("106", "112"),
        ("112", "115"),
        ("115", "110"),
        ("110", "102"),
        ("102", "95"),
        ("95", "92"),
        ("92", "98"),
        ("98", "108"),
    ]
    candles_original = _make_candles(base_prices)

    # Drastically modify candles AFTER index 9
    mutated_prices = list(base_prices)
    for j in range(10, len(mutated_prices)):
        mutated_prices[j] = ("500", "520")
    candles_mutated = _make_candles(mutated_prices)

    cutoff = 9
    for strat_key, params in [
        ("sma_crossover", {"fast_period": 2, "slow_period": 5}),
        ("ema_crossover", {"fast_period": 2, "slow_period": 5}),
        ("rsi_threshold", {"period": 5, "oversold": 35.0, "overbought": 65.0}),
        ("bollinger_bands", {"period": 5, "std_dev": 1.5, "exit_target": "middle_band"}),
    ]:
        sig_orig = [
            s
            for s in generate_causal_signals(
                candles=candles_original,
                strategy_key=strat_key,  # type: ignore[arg-type]
                params=params,
                eval_start_index=0,
            )
            if s.bar_index <= cutoff
        ]
        sig_mut = [
            s
            for s in generate_causal_signals(
                candles=candles_mutated,
                strategy_key=strat_key,  # type: ignore[arg-type]
                params=params,
                eval_start_index=0,
            )
            if s.bar_index <= cutoff
        ]
        assert sig_orig == sig_mut, f"Look-ahead leak detected in {strat_key}"


def test_next_candle_open_execution_decimal_accounting_and_exact_metrics() -> None:
    """Verify next-bar OPEN fills, Decimal fees/slippage, and independently computed metrics."""
    # 7 candles:
    # Bar 0: O=100, C=100 -> BUY signal fires at bar 0 close -> executes at Bar 1 OPEN (100)
    # Bar 1: O=100, C=110
    # Bar 2: O=115, C=120 -> SELL signal fires at bar 2 close -> executes at Bar 3 OPEN (120)
    # Bar 3: O=120, C=120 -> BUY signal fires at bar 3 close -> executes at Bar 4 OPEN (100)
    # Bar 4: O=100, C=95
    # Bar 5: O=90,  C=90  -> SELL signal fires at bar 5 close -> executes at Bar 6 OPEN (90)
    # Bar 6: O=90,  C=90  -> BUY signal fires on LAST candle -> MUST NOT execute!
    candles = _make_candles(
        [
            ("100", "100"),
            ("100", "110"),
            ("115", "120"),
            ("120", "120"),
            ("100", "95"),
            ("90", "90"),
            ("90", "90"),
        ]
    )
    signals = [
        CausalSignal(0, candles[0].timestamp, "BUY", "Signal 1 BUY"),
        CausalSignal(2, candles[2].timestamp, "SELL", "Signal 1 SELL"),
        CausalSignal(3, candles[3].timestamp, "BUY", "Signal 2 BUY"),
        CausalSignal(5, candles[5].timestamp, "SELL", "Signal 2 SELL"),
        CausalSignal(6, candles[6].timestamp, "BUY", "Final bar BUY (unexecutable)"),
    ]

    # Zero bps fee, $10 flat fee per leg, zero slippage for crisp hand-verified math:
    # Initial cash = 1000.00
    # Trade 1 BUY at bar 1 open = 100: floor((1000 - 10) / 100) = 9 shares.
    #   Cost = 900 + 10 = 910. Remaining cash = 90.00.
    # Trade 1 SELL at bar 3 open = 120: gross = 1080, fee = 10, net proceeds = 1070.
    #   Cash after Trade 1 = 90 + 1070 = 1160.00. Trade 1 Net PnL = (120-100)*9 - 20 = +160.00.
    # Trade 2 BUY at bar 4 open = 100: floor((1160 - 10) / 100) = 11 shares.
    #   Cost = 1100 + 10 = 1110. Remaining cash = 50.00.
    # Trade 2 SELL at bar 6 open = 90: gross = 990, fee = 10, net proceeds = 980.
    #   Cash after Trade 2 = 50 + 980 = 1030.00. Trade 2 Net PnL = (90-100)*11 - 20 = -130.00.
    # Final capital = 1030.00 (+3.00% return), Net PnL = +30.00 (160 - 130).
    # Win rate = 50.00%, Avg profit = 160.00, Avg loss = -130.00,
    # Profit factor = 160 / 130 = 1.23, Expectancy = 30 / 2 = 15.00, Total fees = 40.00.
    sim = run_deterministic_simulation(
        candles=candles,
        eval_start_index=0,
        signals=signals,
        initial_capital=Decimal("1000.00"),
        fee_bps=Decimal("0"),
        flat_fee=Decimal("10.00"),
        slippage_bps=Decimal("0"),
    )
    assert len(sim.trades) == 2
    t1, t2 = sim.trades
    assert t1.entry_signal_time == candles[0].timestamp
    assert t1.entry_time == candles[1].timestamp
    assert t1.entry_reference_open == Decimal("100.0000")
    assert t1.quantity == 9
    assert t1.exit_time == candles[3].timestamp
    assert t1.net_pnl == Decimal("160.00")

    assert t2.entry_time == candles[4].timestamp
    assert t2.quantity == 11
    assert t2.exit_time == candles[6].timestamp
    assert t2.net_pnl == Decimal("-130.00")
    assert any("final candle" in w.lower() for w in sim.warnings)

    metrics = compute_backtest_metrics(initial_capital=Decimal("1000.00"), sim=sim)
    assert metrics.final_capital == Decimal("1030.00")
    assert metrics.net_pnl == Decimal("30.00")
    assert metrics.total_return_percent == Decimal("3.00")
    assert metrics.total_trades == 2
    assert metrics.winning_trades == 1
    assert metrics.losing_trades == 1
    assert metrics.win_rate_percent == Decimal("50.00")
    assert metrics.average_profit == Decimal("160.00")
    assert metrics.average_loss == Decimal("-130.00")
    assert metrics.profit_factor == Decimal("1.23")
    assert metrics.average_rr == Decimal("1.23")
    assert metrics.expectancy_per_trade == Decimal("15.00")
    assert metrics.total_fees_and_slippage == Decimal("40.00")
    assert all(pt.cash >= Decimal("0.00") for pt in sim.equity_curve)


def test_insufficient_cash_skips_buy_and_open_position_closes_at_final_bar() -> None:
    candles = _make_candles([("500", "500"), ("500", "520"), ("520", "550")])
    signals = [CausalSignal(0, candles[0].timestamp, "BUY", "BUY trigger")]

    # Case A: cash too small for 1 whole share -> 0 trades, cash untouched, warning emitted
    sim_poor = run_deterministic_simulation(
        candles=candles,
        eval_start_index=0,
        signals=signals,
        initial_capital=Decimal("200.00"),
        fee_bps=Decimal("10"),
        flat_fee=Decimal("10"),
        slippage_bps=Decimal("5"),
    )
    assert len(sim_poor.trades) == 0
    assert sim_poor.final_capital == Decimal("200.00")
    assert any("insufficient" in w.lower() for w in sim_poor.warnings)

    # Case B: sufficient cash, no SELL signal -> forced exit at final candle close
    sim_open = run_deterministic_simulation(
        candles=candles,
        eval_start_index=0,
        signals=signals,
        initial_capital=Decimal("2000.00"),
        fee_bps=Decimal("0"),
        flat_fee=Decimal("0"),
        slippage_bps=Decimal("0"),
    )
    assert len(sim_open.trades) == 1
    assert sim_open.trades[0].is_forced_final_exit is True
    assert sim_open.trades[0].exit_price == Decimal("550.0000")
    assert sim_open.final_capital == Decimal("2200.00")
