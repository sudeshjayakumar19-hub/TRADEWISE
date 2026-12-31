from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.providers.base import CandlePoint

IndicatorKey = Literal["sma", "ema", "rsi", "macd", "bbands", "vwap", "atr"]
IndicatorCategory = Literal["overlay", "oscillator"]


@dataclass(frozen=True, slots=True)
class IndicatorPoint:
    timestamp: datetime
    values: dict[str, float | None]


@dataclass(frozen=True, slots=True)
class IndicatorResult:
    key: IndicatorKey
    name: str
    category: IndicatorCategory
    parameters: dict[str, int | float]
    description: str
    series: list[IndicatorPoint]


INDICATOR_METADATA: dict[IndicatorKey, tuple[str, IndicatorCategory, str]] = {
    "sma": (
        "Simple Moving Average (SMA)",
        "overlay",
        (
            "Calculates the unweighted arithmetic mean of closing prices over a fixed number of "
            "historical bars to smooth short-term price fluctuations."
        ),
    ),
    "ema": (
        "Exponential Moving Average (EMA)",
        "overlay",
        (
            "Calculates a weighted moving average that assigns greater weight to more recent "
            "historical closing prices than older observations."
        ),
    ),
    "rsi": (
        "Relative Strength Index (RSI)",
        "oscillator",
        (
            "Oscillates between 0 and 100 by comparing the magnitude of recent historical price "
            "gains against recent historical price losses using Wilder smoothing."
        ),
    ),
    "macd": (
        "MACD (12, 26, 9)",
        "oscillator",
        (
            "Displays the difference between a 12-period EMA and a 26-period EMA (MACD line), "
            "a 9-period EMA of that difference (signal line), and their spread (histogram)."
        ),
    ),
    "bbands": (
        "Bollinger Bands (20, 2)",
        "overlay",
        (
            "Plots a 20-period simple moving average flanked by upper and lower bands placed "
            "two rolling standard deviations away to visualize historical price dispersion."
        ),
    ),
    "vwap": (
        "Volume-Weighted Average Price (VWAP)",
        "overlay",
        (
            "Measures the cumulative ratio of traded value (typical price multiplied by volume) "
            "to total volume across the displayed historical period."
        ),
    ),
    "atr": (
        "Average True Range (ATR 14)",
        "oscillator",
        (
            "Measures historical price volatility using Wilder smoothing over the True Range "
            "(largest of high-low, |high-previous close|, or |low-previous close|)."
        ),
    ),
}


def _round4(value: float) -> float:
    return round(value, 4)


def compute_sma(candles: list[CandlePoint], period: int = 20) -> IndicatorResult:
    closes = [float(c.close) for c in candles]
    series: list[IndicatorPoint] = []
    running_sum = 0.0

    for idx, candle in enumerate(candles):
        running_sum += closes[idx]
        if idx >= period:
            running_sum -= closes[idx - period]
        value = _round4(running_sum / period) if idx >= period - 1 else None
        series.append(IndicatorPoint(timestamp=candle.timestamp, values={"value": value}))

    name, category, description = INDICATOR_METADATA["sma"]
    return IndicatorResult(
        key="sma",
        name=name,
        category=category,
        parameters={"period": period},
        description=description,
        series=series,
    )


def _ema_values(values: list[float], period: int) -> list[float | None]:
    result: list[float | None] = [None] * len(values)
    if len(values) < period:
        return result

    multiplier = 2.0 / (period + 1.0)
    seed = sum(values[:period]) / period
    result[period - 1] = seed
    prev = seed
    for idx in range(period, len(values)):
        prev = (values[idx] - prev) * multiplier + prev
        result[idx] = prev
    return result


def compute_ema(candles: list[CandlePoint], period: int = 20) -> IndicatorResult:
    closes = [float(c.close) for c in candles]
    ema_vals = _ema_values(closes, period)
    series = [
        IndicatorPoint(
            timestamp=candle.timestamp,
            values={"value": _round4(val) if val is not None else None},
        )
        for candle, val in zip(candles, ema_vals, strict=True)
    ]
    name, category, description = INDICATOR_METADATA["ema"]
    return IndicatorResult(
        key="ema",
        name=name,
        category=category,
        parameters={"period": period},
        description=description,
        series=series,
    )


def compute_rsi(candles: list[CandlePoint], period: int = 14) -> IndicatorResult:
    closes = [float(c.close) for c in candles]
    n = len(closes)
    rsi_values: list[float | None] = [None] * n

    if n > period:
        gains: list[float] = []
        losses: list[float] = []
        for idx in range(1, period + 1):
            delta = closes[idx] - closes[idx - 1]
            gains.append(max(delta, 0.0))
            losses.append(max(-delta, 0.0))

        avg_gain = sum(gains) / period
        avg_loss = sum(losses) / period

        def _calc_rsi(g: float, loss: float) -> float:
            if loss == 0.0:
                return 100.0 if g > 0.0 else 50.0
            rs = g / loss
            return 100.0 - (100.0 / (1.0 + rs))

        rsi_values[period] = _round4(_calc_rsi(avg_gain, avg_loss))
        for idx in range(period + 1, n):
            delta = closes[idx] - closes[idx - 1]
            gain = max(delta, 0.0)
            loss = max(-delta, 0.0)
            avg_gain = ((avg_gain * (period - 1)) + gain) / period
            avg_loss = ((avg_loss * (period - 1)) + loss) / period
            rsi_values[idx] = _round4(_calc_rsi(avg_gain, avg_loss))

    series = [
        IndicatorPoint(timestamp=candle.timestamp, values={"value": val})
        for candle, val in zip(candles, rsi_values, strict=True)
    ]
    name, category, description = INDICATOR_METADATA["rsi"]
    return IndicatorResult(
        key="rsi",
        name=name,
        category=category,
        parameters={"period": period},
        description=description,
        series=series,
    )


