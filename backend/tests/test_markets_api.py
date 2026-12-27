from __future__ import annotations

from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from scripts.seed_sample_data import seed_sample_market_data


async def test_india_and_us_market_overview_separation_and_provenance(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    in_res = await client.get("/api/v1/markets/IN/overview")
    assert in_res.status_code == 200
    in_data = in_res.json()
    assert in_data["market"] == "IN"
    assert in_data["currency"] == "INR"
    assert in_data["exchanges"] == ["NSE", "BSE"]
    assert in_data["provenance"]["is_sample"] is True
    assert in_data["provenance"]["data_mode"] == "SAMPLE"
    index_symbols_in = {item["symbol"] for item in in_data["indices"]}
    assert {"NIFTY50", "SENSEX"}.issubset(index_symbols_in)
    for section in in_data["exchange_sections"]:
        assert section["exchange"] in {"NSE", "BSE"}
        for inst in section["instruments"]:
            assert inst["market"] == "IN"
            assert inst["currency"] == "INR"

    us_res = await client.get("/api/v1/markets/US/overview")
    assert us_res.status_code == 200
    us_data = us_res.json()
    assert us_data["market"] == "US"
    assert us_data["currency"] == "USD"
    assert us_data["exchanges"] == ["NYSE", "NASDAQ"]
    assert us_data["provenance"]["is_sample"] is True
    index_symbols_us = {item["symbol"] for item in us_data["indices"]}
    assert {"SPX", "IXIC", "DJI"}.issubset(index_symbols_us)
    for section in us_data["exchange_sections"]:
        assert section["exchange"] in {"NYSE", "NASDAQ"}
        for inst in section["instruments"]:
            assert inst["market"] == "US"
            assert inst["currency"] == "USD"

    # Cross-market exchange filter rejected
    invalid_ex = await client.get("/api/v1/markets/IN/instruments?exchange=NASDAQ")
    assert invalid_ex.status_code == 422


async def test_historical_ohlcv_candles_and_indicators_endpoints(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await seed_sample_market_data(db_session)

    instruments = (await client.get("/api/v1/markets/IN/instruments?exchange=NSE")).json()
    reliance = next(item for item in instruments if item["symbol"] == "RELIANCE")

    for interval in ("1d", "1w", "1mo"):
        candles_res = await client.get(
            f"/api/v1/instruments/{reliance['id']}/candles?interval={interval}&range=6m"
        )
        assert candles_res.status_code == 200
        body = candles_res.json()
        assert body["symbol"] == "RELIANCE"
        assert body["currency"] == "INR"
        assert body["provenance"]["is_sample"] is True
        candles = body["candles"]
        assert len(candles) >= 3

        prev_time = 0
        for bar in candles:
            assert bar["time"] > prev_time
            prev_time = bar["time"]
            open_px, high_px, low_px, close_px = (
                Decimal(bar["open"]),
                Decimal(bar["high"]),
                Decimal(bar["low"]),
                Decimal(bar["close"]),
            )
            assert low_px <= open_px <= high_px
            assert low_px <= close_px <= high_px
            assert bar["volume"] >= 0

    ind_res = await client.get(
        f"/api/v1/instruments/{reliance['id']}/indicators"
        "?indicators=sma,ema,rsi,macd,bbands,vwap&interval=1d&range=6m"
    )
    assert ind_res.status_code == 200
    ind_body = ind_res.json()
    assert ind_body["provenance"]["is_sample"] is True
    keys = [item["key"] for item in ind_body["indicators"]]
    assert keys == ["sma", "ema", "rsi", "macd", "bbands", "vwap"]

    bad_ind = await client.get(
        f"/api/v1/instruments/{reliance['id']}/indicators?indicators=invalid_ind"
    )
    assert bad_ind.status_code == 422
