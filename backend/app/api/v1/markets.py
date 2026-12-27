from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_market_service
from app.providers.base import CandleInterval, CandleRange
from app.schemas.market import (
    CandleSeriesResponse,
    IndicatorsResponse,
    InstrumentSnapshotResponse,
    MarketOverviewResponse,
)
from app.services.indicator_service import INDICATOR_METADATA, IndicatorKey
from app.services.market_service import MarketService

router = APIRouter(tags=["Markets"])


@router.get(
    "/markets/{market}/overview",
    response_model=MarketOverviewResponse,
    summary="Get India (IN) or US (US) market overview with benchmark indices & exchange sections",
)
async def get_market_overview(
    market: str,
    market_service: Annotated[MarketService, Depends(get_market_service)],
) -> MarketOverviewResponse:
    return await market_service.get_market_overview(market_code=market)


@router.get(
    "/markets/{market}/instruments",
    response_model=list[InstrumentSnapshotResponse],
    summary="List or search instruments strictly within the specified market (IN or US)",
)
async def list_market_instruments(
    market: str,
    market_service: Annotated[MarketService, Depends(get_market_service)],
    exchange: str | None = Query(default=None),
    asset_class: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=64),
) -> list[InstrumentSnapshotResponse]:
    return await market_service.list_instruments(
        market_code=market,
        exchange=exchange,
        asset_class=asset_class,
        query=q,
    )


@router.get(
    "/instruments/{instrument_id}",
    response_model=InstrumentSnapshotResponse,
    summary="Get historical sample snapshot for a single instrument",
)
async def get_instrument(
    instrument_id: uuid.UUID,
    market_service: Annotated[MarketService, Depends(get_market_service)],
) -> InstrumentSnapshotResponse:
    return await market_service.get_instrument(instrument_id=instrument_id)


@router.get(
    "/instruments/{instrument_id}/candles",
    response_model=CandleSeriesResponse,
    summary="Get historical OHLCV candles with explicit provenance metadata",
)
async def get_instrument_candles(
    instrument_id: uuid.UUID,
    market_service: Annotated[MarketService, Depends(get_market_service)],
    interval: Annotated[CandleInterval, Query()] = "1d",
    range_code: Annotated[CandleRange, Query(alias="range")] = "6m",
) -> CandleSeriesResponse:
    return await market_service.get_candles(
        instrument_id=instrument_id,
        interval=interval,
        range_code=range_code,
    )


@router.get(
    "/instruments/{instrument_id}/indicators",
    response_model=IndicatorsResponse,
    summary="Calculate historical technical indicators (SMA, EMA, RSI, MACD, BBands, VWAP)",
)
async def get_instrument_indicators(
    instrument_id: uuid.UUID,
    market_service: Annotated[MarketService, Depends(get_market_service)],
    indicators: Annotated[
        str,
        Query(description="Comma-separated indicator keys: sma,ema,rsi,macd,bbands,vwap"),
    ] = "sma,ema,rsi,macd,bbands,vwap",
    interval: Annotated[CandleInterval, Query()] = "1d",
    range_code: Annotated[CandleRange, Query(alias="range")] = "6m",
) -> IndicatorsResponse:
    raw_keys = [token.strip().lower() for token in indicators.split(",") if token.strip()]
    if not raw_keys:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one indicator key must be specified.",
        )

    valid_keys: list[IndicatorKey] = []
    for key in raw_keys:
        if key not in INDICATOR_METADATA:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Unsupported indicator '{key}'. Valid options: "
                    f"{', '.join(INDICATOR_METADATA.keys())}."
                ),
            )
        valid_keys.append(key)  # type: ignore[arg-type]

    return await market_service.get_indicators(
        instrument_id=instrument_id,
        requested=valid_keys,
        interval=interval,
        range_code=range_code,
    )
