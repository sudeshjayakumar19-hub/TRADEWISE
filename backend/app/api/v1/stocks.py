from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import (
    AuthContext,
    get_current_auth,
    get_optional_auth_context,
    get_stock_research_service,
    get_stock_workstation_service,
)
from app.schemas.stocks import (
    StockCompareResponse,
    StockFinancialStatementsResponse,
    StockFundamentalsResponse,
    StockMyActivityResponse,
    StockResearchResponse,
    StockWorkstationOverviewResponse,
)
from app.services.stock_research_service import StockResearchService
from app.services.stock_workstation_service import StockWorkstationService

router = APIRouter(prefix="/stocks", tags=["Stocks"])


@router.get(
    "/compare",
    response_model=StockCompareResponse,
    summary="Compare 2-4 equities strictly within the same market and currency",
)
async def compare_stocks(
    symbols: Annotated[str, Query(description="Comma-separated symbols (2-4)")],
    market: Annotated[str, Query(description="Market code: IN or US")],
    research_service: Annotated[StockResearchService, Depends(get_stock_research_service)],
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> StockCompareResponse:
    acting_email = auth_context.user.email if auth_context is not None else None
    sym_list = [s.strip() for s in symbols.split(",") if s.strip()]
    return await research_service.compare_stocks(
        symbols=sym_list,
        market=market,
        acting_user_email=acting_email,
    )


@router.get(
    "/{symbol}",
    response_model=StockWorkstationOverviewResponse,
    summary="Resolve a stock symbol and return authoritative workstation overview & provenance",
)
async def get_stock_workstation_overview(
    symbol: str,
    service: Annotated[StockWorkstationService, Depends(get_stock_workstation_service)],
    exchange: str | None = Query(default=None, max_length=16),
    market: str | None = Query(default=None, max_length=8),
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> StockWorkstationOverviewResponse:
    acting_email = auth_context.user.email if auth_context is not None else None
    return await service.get_workstation_overview(
        symbol_param=symbol,
        exchange=exchange,
        market=market,
        acting_user_email=acting_email,
    )


@router.get(
    "/{symbol}/fundamentals",
    response_model=StockFundamentalsResponse,
    summary="Get normalized company profile, latest & historical fundamental metrics & provenance",
)
async def get_stock_fundamentals(
    symbol: str,
    service: Annotated[StockWorkstationService, Depends(get_stock_workstation_service)],
    exchange: str | None = Query(default=None, max_length=16),
    market: str | None = Query(default=None, max_length=8),
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> StockFundamentalsResponse:
    acting_email = auth_context.user.email if auth_context is not None else None
    return await service.get_stock_fundamentals(
        symbol_param=symbol,
        exchange=exchange,
        market=market,
        acting_user_email=acting_email,
    )


@router.get(
    "/{symbol}/financials",
    response_model=StockFinancialStatementsResponse,
    summary="Get multi-period Income, Balance Sheet & Cash Flow statements with YoY/QoQ analysis",
)
async def get_stock_financials(
    symbol: str,
    service: Annotated[StockWorkstationService, Depends(get_stock_workstation_service)],
    statement: Literal["all", "income", "balance_sheet", "cash_flow"] = Query(default="all"),
    period_type: Literal["annual", "quarterly"] = Query(default="annual"),
    consolidation: Literal["consolidated", "standalone"] = Query(default="consolidated"),
    limit: int = Query(default=8, ge=1, le=12),
    exchange: str | None = Query(default=None, max_length=16),
    market: str | None = Query(default=None, max_length=8),
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> StockFinancialStatementsResponse:
    acting_email = auth_context.user.email if auth_context is not None else None
    return await service.get_stock_financials(
        symbol_param=symbol,
        statement=statement,
        period_type=period_type,
        consolidation=consolidation,
        limit=limit,
        exchange=exchange,
        market=market,
        acting_user_email=acting_email,
    )


@router.get(
    "/{symbol}/research",
    response_model=StockResearchResponse,
    summary="Get data-traceable non-advisory research synthesis, technical & valuation context",
)
async def get_stock_research(
    symbol: str,
    research_service: Annotated[StockResearchService, Depends(get_stock_research_service)],
    exchange: str | None = Query(default=None, max_length=16),
    market: str | None = Query(default=None, max_length=8),
    auth_context: Annotated[AuthContext | None, Depends(get_optional_auth_context)] = None,
) -> StockResearchResponse:
    acting_email = auth_context.user.email if auth_context is not None else None
    return await research_service.get_stock_research(
        symbol_param=symbol,
        exchange=exchange,
        market=market,
        acting_user_email=acting_email,
    )


@router.get(
    "/{symbol}/my-activity",
    response_model=StockMyActivityResponse,
    summary=(
        "Get strictly tenant-isolated watchlists, paper trading, journal & backtests for a stock"
    ),
)
async def get_stock_my_activity(
    symbol: str,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[StockWorkstationService, Depends(get_stock_workstation_service)],
    exchange: str | None = Query(default=None, max_length=16),
    market: str | None = Query(default=None, max_length=8),
) -> StockMyActivityResponse:
    return await service.get_my_activity(
        symbol_param=symbol,
        user_id=auth_context.user.id,
        exchange=exchange,
        market=market,
        acting_user_email=auth_context.user.email,
    )
