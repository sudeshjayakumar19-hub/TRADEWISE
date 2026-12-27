from __future__ import annotations

from datetime import UTC, datetime

from app.core.config import Settings
from app.core.database import check_db_connection
from app.core.markets import MARKET_REGISTRY
from app.schemas.health import HealthResponse, ReadinessResponse


class HealthService:
    """Provides service liveness and database readiness telemetry."""

    def __init__(self, app_settings: Settings) -> None:
        self._settings = app_settings

    def get_liveness(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=self._settings.APP_NAME,
            version=self._settings.APP_VERSION,
            environment=self._settings.ENVIRONMENT,
            database_dialect=self._settings.database_dialect,
            markets_supported=[code.value for code in MARKET_REGISTRY],
            timestamp=datetime.now(UTC),
        )

    async def get_readiness(self) -> ReadinessResponse:
        db_ok = await check_db_connection()
        return ReadinessResponse(
            status="ready" if db_ok else "degraded",
            service=self._settings.APP_NAME,
            database_dialect=self._settings.database_dialect,
            database_connected=db_ok,
            timestamp=datetime.now(UTC),
        )
