from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

SAMPLE_DATA_SOURCE = "tradewise_historical_sample_v1"
SAMPLE_DATASET_VERSION = "2025-H2-historical-demo-v1"
SAMPLE_DATASET_DISCLAIMER = (
    "Simulated historical demonstration dataset for educational charting and indicator learning. "
    "Not live, real-time, or licensed exchange market data."
)
# Fixed historical end date so sample candles are explicitly historical (never fake live ticks).
SAMPLE_END_DATE = date(2025, 12, 19)
SAMPLE_TRADING_DAYS = 180


@dataclass(frozen=True, slots=True)
class SampleInstrumentSpec:
    symbol: str
    exchange: str
    market: str
    currency: str
    name: str
    asset_class: str
    sector: str
    base_price: float
    annual_drift: float
    daily_volatility: float
    base_volume: int
    tick_size: Decimal
    isin: str | None = None
    upstox_instrument_key: str | None = None
    upstox_segment: str | None = None
    alpaca_symbol: str | None = None
    sec_cik: str | None = None


SAMPLE_INSTRUMENTS: tuple[SampleInstrumentSpec, ...] = (
    # --- Indian Market (INR · NSE & BSE) ---
    SampleInstrumentSpec(
        symbol="NIFTY50",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="NIFTY 50 Index",
        asset_class="INDEX",
        sector="Broad Market Index",
        base_price=23650.0,
        annual_drift=0.09,
        daily_volatility=0.0085,
        base_volume=285_000_000,
        tick_size=Decimal("0.0500"),
        isin=None,
        upstox_instrument_key="NSE_INDEX|Nifty 50",
        upstox_segment="NSE_INDEX",
    ),
    SampleInstrumentSpec(
        symbol="SENSEX",
        exchange="BSE",
        market="IN",
        currency="INR",
        name="BSE SENSEX Index",
        asset_class="INDEX",
        sector="Broad Market Index",
        base_price=77950.0,
        annual_drift=0.085,
        daily_volatility=0.0082,
        base_volume=115_000_000,
        tick_size=Decimal("0.0500"),
        isin=None,
        upstox_instrument_key="BSE_INDEX|SENSEX",
        upstox_segment="BSE_INDEX",
    ),
    SampleInstrumentSpec(
        symbol="RELIANCE",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="Reliance Industries Ltd",
        asset_class="EQUITY",
        sector="Energy & Conglomerate",
        base_price=1295.0,
        annual_drift=0.11,
        daily_volatility=0.0135,
        base_volume=9_200_000,
        tick_size=Decimal("0.0500"),
        isin="INE002A01018",
        upstox_instrument_key="NSE_EQ|INE002A01018",
        upstox_segment="NSE_EQ",
    ),
    SampleInstrumentSpec(
        symbol="TCS",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="Tata Consultancy Services Ltd",
        asset_class="EQUITY",
        sector="Information Technology",
        base_price=4020.0,
        annual_drift=0.08,
        daily_volatility=0.0120,
        base_volume=2_300_000,
        tick_size=Decimal("0.0500"),
        isin="INE467B01029",
        upstox_instrument_key="NSE_EQ|INE467B01029",
        upstox_segment="NSE_EQ",
    ),
    SampleInstrumentSpec(
        symbol="HDFCBANK",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="HDFC Bank Ltd",
        asset_class="EQUITY",
        sector="Financial Services",
        base_price=1710.0,
        annual_drift=0.10,
        daily_volatility=0.0115,
        base_volume=14_500_000,
        tick_size=Decimal("0.0500"),
        isin="INE040A01034",
        upstox_instrument_key="NSE_EQ|INE040A01034",
        upstox_segment="NSE_EQ",
    ),
    SampleInstrumentSpec(
        symbol="INFY",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="Infosys Ltd",
        asset_class="EQUITY",
        sector="Information Technology",
        base_price=1825.0,
        annual_drift=0.095,
        daily_volatility=0.0130,
        base_volume=6_400_000,
        tick_size=Decimal("0.0500"),
        isin="INE009A01021",
        upstox_instrument_key="NSE_EQ|INE009A01021",
        upstox_segment="NSE_EQ",
    ),
    SampleInstrumentSpec(
        symbol="ICICIBANK",
        exchange="NSE",
        market="IN",
        currency="INR",
        name="ICICI Bank Ltd",
        asset_class="EQUITY",
        sector="Financial Services",
        base_price=1260.0,
        annual_drift=0.12,
        daily_volatility=0.0125,
        base_volume=11_800_000,
        tick_size=Decimal("0.0500"),
        isin="INE090A01021",
        upstox_instrument_key="NSE_EQ|INE090A01021",
        upstox_segment="NSE_EQ",
    ),
    SampleInstrumentSpec(
        symbol="LT",
        exchange="BSE",
        market="IN",
        currency="INR",
        name="Larsen & Toubro Ltd",
        asset_class="EQUITY",
        sector="Infrastructure & Engineering",
        base_price=3580.0,
        annual_drift=0.105,
        daily_volatility=0.0130,
        base_volume=1_650_000,
        tick_size=Decimal("0.0500"),
        isin="INE018A01030",
        upstox_instrument_key="BSE_EQ|INE018A01030",
        upstox_segment="BSE_EQ",
    ),
    SampleInstrumentSpec(
        symbol="SBIN",
        exchange="BSE",
        market="IN",
        currency="INR",
        name="State Bank of India",
        asset_class="EQUITY",
        sector="Financial Services",
        base_price=825.0,
        annual_drift=0.11,
        daily_volatility=0.0150,
        base_volume=7_400_000,
        tick_size=Decimal("0.0500"),
        isin="INE062A01020",
        upstox_instrument_key="BSE_EQ|INE062A01020",
        upstox_segment="BSE_EQ",
    ),
    # --- US Market (USD · NYSE & NASDAQ) ---
    SampleInstrumentSpec(
        symbol="SPX",
        exchange="NYSE",
        market="US",
        currency="USD",
        name="S&P 500 Index",
        asset_class="INDEX",
        sector="Broad Market Index",
        base_price=5840.0,
        annual_drift=0.10,
        daily_volatility=0.0080,
        base_volume=3_850_000_000,
        tick_size=Decimal("0.0100"),
        isin=None,
        alpaca_symbol=None,  # Alpaca Stocks v2 API covers equities/ETFs, not cash indices
    ),
    SampleInstrumentSpec(
        symbol="IXIC",
        exchange="NASDAQ",
        market="US",
        currency="USD",
        name="NASDAQ Composite Index",
        asset_class="INDEX",
        sector="Technology-Heavy Index",
        base_price=18950.0,
        annual_drift=0.13,
        daily_volatility=0.0110,
        base_volume=5_120_000_000,
        tick_size=Decimal("0.0100"),
        isin=None,
        alpaca_symbol=None,
    ),
    SampleInstrumentSpec(
        symbol="DJI",
        exchange="NYSE",
        market="US",
        currency="USD",
        name="Dow Jones Industrial Average",
        asset_class="INDEX",
        sector="Blue-Chip Index",
        base_price=43200.0,
        annual_drift=0.08,
        daily_volatility=0.0075,
        base_volume=420_000_000,
        tick_size=Decimal("0.0100"),
        isin=None,
        alpaca_symbol=None,
    ),
    SampleInstrumentSpec(
        symbol="AAPL",
        exchange="NASDAQ",
        market="US",
        currency="USD",
        name="Apple Inc.",
        asset_class="EQUITY",
        sector="Consumer Technology",
        base_price=224.0,
        annual_drift=0.11,
        daily_volatility=0.0135,
        base_volume=48_500_000,
        tick_size=Decimal("0.0100"),
        isin="US0378331005",
        alpaca_symbol="AAPL",
        sec_cik="0000320193",
    ),
    SampleInstrumentSpec(
        symbol="MSFT",
        exchange="NASDAQ",
        market="US",
        currency="USD",
        name="Microsoft Corporation",
        asset_class="EQUITY",
        sector="Enterprise Software",
        base_price=418.0,
        annual_drift=0.12,
        daily_volatility=0.0130,
        base_volume=21_300_000,
        tick_size=Decimal("0.0100"),
        isin="US5949181045",
        alpaca_symbol="MSFT",
        sec_cik="0000789019",
    ),
    SampleInstrumentSpec(
        symbol="NVDA",
        exchange="NASDAQ",
        market="US",
        currency="USD",
        name="NVIDIA Corporation",
        asset_class="EQUITY",
        sector="Semiconductors",
        base_price=128.0,
        annual_drift=0.19,
        daily_volatility=0.0220,
        base_volume=245_000_000,
        tick_size=Decimal("0.0100"),
        isin="US67066G1040",
        alpaca_symbol="NVDA",
        sec_cik="0001045810",
    ),
    SampleInstrumentSpec(
        symbol="AMZN",
        exchange="NASDAQ",
        market="US",
        currency="USD",
        name="Amazon.com Inc.",
        asset_class="EQUITY",
        sector="Cloud & E-Commerce",
        base_price=204.0,
        annual_drift=0.14,
        daily_volatility=0.0160,
        base_volume=39_000_000,
        tick_size=Decimal("0.0100"),
        isin="US0231351067",
        alpaca_symbol="AMZN",
        sec_cik="0001018724",
    ),
    SampleInstrumentSpec(
        symbol="JPM",
        exchange="NYSE",
        market="US",
        currency="USD",
        name="JPMorgan Chase & Co.",
        asset_class="EQUITY",
        sector="Financial Services",
        base_price=232.0,
        annual_drift=0.115,
        daily_volatility=0.0125,
        base_volume=8_900_000,
        tick_size=Decimal("0.0100"),
        isin="US46625H1005",
        alpaca_symbol="JPM",
        sec_cik="0000019617",
    ),
    SampleInstrumentSpec(
        symbol="V",
        exchange="NYSE",
        market="US",
        currency="USD",
        name="Visa Inc.",
        asset_class="EQUITY",
        sector="Payments & Fintech",
        base_price=304.0,
        annual_drift=0.10,
        daily_volatility=0.0105,
        base_volume=6_100_000,
        tick_size=Decimal("0.0100"),
        isin="US92826C8394",
        alpaca_symbol="V",
        sec_cik="0001403161",
    ),
)