def compute_macd(
    candles: list[CandlePoint],
    fast_period: int = 12,
    slow_period: int = 26,
    signal_period: int = 9,
) -> IndicatorResult:
    closes = [float(c.close) for c in candles]
    fast_ema = _ema_values(closes, fast_period)
    slow_ema = _ema_values(closes, slow_period)

    macd_raw: list[float | None] = [
        (f - s) if (f is not None and s is not None) else None
        for f, s in zip(fast_ema, slow_ema, strict=True)
    ]

    valid_macd_indices = [i for i, v in enumerate(macd_raw) if v is not None]
    valid_macd_values = [macd_raw[i] for i in valid_macd_indices if macd_raw[i] is not None]
    signal_subset = _ema_values(valid_macd_values, signal_period)

    signal_full: list[float | None] = [None] * len(candles)
    for idx_pos, sig_val in zip(valid_macd_indices, signal_subset, strict=True):
        signal_full[idx_pos] = sig_val

    series: list[IndicatorPoint] = []
    for candle, m_val, s_val in zip(candles, macd_raw, signal_full, strict=True):
        hist = (m_val - s_val) if (m_val is not None and s_val is not None) else None
        series.append(
            IndicatorPoint(
                timestamp=candle.timestamp,
                values={
                    "macd": _round4(m_val) if m_val is not None else None,
                    "signal": _round4(s_val) if s_val is not None else None,
                    "histogram": _round4(hist) if hist is not None else None,
                },
            )
        )

    name, category, description = INDICATOR_METADATA["macd"]
    return IndicatorResult(
        key="macd",
        name=name,
        category=category,
        parameters={
            "fast_period": fast_period,
            "slow_period": slow_period,
            "signal_period": signal_period,
        },
        description=description,
        series=series,
    )


def compute_bollinger_bands(
    candles: list[CandlePoint],
    period: int = 20,
    std_multiplier: float = 2.0,
) -> IndicatorResult:
    closes = [float(c.close) for c in candles]
    series: list[IndicatorPoint] = []

    for idx, candle in enumerate(candles):
        if idx < period - 1:
            series.append(
                IndicatorPoint(
                    timestamp=candle.timestamp,
                    values={"upper": None, "middle": None, "lower": None},
                )
            )
            continue

        window = closes[idx - period + 1 : idx + 1]
        mean = sum(window) / period
        variance = sum((x - mean) ** 2 for x in window) / period
        std_dev = math.sqrt(variance)

        series.append(
            IndicatorPoint(
                timestamp=candle.timestamp,
                values={
                    "upper": _round4(mean + std_multiplier * std_dev),
                    "middle": _round4(mean),
                    "lower": _round4(mean - std_multiplier * std_dev),
                },
            )
        )

    name, category, description = INDICATOR_METADATA["bbands"]
    return IndicatorResult(
        key="bbands",
        name=name,
        category=category,
        parameters={"period": period, "std_dev": std_multiplier},
        description=description,
        series=series,
    )


def compute_vwap(candles: list[CandlePoint]) -> IndicatorResult:
    cumulative_pv = 0.0
    cumulative_vol = 0.0
    series: list[IndicatorPoint] = []

    for candle in candles:
        typical_price = (float(candle.high) + float(candle.low) + float(candle.close)) / 3.0
        vol = float(candle.volume)
        cumulative_pv += typical_price * vol
        cumulative_vol += vol
        vwap_val = _round4(cumulative_pv / cumulative_vol) if cumulative_vol > 0 else None
        series.append(IndicatorPoint(timestamp=candle.timestamp, values={"value": vwap_val}))

    name, category, description = INDICATOR_METADATA["vwap"]
    return IndicatorResult(
        key="vwap",
        name=name,
        category=category,
        parameters={},
        description=description,
        series=series,
    )


def compute_atr(candles: list[CandlePoint], period: int = 14) -> IndicatorResult:
    n = len(candles)
    atr_values: list[float | None] = [None] * n
    if n > period:
        true_ranges: list[float] = []
        for idx in range(1, n):
            high = float(candles[idx].high)
            low = float(candles[idx].low)
            prev_close = float(candles[idx - 1].close)
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
            true_ranges.append(tr)
        if len(true_ranges) >= period:
            curr_atr = sum(true_ranges[:period]) / period
            atr_values[period] = _round4(curr_atr)
            for idx in range(period + 1, n):
                tr = true_ranges[idx - 1]
                curr_atr = ((curr_atr * (period - 1)) + tr) / period
                atr_values[idx] = _round4(curr_atr)

    series = [
        IndicatorPoint(timestamp=candle.timestamp, values={"value": val})
        for candle, val in zip(candles, atr_values, strict=True)
    ]
    name, category, description = INDICATOR_METADATA["atr"]
    return IndicatorResult(
        key="atr",
        name=name,
        category=category,
        parameters={"period": period},
        description=description,
        series=series,
    )


def compute_indicators(
    candles: list[CandlePoint],
    requested: list[IndicatorKey],
) -> list[IndicatorResult]:
    """Compute requested technical indicators on historical OHLCV bars without signals."""
    dispatch = {
        "sma": compute_sma,
        "ema": compute_ema,
        "rsi": compute_rsi,
        "macd": compute_macd,
        "bbands": compute_bollinger_bands,
        "vwap": compute_vwap,
        "atr": compute_atr,
    }
    seen: set[IndicatorKey] = set()
    results: list[IndicatorResult] = []
    for key in requested:
        if key in seen:
            continue
        seen.add(key)
        results.append(dispatch[key](candles))
    return results
