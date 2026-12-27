from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import AuthContext, get_backtest_service, get_current_auth, require_csrf
from app.schemas.backtest import (
    BacktestDetailResponse,
    BacktestInstrumentOption,
    BacktestSummaryResponse,
    CompareStrategiesRequest,
    CompareStrategiesResponse,
    MarketValue,
    RunBacktestRequest,
    StrategyDefinitionResponse,
    StrategyKeyValue,
)
from app.services.backtest.service import BacktestService

router = APIRouter(prefix="/backtest", tags=["Historical Strategy Backtesting"])


@router.get(
    "/instruments",
    response_model=list[BacktestInstrumentOption],
    summary="List historical equity instruments and exact available sample date ranges",
)
async def list_backtest_instruments(
    _auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[BacktestService, Depends(get_backtest_service)],
    market: Annotated[MarketValue | None, Query()] = None,
) -> list[BacktestInstrumentOption]:
    return await service.list_instruments(market=market)


@router.get(
    "/strategies",
    response_model=list[StrategyDefinitionResponse],
    summary="List supported predefined strategies, parameters, entry/exit rules, and explanations",
)
async def list_backtest_strategies(
    _auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[BacktestService, Depends(get_backtest_service)],
) -> list[StrategyDefinitionResponse]:
    return service.list_strategies()


@router.post(
    "/run",
    response_model=BacktestDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Validate parameters and run a deterministic historical strategy backtest",
)
async def run_historical_backtest(
    payload: RunBacktestRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[BacktestService, Depends(get_backtest_service)],
) -> BacktestDetailResponse:
    return await service.run_backtest(user_id=auth_context.user.id, payload=payload)


@router.post(
    "/compare",
    response_model=CompareStrategiesResponse,
    summary="Compare 2–4 strategies on the exact same instrument, date range, and cost assumptions",
)
async def compare_backtest_strategies(
    payload: CompareStrategiesRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[BacktestService, Depends(get_backtest_service)],
) -> CompareStrategiesResponse:
    return await service.compare_strategies(user_id=auth_context.user.id, payload=payload)


@router.get(
    "/runs",
    response_model=list[BacktestSummaryResponse],
    summary="List authenticated user's saved historical backtest runs",
)
async def list_saved_backtest_runs(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[BacktestService, Depends(get_backtest_service)],
    market: Annotated[MarketValue | None, Query()] = None,
    instrument_id: Annotated[uuid.UUID | None, Query()] = None,
    strategy_key: Annotated[StrategyKeyValue | None, Query()] = None,
) -> list[BacktestSummaryResponse]:
    return await service.list_saved_runs(
        user_id=auth_context.user.id,
        market=market,
        instrument_id=instrument_id,
        strategy_key=strategy_key,
    )


@router.get(
    "/runs/{run_id}",
    response_model=BacktestDetailResponse,
    summary="Retrieve full metrics, trades, equity curve, and chart markers for an owned run",
)
async def get_saved_backtest_run(
    run_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[BacktestService, Depends(get_backtest_service)],
) -> BacktestDetailResponse:
    return await service.get_saved_run(user_id=auth_context.user.id, run_id=run_id)


@router.delete(
    "/runs/{run_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned saved backtest run",
)
async def delete_saved_backtest_run(
    run_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[BacktestService, Depends(get_backtest_service)],
) -> Response:
    await service.delete_saved_run(user_id=auth_context.user.id, run_id=run_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
