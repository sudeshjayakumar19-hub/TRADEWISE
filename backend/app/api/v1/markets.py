from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import (
    AuthContext,
    get_market_service,
    get_optional_auth_context,
    get_stock_research_service,
)
from app.providers.base import CandleInterval, CandleRange
from app.schemas.market import (
    BatchQuotesResponse,
    CandleSeriesResponse,
    IndicatorsResponse,
    InstrumentSnapshotResponse,
    MarketOverviewResponse,
    MarketProvidersStatusResponse,
    QuoteSnapshotResponse,
)
from app.schemas.stocks import MarketScreenerResponse
from app.services.indicator_service import INDICATOR_METADATA, IndicatorKey
from app.services.market_service import MarketService
from app.services.stock_research_service import StockResearchService

router = APIRouter(tags=["Markets"])


def _acting_email(auth_context: AuthContext | None) -> str | None:
    return auth_context.user.email if auth_context is not None else None


@router.get(
    "/markets/providers/status",
    response_model=MarketProvidersStatusResponse,
    summary="Get secret-free market data provider status, session state, and licensing mode",
)
@router.get(
    "/markets/providers/health",
    response_model=MarketProvidersStatusResponse,
    summary="Get persisted market data provider health, latency, error counts & session status",
)
async def get_market_providers_status(
    market_service: Annotated[MarketService, Depends(get_market_service)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> MarketProvidersStatusResponse:
    return await market_service.get_providers_status(
        acting_user_email=_acting_email(auth_context),
    )


@router.get(
    "/markets/quotes/batch",
    response_model=BatchQuotesResponse,
    summary="Fetch cached & validated batch quotes for up to 50 instruments",
)
async def get_batch_quotes(
    market_service: Annotated[MarketService, Depends(get_market_service)],
    instrument_ids: Annotated[
        str,
        Query(description="Comma-separated list of instrument UUIDs (max 50)"),
    ],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> BatchQuotesResponse:
    raw_tokens = [token.strip() for token in instrument_ids.split(",") if token.strip()]
    if not raw_tokens:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="At least one instrument_id must be provided.",
        )
    parsed_ids: list[uuid.UUID] = []
    for token in raw_tokens:
        try:
            parsed_ids.append(uuid.UUID(token))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Invalid instrument UUID: '{token}'.",
            ) from exc
    return await market_service.get_quotes_batch(
        instrument_ids=parsed_ids,
        acting_user_email=_acting_email(auth_context),
    )


@router.get(
    "/markets/{market}/overview",
    response_model=MarketOverviewResponse,
    summary="Get India (IN) or US (US) market overview with benchmark indices & exchange sections",
)
async def get_market_overview(
    market: str,
    market_service: Annotated[MarketService, Depends(get_market_service)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> MarketOverviewResponse:
    return await market_service.get_market_overview(
        market_code=market,
        acting_user_email=_acting_email(auth_context),
    )


@router.get(
    "/markets/{market}/screener",
    response_model=MarketScreenerResponse,
    summary="Filter equities and compute sector breadth strictly within India (IN) or US (US)",
)
async def screen_market_equities(
    market: str,
    research_service: Annotated[StockResearchService, Depends(get_stock_research_service)],
    exchange: Annotated[str | None, Query(max_length=16)] = None,
    sector: Annotated[str | None, Query(max_length=80)] = None,
    q: Annotated[str | None, Query(max_length=64)] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    min_change_percent: Annotated[Decimal | None, Query()] = None,
    max_change_percent: Annotated[Decimal | None, Query()] = None,
    max_pe: Annotated[Decimal | None, Query(gt=0)] = None,
    min_roe: Annotated[Decimal | None, Query()] = None,
    sort_by: Annotated[str, Query(max_length=32)] = "market_cap",
    sort_dir: Annotated[str, Query(max_length=8)] = "desc",
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> MarketScreenerResponse:
    return await research_service.screen_market(
        market=market,
        exchange=exchange,
        sector=sector,
        query=q,
        min_price=min_price,
        max_price=max_price,
        min_change_percent=min_change_percent,
        max_change_percent=max_change_percent,
        max_pe=max_pe,
        min_roe=min_roe,
        sort_by=sort_by,
        sort_dir=sort_dir,
        acting_user_email=_acting_email(auth_context),
    )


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
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> list[InstrumentSnapshotResponse]:
    return await market_service.list_instruments(
        market_code=market,
        exchange=exchange,
        asset_class=asset_class,
        query=q,
        acting_user_email=_acting_email(auth_context),
    )


@router.get(
    "/instruments/{instrument_id}",
    response_model=InstrumentSnapshotResponse,
    summary="Get instrument snapshot routed to its authoritative IN or US market provider",
)
async def get_instrument(
    instrument_id: uuid.UUID,
    market_service: Annotated[MarketService, Depends(get_market_service)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> InstrumentSnapshotResponse:
    return await market_service.get_instrument(
        instrument_id=instrument_id,
        acting_user_email=_acting_email(auth_context),
    )


@router.get(
    "/instruments/{instrument_id}/quote",
    response_model=QuoteSnapshotResponse,
    summary="Get point-in-time instrument quote with full provenance transparency metadata",
)
async def get_instrument_quote(
    instrument_id: uuid.UUID,
    market_service: Annotated[MarketService, Depends(get_market_service)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> QuoteSnapshotResponse:
    return await market_service.get_quote(
        instrument_id=instrument_id,
        acting_user_email=_acting_email(auth_context),
    )


@router.get(
    "/instruments/{instrument_id}/candles",
    response_model=CandleSeriesResponse,
    summary="Get OHLCV candles with explicit provenance metadata",
)
async def get_instrument_candles(
    instrument_id: uuid.UUID,
    market_service: Annotated[MarketService, Depends(get_market_service)],
    interval: Annotated[CandleInterval, Query()] = "1d",
    range_code: Annotated[CandleRange, Query(alias="range")] = "6m",
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> CandleSeriesResponse:
    return await market_service.get_candles(
        instrument_id=instrument_id,
        interval=interval,
        range_code=range_code,
        acting_user_email=_acting_email(auth_context),
    )


@router.get(
    "/instruments/{instrument_id}/indicators",
    response_model=IndicatorsResponse,
    summary="Calculate technical indicators (SMA, EMA, RSI, MACD, BBands, VWAP)",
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
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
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
        acting_user_email=_acting_email(auth_context),
    )
