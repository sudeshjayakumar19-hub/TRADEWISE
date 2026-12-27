from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_risk_calculator_service
from app.schemas.risk_calculator import (
    RiskCalculationRequest,
    RiskCalculationResponse,
    RiskWorkedExampleResponse,
)
from app.services.risk_calculator_service import RiskCalculatorService

router = APIRouter(prefix="/risk-calculator", tags=["Risk Management Calculator"])


@router.post(
    "/calculate",
    response_model=RiskCalculationResponse,
    summary="Calculate Decimal-accurate long-only equity position size and risk metrics",
)
async def calculate_position_risk(
    payload: RiskCalculationRequest,
    service: Annotated[RiskCalculatorService, Depends(get_risk_calculator_service)],
) -> RiskCalculationResponse:
    return service.calculate(payload)


@router.get(
    "/examples",
    response_model=list[RiskWorkedExampleResponse],
    summary="Retrieve worked INR (India) and USD (US) position-sizing examples",
)
async def list_worked_examples(
    service: Annotated[RiskCalculatorService, Depends(get_risk_calculator_service)],
) -> list[RiskWorkedExampleResponse]:
    return service.get_worked_examples()
