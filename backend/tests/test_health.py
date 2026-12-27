from __future__ import annotations

from httpx import AsyncClient

from app.core.markets import MARKET_REGISTRY, CurrencyCode, MarketCode


async def test_health_endpoint_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "TRADEWISE API"
    assert payload["markets_supported"] == ["IN", "US"]
    assert payload["database_dialect"] in {"sqlite", "postgresql"}
    assert "timestamp" in payload


async def test_readiness_endpoint_verifies_database(client: AsyncClient) -> None:
    response = await client.get("/api/v1/ready")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["database_connected"] is True


async def test_security_headers_present(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_market_registry_separates_india_and_us_currencies() -> None:
    assert MARKET_REGISTRY[MarketCode.IN].currency == CurrencyCode.INR
    assert MARKET_REGISTRY[MarketCode.US].currency == CurrencyCode.USD
    assert MARKET_REGISTRY[MarketCode.IN].exchanges == ("NSE", "BSE")
    assert MARKET_REGISTRY[MarketCode.US].exchanges == ("NYSE", "NASDAQ")
