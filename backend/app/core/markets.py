from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class MarketCode(StrEnum):
    IN = "IN"
    US = "US"


class CurrencyCode(StrEnum):
    INR = "INR"
    USD = "USD"


@dataclass(frozen=True, slots=True)
class MarketDefinition:
    """Immutable metadata describing each supported financial market."""

    code: MarketCode
    name: str
    currency: CurrencyCode
    currency_symbol: str
    exchanges: tuple[str, ...]
    timezone: str
    regular_hours: str


MARKET_REGISTRY: dict[MarketCode, MarketDefinition] = {
    MarketCode.IN: MarketDefinition(
        code=MarketCode.IN,
        name="India",
        currency=CurrencyCode.INR,
        currency_symbol="₹",
        exchanges=("NSE", "BSE"),
        timezone="Asia/Kolkata",
        regular_hours="09:15–15:30 IST (Mon–Fri)",
    ),
    MarketCode.US: MarketDefinition(
        code=MarketCode.US,
        name="United States",
        currency=CurrencyCode.USD,
        currency_symbol="$",
        exchanges=("NYSE", "NASDAQ"),
        timezone="America/New_York",
        regular_hours="09:30–16:00 ET (Mon–Fri)",
    ),
}
