from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.core.config import Settings
from app.core.market_hours import get_market_session_info
from app.core.markets import MARKET_REGISTRY, MarketCode
from app.models.market import Instrument
from app.providers.base import CandleInterval, CandlePoint, QuoteSnapshot

ZERO = Decimal("0")
MAX_FUTURE_CLOCK_SKEW_SECONDS = 300
VALID_INTERVALS: frozenset[str] = frozenset({"1m", "5m", "15m", "1h", "1d", "1w", "1mo"})


class MarketDataValidationError(ValueError):
    """Raised when an incoming quote or OHLCV candle violates integrity invariants."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


def _assert_positive_decimal(value: Decimal | None, field_name: str, *, required: bool) -> None:
    if value is None:
        if required:
            raise MarketDataValidationError(
                "MISSING_PRICE",
                f"Required price field '{field_name}' is missing.",
            )
        return
    if not isinstance(value, Decimal) or not value.is_finite():
        raise MarketDataValidationError(
            "INVALID_DECIMAL",
            f"Field '{field_name}' must be a finite Decimal value.",
        )
    if value <= ZERO:
        raise MarketDataValidationError(
            "NON_POSITIVE_PRICE",
            f"Field '{field_name}' must be strictly positive (got {value}).",
        )


def _assert_utc_timestamp(ts: datetime | None, field_name: str, *, now: datetime) -> datetime:
    if ts is None:
        raise MarketDataValidationError(
            "MISSING_TIMESTAMP",
            f"Timestamp field '{field_name}' is required.",
        )
    if ts.tzinfo is None or ts.utcoffset() is None:
        raise MarketDataValidationError(
            "NAIVE_TIMESTAMP",
            f"Timestamp field '{field_name}' must be timezone-aware.",
        )
    ts_utc = ts.astimezone(UTC)
    if ts_utc > now + timedelta(seconds=MAX_FUTURE_CLOCK_SKEW_SECONDS):
        raise MarketDataValidationError(
            "FUTURE_TIMESTAMP",
            f"Timestamp field '{field_name}' ({ts_utc.isoformat()}) exceeds allowed clock skew.",
        )
    return ts_utc


def validate_quote(
    quote: QuoteSnapshot,
    *,
    expected_instrument: Instrument,
    app_settings: Settings,
    now: datetime | None = None,
) -> QuoteSnapshot:
    """Strictly validate quote symbol, market/exchange/currency, prices, volume, and freshness.

    - Rejects malformed/invalid data by raising MarketDataValidationError.
    - Evaluates honest staleness against market session state and marks provenance.is_stale=True
      without silently inventing or replacing prices.
    """
    current = (now or datetime.now(UTC)).astimezone(UTC)

    # 1. Instrument & symbol identity
    if quote.instrument_id != expected_instrument.id:
        raise MarketDataValidationError(
            "INSTRUMENT_MISMATCH",
            f"Quote instrument_id '{quote.instrument_id}' does not match "
            f"expected '{expected_instrument.id}'.",
        )
    if not quote.symbol or quote.symbol.strip().upper() != expected_instrument.symbol.upper():
        raise MarketDataValidationError(
            "SYMBOL_MISMATCH",
            f"Quote symbol '{quote.symbol}' does not match expected "
            f"'{expected_instrument.symbol}'.",
        )

    # 2. Market, exchange, and currency lock
    market_code = MarketCode(expected_instrument.market)
    market_def = MARKET_REGISTRY[market_code]
    if quote.market != expected_instrument.market:
        raise MarketDataValidationError(
            "MARKET_MISMATCH",
            f"Quote market '{quote.market}' does not match '{expected_instrument.market}'.",
        )
    if quote.exchange != expected_instrument.exchange or quote.exchange not in market_def.exchanges:
        raise MarketDataValidationError(
            "EXCHANGE_MISMATCH",
            f"Quote exchange '{quote.exchange}' invalid for {expected_instrument.symbol} "
            f"(expected {expected_instrument.exchange}).",
        )
    if (
        quote.currency != expected_instrument.currency
        or quote.currency != market_def.currency.value
    ):
        raise MarketDataValidationError(
            "CURRENCY_MISMATCH",
            f"Quote currency '{quote.currency}' does not match '{expected_instrument.currency}'.",
        )

    # 3. Monetary price checks
    _assert_positive_decimal(quote.last_price, "last_price", required=True)
    _assert_positive_decimal(quote.previous_close, "previous_close", required=False)
    _assert_positive_decimal(quote.open_price, "open_price", required=False)
    _assert_positive_decimal(quote.high_price, "high_price", required=False)
    _assert_positive_decimal(quote.low_price, "low_price", required=False)
    _assert_positive_decimal(quote.bid_price, "bid_price", required=False)
    _assert_positive_decimal(quote.ask_price, "ask_price", required=False)

    if quote.high_price is not None and quote.low_price is not None:
        if quote.high_price < quote.low_price:
            raise MarketDataValidationError(
                "OHLC_INVERTED",
                f"Quote high ({quote.high_price}) cannot be below low ({quote.low_price}).",
            )
        if quote.open_price is not None and not (
            quote.low_price <= quote.open_price <= quote.high_price
        ):
            raise MarketDataValidationError(
                "OHLC_BOUNDS_INVALID",
                "Quote open price falls outside [low, high].",
            )
        if quote.last_price is not None and not (
            quote.low_price <= quote.last_price <= quote.high_price
        ):
            raise MarketDataValidationError(
                "OHLC_BOUNDS_INVALID",
                "Quote last_price falls outside [low, high].",
            )

    if (
        quote.bid_price is not None
        and quote.ask_price is not None
        and quote.ask_price < quote.bid_price
    ):
        raise MarketDataValidationError(
            "SPREAD_INVERTED",
            f"Ask price ({quote.ask_price}) cannot be below bid price ({quote.bid_price}).",
        )

    # 4. Non-negative volume
    if quote.volume is not None:
        if isinstance(quote.volume, bool) or not isinstance(quote.volume, int) or quote.volume < 0:
            raise MarketDataValidationError(
                "NEGATIVE_VOLUME",
                f"Quote volume must be a non-negative integer (got {quote.volume}).",
            )

    # 5. Timestamp & provenance consistency
    prov = quote.provenance
    quoted_at = _assert_utc_timestamp(prov.last_updated_at or prov.as_of, "as_of", now=current)

    if prov.is_sample and prov.data_mode != "SAMPLE":
        raise MarketDataValidationError(
            "PROVENANCE_CONTRADICTION",
            f"Sample data cannot declare data_mode='{prov.data_mode}'.",
        )
    if not prov.is_sample and prov.data_mode == "SAMPLE":
        raise MarketDataValidationError(
            "PROVENANCE_CONTRADICTION",
            "Non-sample data cannot declare data_mode='SAMPLE'.",
        )

    # 6. Mode-aware staleness check (never falsely flags closed-market last close as stale
    #    unless EOD age exceeds allowed holiday window; always flags stale open-session ticks)
    session_info = get_market_session_info(market_code, now=current)
    is_stale = prov.is_stale
    stale_reason = prov.stale_reason

    if not prov.is_sample:
        age_seconds = max(0.0, (current - quoted_at).total_seconds())
        if prov.data_mode == "REALTIME" and session_info.status == "OPEN":
            if age_seconds > app_settings.QUOTE_STALE_REALTIME_SECONDS:
                is_stale = True
                stale_reason = (
                    f"Stale real-time quote: {int(age_seconds)}s old during open session "
                    f"(threshold: {app_settings.QUOTE_STALE_REALTIME_SECONDS}s)."
                )
        elif prov.data_mode == "DELAYED" and session_info.status == "OPEN":
            if age_seconds > app_settings.QUOTE_STALE_DELAYED_SECONDS:
                is_stale = True
                stale_reason = (
                    f"Stale delayed quote: {int(age_seconds)}s old during open session "
                    f"(threshold: {app_settings.QUOTE_STALE_DELAYED_SECONDS}s)."
                )
        elif prov.data_mode == "EOD":
            if age_seconds > app_settings.QUOTE_STALE_EOD_SECONDS:
                is_stale = True
                stale_reason = (
                    f"Stale EOD quote: {int(age_seconds)}s old "
                    f"(threshold: {app_settings.QUOTE_STALE_EOD_SECONDS}s)."
                )
        elif prov.data_mode == "UNAVAILABLE":
            is_stale = True
            stale_reason = stale_reason or "Market data currently unavailable from provider."

    normalized_prov = replace(
        prov,
        as_of=quoted_at,
        last_updated_at=quoted_at,
        fetched_at=prov.fetched_at or current,
        exchange=expected_instrument.exchange,
        currency=expected_instrument.currency,
        market_status=session_info.status,
        is_stale=is_stale,
        stale_reason=stale_reason,
    )
    return replace(quote, provenance=normalized_prov)


def validate_candle(
    candle: CandlePoint,
    *,
    interval: CandleInterval,
    now: datetime | None = None,
) -> CandlePoint:
    """Validate OHLCV bounds, positive prices, non-negative volume, and UTC timestamp."""
    if interval not in VALID_INTERVALS:
        raise MarketDataValidationError("INVALID_INTERVAL", f"Unsupported interval '{interval}'.")

    current = (now or datetime.now(UTC)).astimezone(UTC)
    ts_utc = _assert_utc_timestamp(candle.timestamp, "timestamp", now=current)

    _assert_positive_decimal(candle.open, "open", required=True)
    _assert_positive_decimal(candle.high, "high", required=True)
    _assert_positive_decimal(candle.low, "low", required=True)
    _assert_positive_decimal(candle.close, "close", required=True)

    if candle.high < candle.low:
        raise MarketDataValidationError(
            "OHLC_INVERTED",
            f"Candle high ({candle.high}) < low ({candle.low}) at {ts_utc.isoformat()}.",
        )
    if candle.high < max(candle.open, candle.close):
        raise MarketDataValidationError(
            "OHLC_HIGH_BOUNDS",
            f"Candle high ({candle.high}) < max(open, close) at {ts_utc.isoformat()}.",
        )
    if candle.low > min(candle.open, candle.close):
        raise MarketDataValidationError(
            "OHLC_LOW_BOUNDS",
            f"Candle low ({candle.low}) > min(open, close) at {ts_utc.isoformat()}.",
        )

    if isinstance(candle.volume, bool) or not isinstance(candle.volume, int) or candle.volume < 0:
        raise MarketDataValidationError(
            "NEGATIVE_VOLUME",
            f"Candle volume must be non-negative integer (got {candle.volume}).",
        )

    return CandlePoint(
        timestamp=ts_utc,
        open=candle.open,
        high=candle.high,
        low=candle.low,
        close=candle.close,
        volume=candle.volume,
    )
