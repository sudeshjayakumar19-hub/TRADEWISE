from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import (
    AuthContext,
    get_current_auth,
    get_paper_trading_service,
    require_csrf,
)
from app.schemas.trading import (
    CreatePaperAccountRequest,
    EvaluateOrdersResponse,
    PaperAccountResponse,
    PaperHoldingResponse,
    PaperLedgerResponse,
    PaperOrderResponse,
    PaperTradeExecutionResponse,
    PlacePaperOrderRequest,
    PortfolioSummaryResponse,
    ResetPaperAccountRequest,
    ResetPaperAccountResponse,
    UpdatePaperAccountConfigRequest,
)
from app.services.paper_trading_service import PaperTradingService

router = APIRouter(prefix="/paper", tags=["Paper Trading"])


@router.get(
    "/accounts",
    response_model=list[PaperAccountResponse],
    summary="List authenticated user's isolated India (INR) and US (USD) paper accounts",
)
async def list_paper_accounts(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
    market: Annotated[str | None, Query()] = None,
) -> list[PaperAccountResponse]:
    return await service.list_accounts(user_id=auth_context.user.id, market=market)


@router.post(
    "/accounts",
    response_model=PaperAccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and initialize a user-specific INR or USD paper trading account",
)
async def create_paper_account(
    payload: CreatePaperAccountRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> PaperAccountResponse:
    return await service.create_account(user_id=auth_context.user.id, payload=payload)


@router.get(
    "/accounts/{account_id}",
    response_model=PaperAccountResponse,
    summary="Get balances and configuration for an owned paper trading account",
)
async def get_paper_account(
    account_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> PaperAccountResponse:
    return await service.get_account(user_id=auth_context.user.id, account_id=account_id)


@router.patch(
    "/accounts/{account_id}/config",
    response_model=PaperAccountResponse,
    summary="Update simulated brokerage fees, slippage, or account name",
)
async def update_paper_account_config(
    account_id: uuid.UUID,
    payload: UpdatePaperAccountConfigRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> PaperAccountResponse:
    return await service.update_account_config(
        user_id=auth_context.user.id,
        account_id=account_id,
        payload=payload,
    )


@router.get(
    "/accounts/{account_id}/portfolio",
    response_model=PortfolioSummaryResponse,
    summary="Get simulated portfolio valuation, P&L, allocation, and ledger reconciliation",
)
async def get_paper_portfolio(
    account_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> PortfolioSummaryResponse:
    return await service.get_portfolio_summary(
        user_id=auth_context.user.id,
        account_id=account_id,
        acting_user_email=auth_context.user.email,
    )


@router.get(
    "/accounts/{account_id}/holdings",
    response_model=list[PaperHoldingResponse],
    summary="List current simulated equity holdings for an owned paper account",
)
async def list_paper_holdings(
    account_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> list[PaperHoldingResponse]:
    return await service.list_holdings(
        user_id=auth_context.user.id,
        account_id=account_id,
        acting_user_email=auth_context.user.email,
    )


@router.post(
    "/accounts/{account_id}/orders",
    response_model=PaperOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place a confirmed simulated long-only Market or Limit equity order",
)
async def place_paper_order(
    account_id: uuid.UUID,
    payload: PlacePaperOrderRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> PaperOrderResponse:
    return await service.place_order(
        user_id=auth_context.user.id,
        account_id=account_id,
        payload=payload,
        acting_user_email=auth_context.user.email,
    )


@router.get(
    "/accounts/{account_id}/orders",
    response_model=list[PaperOrderResponse],
    summary="List simulated orders with optional status, instrument, and date filters",
)
async def list_paper_orders(
    account_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    instrument_id: Annotated[uuid.UUID | None, Query()] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
) -> list[PaperOrderResponse]:
    return await service.list_orders(
        user_id=auth_context.user.id,
        account_id=account_id,
        status_filter=status_filter,
        instrument_id=instrument_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.post(
    "/accounts/{account_id}/orders/{order_id}/cancel",
    response_model=PaperOrderResponse,
    summary="Cancel a PENDING simulated limit order and release reserved funds/shares",
)
async def cancel_paper_order(
    account_id: uuid.UUID,
    order_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> PaperOrderResponse:
    return await service.cancel_order(
        user_id=auth_context.user.id,
        account_id=account_id,
        order_id=order_id,
    )


@router.post(
    "/accounts/{account_id}/orders/evaluate",
    response_model=EvaluateOrdersResponse,
    summary="Deterministically evaluate PENDING limit orders against valid reference prices",
)
async def evaluate_pending_paper_orders(
    account_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> EvaluateOrdersResponse:
    return await service.evaluate_pending_orders(
        user_id=auth_context.user.id,
        account_id=account_id,
        acting_user_email=auth_context.user.email,
    )


@router.get(
    "/accounts/{account_id}/trades",
    response_model=list[PaperTradeExecutionResponse],
    summary="List executed simulated trades with fees, slippage, and realized P&L",
)
async def list_paper_trades(
    account_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
    instrument_id: Annotated[uuid.UUID | None, Query()] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
) -> list[PaperTradeExecutionResponse]:
    return await service.list_trades(
        user_id=auth_context.user.id,
        account_id=account_id,
        instrument_id=instrument_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/accounts/{account_id}/ledger",
    response_model=PaperLedgerResponse,
    summary="Inspect immutable cash transaction ledger and exact reconciliation status",
)
async def get_paper_ledger(
    account_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
    entry_type: Annotated[str | None, Query()] = None,
    date_from: Annotated[datetime | None, Query()] = None,
    date_to: Annotated[datetime | None, Query()] = None,
) -> PaperLedgerResponse:
    return await service.get_ledger(
        user_id=auth_context.user.id,
        account_id=account_id,
        entry_type=entry_type,
        date_from=date_from,
        date_to=date_to,
    )


@router.post(
    "/accounts/{account_id}/reset",
    response_model=ResetPaperAccountResponse,
    summary="Explicitly reset paper account, restore virtual capital, and preserve audit trail",
)
async def reset_paper_account(
    account_id: uuid.UUID,
    payload: ResetPaperAccountRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PaperTradingService, Depends(get_paper_trading_service)],
) -> ResetPaperAccountResponse:
    return await service.reset_account(
        user_id=auth_context.user.id,
        account_id=account_id,
        payload=payload,
    )
