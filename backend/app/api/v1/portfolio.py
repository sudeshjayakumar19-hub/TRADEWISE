from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthContext, get_current_auth, get_portfolio_service, require_csrf
from app.schemas.portfolio import (
    AllocationTargetResponse,
    CreateInvestmentPlanRequest,
    CreateTrackedHoldingRequest,
    InvestmentPlanResponse,
    PortfolioAnalyticsResponse,
    SipProjectionRequest,
    SipProjectionResponse,
    TrackedHoldingResponse,
    UpdateInvestmentPlanProgressRequest,
    UpsertAllocationTargetRequest,
)
from app.services.portfolio_service import PortfolioAnalyticsService, calculate_sip_projection

router = APIRouter(prefix="/portfolio", tags=["Portfolio Analytics & Investment Planning"])


@router.get(
    "/analytics",
    response_model=PortfolioAnalyticsResponse,
    summary=(
        "Get currency-isolated portfolio dashboard, benchmark curve, allocation & risk analytics"
    ),
)
async def get_portfolio_analytics(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
    market: Annotated[str, Query(max_length=8)] = "IN",
    range_code: Annotated[str, Query(alias="range", max_length=8)] = "6m",
) -> PortfolioAnalyticsResponse:
    return await service.get_portfolio_analytics(
        user_id=auth_context.user.id,
        market=market,
        range_code=range_code,
        acting_user_email=auth_context.user.email,
    )


@router.post(
    "/sip/calculate",
    response_model=SipProjectionResponse,
    summary=(
        "Compute deterministic Decimal SIP & goal compounding projections "
        "(non-guaranteed estimates)"
    ),
)
async def calculate_sip_plan(
    payload: SipProjectionRequest,
) -> SipProjectionResponse:
    return calculate_sip_projection(payload)


@router.get(
    "/plans",
    response_model=list[InvestmentPlanResponse],
    summary="List authenticated user's saved SIP & goal investment plans",
)
async def list_investment_plans(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
    market: Annotated[str | None, Query(max_length=8)] = None,
) -> list[InvestmentPlanResponse]:
    return await service.list_investment_plans(
        user_id=auth_context.user.id,
        market=market,
    )


@router.post(
    "/plans",
    response_model=InvestmentPlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a user-isolated SIP & long-term goal investment plan",
)
async def create_investment_plan(
    payload: CreateInvestmentPlanRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
) -> InvestmentPlanResponse:
    return await service.create_investment_plan(
        user_id=auth_context.user.id,
        payload=payload,
    )


@router.patch(
    "/plans/{plan_id}",
    response_model=InvestmentPlanResponse,
    summary="Update actual invested & current value progress on an owned investment plan",
)
async def update_investment_plan_progress(
    plan_id: uuid.UUID,
    payload: UpdateInvestmentPlanProgressRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
) -> InvestmentPlanResponse:
    return await service.update_investment_plan_progress(
        user_id=auth_context.user.id,
        plan_id=plan_id,
        payload=payload,
    )


@router.delete(
    "/plans/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned investment plan",
)
async def delete_investment_plan(
    plan_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
) -> None:
    await service.delete_investment_plan(
        user_id=auth_context.user.id,
        plan_id=plan_id,
    )


@router.get(
    "/targets",
    response_model=list[AllocationTargetResponse],
    summary="List user-owned target allocation weights for rebalancing drift",
)
async def list_allocation_targets(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
    market: Annotated[str, Query(max_length=8)] = "IN",
) -> list[AllocationTargetResponse]:
    return await service.list_allocation_targets(
        user_id=auth_context.user.id,
        market=market,
    )


@router.post(
    "/targets",
    response_model=AllocationTargetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create or update a target allocation weight",
)
async def upsert_allocation_target(
    payload: UpsertAllocationTargetRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
) -> AllocationTargetResponse:
    return await service.upsert_allocation_target(
        user_id=auth_context.user.id,
        payload=payload,
    )


@router.delete(
    "/targets/{target_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned allocation target",
)
async def delete_allocation_target(
    target_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
) -> None:
    await service.delete_allocation_target(
        user_id=auth_context.user.id,
        target_id=target_id,
    )


@router.get(
    "/tracked-holdings",
    response_model=list[TrackedHoldingResponse],
    summary="List user's manually tracked holdings (strictly separated from paper accounts)",
)
async def list_tracked_holdings(
    auth_context: Annotated[AuthContext, Depends(get_current_auth)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
    market: Annotated[str | None, Query(max_length=8)] = None,
) -> list[TrackedHoldingResponse]:
    return await service.list_tracked_holdings(
        user_id=auth_context.user.id,
        market=market,
    )


@router.post(
    "/tracked-holdings",
    response_model=TrackedHoldingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a manual tracked holding (strictly separated from simulated paper accounts)",
)
async def create_tracked_holding(
    payload: CreateTrackedHoldingRequest,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
) -> TrackedHoldingResponse:
    return await service.create_tracked_holding(
        user_id=auth_context.user.id,
        payload=payload,
    )


@router.delete(
    "/tracked-holdings/{holding_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an owned manual tracked holding",
)
async def delete_tracked_holding(
    holding_id: uuid.UUID,
    auth_context: Annotated[AuthContext, Depends(require_csrf)],
    service: Annotated[PortfolioAnalyticsService, Depends(get_portfolio_service)],
) -> None:
    await service.delete_tracked_holding(
        user_id=auth_context.user.id,
        holding_id=holding_id,
    )
