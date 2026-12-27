from __future__ import annotations

import logging
from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.markets import MarketCode
from app.providers.base import ProviderHealthReport, ProviderHealthStatus, StreamConnectionState
from app.providers.engine import MarketDataEngine
from app.repositories.market_data_ops_repo import MarketDataOpsRepository

logger = logging.getLogger(__name__)


class ProviderHealthService:
    """Persists and reads secret-free market data provider health & latency telemetry."""

    def __init__(self, db: AsyncSession, engine: MarketDataEngine) -> None:
        self._db = db
        self._repo = MarketDataOpsRepository(db)
        self._engine = engine

    async def record_success(
        self,
        *,
        provider_key: str,
        market: MarketCode,
        latency_ms: int,
        is_sample: bool = False,
        stale_detected: bool = False,
        stale_reason: str | None = None,
        ws_state: StreamConnectionState = "UNSUPPORTED",
    ) -> None:
        """Persist successful provider response, distinguishing healthy vs stale-data states."""
        now = datetime.now(UTC)
        if is_sample:
            status: ProviderHealthStatus = "SAMPLE_ONLY"
        elif stale_detected:
            status = "DEGRADED"
        else:
            status = "HEALTHY"

        try:
            await self._repo.upsert_provider_health(
                provider_key=provider_key,
                market=market.value,
                status=status,
                ws_state=ws_state,
                latency_ms=max(0, latency_ms),
                success_at=now,
                error_message=stale_reason if stale_detected else None,
                reset_errors=not stale_detected,
            )
            await self._db.commit()
        except Exception:
            await self._db.rollback()
            logger.exception("Failed to persist provider health success for %s", provider_key)

    async def record_failure(
        self,
        *,
        provider_key: str,
        market: MarketCode,
        error_message: str,
        status: ProviderHealthStatus = "DEGRADED",
        ws_state: StreamConnectionState = "DISCONNECTED",
    ) -> None:
        """Persist provider error or circuit-open state without ever storing secrets."""
        now = datetime.now(UTC)
        breaker = self._engine.get_circuit_breaker(provider_key)
        effective_status: ProviderHealthStatus = "CIRCUIT_OPEN" if breaker.is_open else status

        try:
            await self._repo.upsert_provider_health(
                provider_key=provider_key,
                market=market.value,
                status=effective_status,
                ws_state=ws_state,
                error_at=now,
                error_message=error_message,
                increment_error=True,
            )
            await self._db.commit()
        except Exception:
            await self._db.rollback()
            logger.exception("Failed to persist provider health failure for %s", provider_key)

    async def enrich_reports(
        self,
        reports: list[ProviderHealthReport],
    ) -> list[ProviderHealthReport]:
        """Overlay persisted DB health metrics and live circuit-breaker state onto reports."""
        persisted = await self._repo.list_provider_health()
        enriched: list[ProviderHealthReport] = []

        for report in reports:
            snap = persisted.get(report.provider_key)
            breaker = self._engine.get_circuit_breaker(report.provider_key)

            status = report.status
            stale_detected = report.stale_data_detected
            avg_latency_ms = report.avg_latency_ms
            error_count_1h = report.error_count_1h
            last_success_at = report.last_success_at
            last_error_at = report.last_error_at
            last_error_message = report.last_error_message
            token_expires_at = report.token_expires_at

            if snap is not None:
                avg_latency_ms = snap.avg_latency_ms
                error_count_1h = snap.error_count_1h
                last_success_at = snap.last_success_at or last_success_at
                last_error_at = snap.last_error_at or last_error_at
                last_error_message = snap.last_error_message or last_error_message
                token_expires_at = snap.token_expires_at or token_expires_at
                if snap.status in {"DEGRADED", "TOKEN_EXPIRED", "CIRCUIT_OPEN"}:
                    status = snap.status  # type: ignore[assignment]
                if (
                    snap.status == "DEGRADED"
                    and snap.last_success_at is not None
                    and snap.last_error_message is not None
                    and (
                        snap.error_count_1h == 0
                        or "stale" in snap.last_error_message.lower()
                    )
                ):
                    stale_detected = True

            if breaker.is_open and report.provider_key != "sample":
                status = "CIRCUIT_OPEN"

            enriched.append(
                replace(
                    report,
                    status=status,
                    avg_latency_ms=avg_latency_ms,
                    error_count_1h=error_count_1h,
                    last_success_at=last_success_at,
                    last_error_at=last_error_at,
                    last_error_message=last_error_message,
                    stale_data_detected=stale_detected,
                    token_expires_at=token_expires_at,
                )
            )
        return enriched
