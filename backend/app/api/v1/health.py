from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import get_health_service
from app.schemas.health import HealthResponse, ReadinessResponse
from app.services.health_service import HealthService

router = APIRouter(tags=["System"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service liveness check",
)
async def health_check(
    health_service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthResponse:
    return health_service.get_liveness()


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Service and database readiness check",
)
async def readiness_check(
    response: Response,
    health_service: Annotated[HealthService, Depends(get_health_service)],
) -> ReadinessResponse:
    readiness = await health_service.get_readiness()
    if not readiness.database_connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return readiness
