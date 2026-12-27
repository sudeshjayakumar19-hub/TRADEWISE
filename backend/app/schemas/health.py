from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Liveness response for GET /api/v1/health."""

    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: str
    database_dialect: str
    markets_supported: list[str] = Field(default_factory=lambda: ["IN", "US"])
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Readiness response for GET /api/v1/ready including database connectivity."""

    status: Literal["ready", "degraded"]
    service: str
    database_dialect: str
    database_connected: bool
    timestamp: datetime
