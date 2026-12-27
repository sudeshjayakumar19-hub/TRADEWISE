from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.providers.base import CandlePoint
from app.services.indicator_service import (
    compute_bollinger_bands,
    compute_ema,
    compute_indicators,
    compute_macd,
    compute_rsi,
    compute_sma,
    compute_vwap,
)


def _make_candles(closes: list[float], volume: int = 1000) -> list[CandlePoint]:
    base = datetime(2025, 1, 1, 10, 0, tzinfo=UTC)
    bars: list[CandlePoint] = []
    for idx, close in enumerate(closes):
        c = Decimal(str(close))
        bars.append(
            CandlePoint(
                timestamp=base + timedelta(days=idx),
                open=c,
                high=c + Decimal("2"),
                low=max(Decimal("1"), c - Decimal("2")),
                close=c,
                volume=volume + idx * 100,
            )
        )
    return bars


def test_sma_and_bollinger_bands_accuracy() -> None:
    candles = _make_candles([float(i) for i in range(10, 40)])  # 30 bars: 10..39
    sma = compute_sma(candles, period=5)
    assert sma.series[3].values["value"] is None
    assert sma.series[4].values["value"] == pytest.approx(12.0, rel=1e-4)  # avg(10..14)
    assert sma.series[-1].values["value"] == pytest.approx(37.0, rel=1e-4)  # avg(35..39)

    bb = compute_bollinger_bands(candles, period=5, std_multiplier=2.0)
    assert bb.series[3].values["middle"] is None
    last = bb.series[-1].values
    assert last["middle"] == pytest.approx(37.0, rel=1e-4)
    assert last["upper"] is not None and last["lower"] is not None
    assert last["upper"] > last["middle"] > last["lower"]


def test_ema_and_macd_consistency() -> None:
    candles = _make_candles([100.0 + (i * 1.5) + ((-1) ** i) * 2.0 for i in range(50)])
    ema = compute_ema(candles, period=10)
    assert ema.series[8].values["value"] is None
    assert ema.series[9].values["value"] is not None

    macd = compute_macd(candles, fast_period=12, slow_period=26, signal_period=9)
    assert macd.series[24].values["macd"] is None
    assert macd.series[25].values["macd"] is not None
    last = macd.series[-1].values
    assert last["macd"] is not None and last["signal"] is not None and last["histogram"] is not None
    assert last["histogram"] == pytest.approx(last["macd"] - last["signal"], abs=1e-3)


def test_rsi_bounds_and_monotonic_extremes() -> None:
    rising = _make_candles([100.0 + i for i in range(25)])
    rsi_up = compute_rsi(rising, period=14)
    assert rsi_up.series[13].values["value"] is None
    assert rsi_up.series[-1].values["value"] == pytest.approx(100.0, rel=1e-4)

    falling = _make_candles([200.0 - i for i in range(25)])
    rsi_down = compute_rsi(falling, period=14)
    assert rsi_down.series[-1].values["value"] == pytest.approx(0.0, abs=1e-4)

    mixed = _make_candles([100 + ((-1) ** i) * (i % 5 + 1) for i in range(30)])
    rsi_mixed = compute_rsi(mixed, period=14)
    for pt in rsi_mixed.series[14:]:
        val = pt.values["value"]
        assert val is not None and 0.0 <= val <= 100.0


def test_vwap_formula_and_educational_descriptions() -> None:
    candles = _make_candles([100.0, 110.0, 120.0], volume=1000)
    vwap = compute_vwap(candles)
    # Typical price equals close when high=close+2 and low=close-2
    expected = (100 * 1000 + 110 * 1100 + 120 * 1200) / (1000 + 1100 + 1200)
    assert vwap.series[-1].values["value"] == pytest.approx(expected, rel=1e-4)

    all_results = compute_indicators(
        _make_candles([100.0 + i for i in range(45)]),
        ["sma", "ema", "rsi", "macd", "bbands", "vwap"],
    )
    assert len(all_results) == 6
    for res in all_results:
        lowered = res.description.lower()
        assert "buy signal" not in lowered
        assert "sell signal" not in lowered
        assert "guaranteed" not in lowered