def _trading_weekdays(end_date: date, count: int) -> list[date]:
    days: list[date] = []
    cursor = end_date
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    days.reverse()
    return days


def _deterministic_unit_float(seed_key: str, index: int, channel: int) -> float:
    """Return a deterministic value in [-1.0, 1.0] without mutating global RNG state."""
    digest = hashlib.sha256(f"{seed_key}:{index}:{channel}".encode()).digest()
    raw = int.from_bytes(digest[:8], "big") / float(2**64 - 1)
    return (raw * 2.0) - 1.0


def _quantize_price(value: float, tick_size: Decimal) -> Decimal:
    raw = Decimal(str(max(value, float(tick_size))))
    steps = (raw / tick_size).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    quantized = max(tick_size, steps * tick_size)
    return quantized.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def generate_historical_sample_candles(spec: SampleInstrumentSpec) -> list[dict[str, object]]:
    """Build deterministic, valid historical daily OHLCV bars for demonstration & testing."""
    trading_days = _trading_weekdays(SAMPLE_END_DATE, SAMPLE_TRADING_DAYS)
    seed_key = f"{spec.exchange}:{spec.symbol}:{SAMPLE_DATASET_VERSION}"

    close_hour_utc = 10 if spec.market == "IN" else 21  # ~15:30 IST / ~16:00 ET
    daily_drift = spec.annual_drift / 252.0
    prev_close = spec.base_price

    candles: list[dict[str, object]] = []
    for idx, day in enumerate(trading_days):
        wave = 0.0025 * math.sin(idx / 9.5) + 0.0018 * math.cos(idx / 23.0)
        shock = _deterministic_unit_float(seed_key, idx, 1) * spec.daily_volatility
        gap = _deterministic_unit_float(seed_key, idx, 2) * (spec.daily_volatility * 0.35)

        open_px = prev_close * (1.0 + gap)
        close_px = max(float(spec.tick_size) * 2, open_px * (1.0 + daily_drift + wave + shock))

        upper_wick = abs(_deterministic_unit_float(seed_key, idx, 3)) * spec.daily_volatility * 0.85
        lower_wick = abs(_deterministic_unit_float(seed_key, idx, 4)) * spec.daily_volatility * 0.85

        high_px = max(open_px, close_px) * (1.0 + upper_wick)
        low_px = min(open_px, close_px) * max(0.5, 1.0 - lower_wick)

        q_open = _quantize_price(open_px, spec.tick_size)
        q_close = _quantize_price(close_px, spec.tick_size)
        q_high = max(_quantize_price(high_px, spec.tick_size), q_open, q_close)
        q_low = min(_quantize_price(low_px, spec.tick_size), q_open, q_close)

        vol_factor = 1.0 + 0.35 * _deterministic_unit_float(seed_key, idx, 5)
        abs_move_boost = 1.0 + min(0.8, abs(shock) / max(spec.daily_volatility, 0.001) * 0.3)
        volume = max(1000, int(spec.base_volume * vol_factor * abs_move_boost))

        bar_ts = datetime(day.year, day.month, day.day, close_hour_utc, 0, tzinfo=UTC)
        candles.append(
            {
                "interval": "1d",
                "timestamp": bar_ts,
                "open": q_open,
                "high": q_high,
                "low": q_low,
                "close": q_close,
                "volume": volume,
                "data_source": SAMPLE_DATA_SOURCE,
                "is_sample": True,
            }
        )
        prev_close = float(q_close)

    return candles
