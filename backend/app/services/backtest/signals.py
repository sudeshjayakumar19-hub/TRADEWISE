from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.providers.base import CandlePoint
from app.services.backtest.strategies import StrategyKey
from app.services.indicator_service import (
    compute_bollinger_bands,
    compute_ema,
    compute_rsi,
    compute_sma,
)

SignalAction = Literal["BUY", "SELL"]


@dataclass(frozen=True, slots=True)
class CausalSignal:
    """Signal generated strictly from candle closes up to and including bar_index."""

    bar_index: int
    signal_time: datetime
    action: SignalAction
    reason: str


def generate_causal_signals(
    *,
    candles: list[CandlePoint],
    strategy_key: StrategyKey,
    params: dict[str, int | float | str],
    eval_start_index: int,
) -> list[CausalSignal]:
    """Generate point-in-time signals using ONLY information up to each candle's close.

    Guarantees zero look-ahead bias: every indicator value at index ``i`` depends strictly
    on candles ``0..i``. Signals are emitted only for indices ``i >= eval_start_index``.
    """
    n = len(candles)
    if n == 0 or eval_start_index >= n:
        return []

    signals: list[CausalSignal] = []

    if strategy_key in ("sma_crossover", "ema_crossover"):
        fast_p = int(params["fast_period"])
        slow_p = int(params["slow_period"])
        label = "SMA" if strategy_key == "sma_crossover" else "EMA"
        if strategy_key == "sma_crossover":
            fast_res = compute_sma(candles, period=fast_p)
            slow_res = compute_sma(candles, period=slow_p)
        else:
            fast_res = compute_ema(candles, period=fast_p)
            slow_res = compute_ema(candles, period=slow_p)

        for i in range(max(1, eval_start_index), n):
            prev_f = fast_res.series[i - 1].values.get("value")
            prev_s = slow_res.series[i - 1].values.get("value")
            curr_f = fast_res.series[i].values.get("value")
            curr_s = slow_res.series[i].values.get("value")
            if prev_f is None or prev_s is None or curr_f is None or curr_s is None:
                continue

            if prev_f <= prev_s and curr_f > curr_s:
                signals.append(
                    CausalSignal(
                        bar_index=i,
                        signal_time=candles[i].timestamp,
                        action="BUY",
                        reason=(
                            f"Fast {label}({fast_p}) {curr_f:.2f} crossed above "
                            f"Slow {label}({slow_p}) {curr_s:.2f} at close"
                        ),
                    )
                )
            elif prev_f >= prev_s and curr_f < curr_s:
                signals.append(
                    CausalSignal(
                        bar_index=i,
                        signal_time=candles[i].timestamp,
                        action="SELL",
                        reason=(
                            f"Fast {label}({fast_p}) {curr_f:.2f} crossed below "
                            f"Slow {label}({slow_p}) {curr_s:.2f} at close"
                        ),
                    )
                )
        return signals

    if strategy_key == "rsi_threshold":
        period = int(params["period"])
        oversold = float(params["oversold"])
        overbought = float(params["overbought"])
        rsi_res = compute_rsi(candles, period=period)

        for i in range(max(0, eval_start_index), n):
            curr_rsi = rsi_res.series[i].values.get("value")
            if curr_rsi is None:
                continue
            if curr_rsi <= oversold:
                signals.append(
                    CausalSignal(
                        bar_index=i,
                        signal_time=candles[i].timestamp,
                        action="BUY",
                        reason=(
                            f"RSI({period}) closed at {curr_rsi:.2f} <= oversold "
                            f"threshold {oversold:.1f}"
                        ),
                    )
                )
            elif curr_rsi >= overbought:
                signals.append(
                    CausalSignal(
                        bar_index=i,
                        signal_time=candles[i].timestamp,
                        action="SELL",
                        reason=(
                            f"RSI({period}) closed at {curr_rsi:.2f} >= overbought "
                            f"threshold {overbought:.1f}"
                        ),
                    )
                )
        return signals

    if strategy_key == "bollinger_bands":
        period = int(params["period"])
        std_dev = float(params["std_dev"])
        exit_target = str(params["exit_target"])
        bb_res = compute_bollinger_bands(candles, period=period, std_multiplier=std_dev)

        for i in range(max(0, eval_start_index), n):
            vals = bb_res.series[i].values
            lower = vals.get("lower")
            middle = vals.get("middle")
            upper = vals.get("upper")
            if lower is None or middle is None or upper is None:
                continue
            close_val = float(candles[i].close)
            if close_val <= lower:
                signals.append(
                    CausalSignal(
                        bar_index=i,
                        signal_time=candles[i].timestamp,
                        action="BUY",
                        reason=(
                            f"Close {close_val:.2f} <= Lower Bollinger Band({period}, {std_dev}) "
                            f"{lower:.2f}"
                        ),
                    )
                )
            else:
                target_val = upper if exit_target == "upper_band" else middle
                target_label = "Upper Band" if exit_target == "upper_band" else "Middle SMA Band"
                if close_val >= target_val:
                    signals.append(
                        CausalSignal(
                            bar_index=i,
                            signal_time=candles[i].timestamp,
                            action="SELL",
                            reason=(
                                f"Close {close_val:.2f} >= {target_label}({period}) "
                                f"{target_val:.2f}"
                            ),
                        )
                    )
        return signals

    return signals
