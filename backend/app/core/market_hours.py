from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from app.core.markets import MARKET_REGISTRY, MarketCode

MarketSessionStatus = Literal["OPEN", "CLOSED", "PRE_MARKET", "POST_MARKET", "HOLIDAY"]

_IST = ZoneInfo("Asia/Kolkata")
_ET = ZoneInfo("America/New_York")

# Curated major exchange holidays (representative 2025-2027 fixed & major annual closures).
# Commercial providers may also supply authoritative holiday calendars in later milestones.
_IN_HOLIDAYS: dict[date, str] = {
    date(2025, 1, 26): "Republic Day",
    date(2025, 2, 26): "Mahashivratri",
    date(2025, 3, 14): "Holi",
    date(2025, 3, 31): "Id-Ul-Fitr",
    date(2025, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
    date(2025, 4, 18): "Good Friday",
    date(2025, 5, 1): "Maharashtra Day",
    date(2025, 8, 15): "Independence Day",
    date(2025, 10, 2): "Mahatma Gandhi Jayanti",
    date(2025, 10, 21): "Diwali Laxmi Pujan",
    date(2025, 12, 25): "Christmas",
    date(2026, 1, 26): "Republic Day",
    date(2026, 3, 3): "Holi",
    date(2026, 4, 3): "Good Friday",
    date(2026, 4, 14): "Dr. Baba Saheb Ambedkar Jayanti",
    date(2026, 5, 1): "Maharashtra Day",
    date(2026, 8, 15): "Independence Day",
    date(2026, 10, 2): "Mahatma Gandhi Jayanti",
    date(2026, 11, 8): "Diwali",
    date(2026, 12, 25): "Christmas",
    date(2027, 1, 26): "Republic Day",
    date(2027, 8, 15): "Independence Day",
    date(2027, 10, 2): "Mahatma Gandhi Jayanti",
    date(2027, 12, 25): "Christmas",
}

_US_HOLIDAYS: dict[date, str] = {
    date(2025, 1, 1): "New Year's Day",
    date(2025, 1, 20): "Martin Luther King, Jr. Day",
    date(2025, 2, 17): "Presidents' Day",
    date(2025, 4, 18): "Good Friday",
    date(2025, 5, 26): "Memorial Day",
    date(2025, 6, 19): "Juneteenth National Independence Day",
    date(2025, 7, 4): "Independence Day",
    date(2025, 9, 1): "Labor Day",
    date(2025, 11, 27): "Thanksgiving Day",
    date(2025, 12, 25): "Christmas Day",
    date(2026, 1, 1): "New Year's Day",
    date(2026, 1, 19): "Martin Luther King, Jr. Day",
    date(2026, 2, 16): "Presidents' Day",
    date(2026, 4, 3): "Good Friday",
    date(2026, 5, 25): "Memorial Day",
    date(2026, 6, 19): "Juneteenth National Independence Day",
    date(2026, 7, 3): "Independence Day (Observed)",
    date(2026, 9, 7): "Labor Day",
    date(2026, 11, 26): "Thanksgiving Day",
    date(2026, 12, 25): "Christmas Day",
    date(2027, 1, 1): "New Year's Day",
    date(2027, 7, 5): "Independence Day (Observed)",
    date(2027, 12, 24): "Christmas Day (Observed)",
}


@dataclass(frozen=True, slots=True)
class MarketSessionInfo:
    """Exchange session state evaluated in the market's authoritative local timezone."""

    market: MarketCode
    status: MarketSessionStatus
    timezone: str
    local_time: datetime
    regular_hours: str
    is_trading_day: bool
    holiday_name: str | None = None


def get_market_session_info(
    market: MarketCode,
    *,
    now: datetime | None = None,
) -> MarketSessionInfo:
    """Evaluate OPEN/CLOSED/PRE_MARKET/POST_MARKET/HOLIDAY for IN (IST) or US (ET)."""
    utc_dt = (now or datetime.now(UTC)).astimezone(UTC)
    market_def = MARKET_REGISTRY[market]

    if market == MarketCode.IN:
        local_dt = utc_dt.astimezone(_IST)
        holidays = _IN_HOLIDAYS
        pre_open = time(9, 0)
        regular_open = time(9, 15)
        regular_close = time(15, 30)
        post_close = time(16, 0)
    else:
        local_dt = utc_dt.astimezone(_ET)
        holidays = _US_HOLIDAYS
        pre_open = time(4, 0)
        regular_open = time(9, 30)
        regular_close = time(16, 0)
        post_close = time(20, 0)

    local_date = local_dt.date()
    holiday_name = holidays.get(local_date)
    if holiday_name is not None:
        return MarketSessionInfo(
            market=market,
            status="HOLIDAY",
            timezone=market_def.timezone,
            local_time=local_dt,
            regular_hours=market_def.regular_hours,
            is_trading_day=False,
            holiday_name=holiday_name,
        )

    # Saturday (5) or Sunday (6)
    if local_dt.weekday() >= 5:
        return MarketSessionInfo(
            market=market,
            status="CLOSED",
            timezone=market_def.timezone,
            local_time=local_dt,
            regular_hours=market_def.regular_hours,
            is_trading_day=False,
            holiday_name=None,
        )

    clock = local_dt.time()
    if regular_open <= clock < regular_close:
        session_status: MarketSessionStatus = "OPEN"
    elif pre_open <= clock < regular_open:
        session_status = "PRE_MARKET"
    elif regular_close <= clock < post_close:
        session_status = "POST_MARKET"
    else:
        session_status = "CLOSED"

    return MarketSessionInfo(
        market=market,
        status=session_status,
        timezone=market_def.timezone,
        local_time=local_dt,
        regular_hours=market_def.regular_hours,
        is_trading_day=True,
        holiday_name=None,
    )
