from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.markets import MarketCode
from app.models.market import Instrument
from app.providers.cache import InMemoryTTLQuoteCache
from app.providers.credentials import ALPACA_PROVIDER_KEY, UPSTOX_PROVIDER_KEY
from app.providers.rate_limiter import (
    ProviderCircuitBreaker,
    ProviderRetryPolicy,
    ProviderTokenBucket,
)
from app.providers.streaming import (
    AlpacaStreamDriver,
    DynamicUpstreamStreamManager,
    UpstoxStreamDriver,
    WebSocketStreamHub,
)
from app.providers.upstox_provider import UpstoxMarketDataProvider
from app.repositories.market_data_ops_repo import MarketDataOpsRepository
from app.repositories.market_repo import MarketRepository

logger = logging.getLogger(__name__)


class MarketDataEngine:
    """Process-scoped resilient data engine holding cache, limiters, breakers & WS hub."""

    def __init__(self, app_settings: Settings) -> None:
        self._settings = app_settings
        self.quote_cache = InMemoryTTLQuoteCache()
        self.stream_hub = WebSocketStreamHub()
        self.upstream_manager = DynamicUpstreamStreamManager(
            hub=self.stream_hub,
            quote_cache=self.quote_cache,
            app_settings=app_settings,
        )
        self._rate_limiters: dict[str, ProviderTokenBucket] = {}
        self._circuit_breakers: dict[str, ProviderCircuitBreaker] = {}

    def _rps_for_provider(self, provider_key: str) -> float:
        if provider_key == "upstox_personal":
            return self._settings.PROVIDER_RATE_LIMIT_UPSTOX_RPS
        if provider_key == "alpaca_personal":
            return self._settings.PROVIDER_RATE_LIMIT_ALPACA_RPS
        if provider_key == "sec_edgar":
            return min(self._settings.SEC_EDGAR_RATE_LIMIT_RPS, 9.0)
        return self._settings.PROVIDER_RATE_LIMIT_DEFAULT_RPS

    def get_rate_limiter(self, provider_key: str) -> ProviderTokenBucket:
        limiter = self._rate_limiters.get(provider_key)
        if limiter is None:
            limiter = ProviderTokenBucket(
                rate_per_second=self._rps_for_provider(provider_key),
                burst=self._settings.PROVIDER_RATE_LIMIT_BURST,
            )
            self._rate_limiters[provider_key] = limiter
        return limiter

    def get_circuit_breaker(self, provider_key: str) -> ProviderCircuitBreaker:
        breaker = self._circuit_breakers.get(provider_key)
        if breaker is None:
            breaker = ProviderCircuitBreaker(
                provider_key=provider_key,
                failure_threshold=self._settings.PROVIDER_CIRCUIT_BREAKER_THRESHOLD,
                cooldown_seconds=float(self._settings.PROVIDER_CIRCUIT_BREAKER_COOLDOWN_SECONDS),
            )
            self._circuit_breakers[provider_key] = breaker
        return breaker

    @property
    def retry_policy(self) -> ProviderRetryPolicy:
        return ProviderRetryPolicy(
            max_attempts=self._settings.PROVIDER_RETRY_MAX_ATTEMPTS,
            base_delay_seconds=self._settings.PROVIDER_RETRY_BASE_DELAY_SECONDS,
            max_delay_seconds=self._settings.PROVIDER_RETRY_MAX_DELAY_SECONDS,
        )

    async def reconcile_upstream_streams(
        self,
        db: AsyncSession,
        app_settings: Settings,
    ) -> dict[str, str]:
        """Dynamically reconcile personal-mode upstream WS streams for active owner demand."""
        if app_settings.DATA_LICENSE_MODE != "personal_single_user":
            await self.upstream_manager.stop_all()
            return {}

        market_repo = MarketRepository(db)
        ops_repo = MarketDataOpsRepository(db)
        states: dict[str, str] = {}

        # 1. Upstox India personal stream
        if app_settings.IN_MARKET_PROVIDER == UPSTOX_PROVIDER_KEY:
            demanded_ids = self.stream_hub.get_active_instrument_ids(UPSTOX_PROVIDER_KEY)
            in_instruments: dict[str, Instrument] = {}
            lookup_by_id: dict[object, str] = {}
            if demanded_ids:
                all_in = await market_repo.list_instruments(market=MarketCode.IN.value)
                selected = [inst for inst in all_in if inst.id in demanded_ids]
                if selected:
                    upstox = UpstoxMarketDataProvider(db, app_settings)
                    key_map = await upstox.resolve_instrument_keys(selected)
                    for inst in selected:
                        ukey = key_map.get(inst.id)
                        if ukey:
                            in_instruments[ukey] = inst
                            lookup_by_id[inst.id] = ukey

            if in_instruments:
                upstox_for_auth = UpstoxMarketDataProvider(db, app_settings)
                states[UPSTOX_PROVIDER_KEY] = await self.upstream_manager.reconcile_provider(
                    provider_key=UPSTOX_PROVIDER_KEY,
                    instruments_by_key=in_instruments,
                    driver_factory=lambda: UpstoxStreamDriver(
                        authorize_uri_fn=upstox_for_auth.authorize_websocket_feed,
                        instrument_key_lookup=dict(lookup_by_id),  # type: ignore[arg-type]
                    ),
                )
            else:
                states[UPSTOX_PROVIDER_KEY] = await self.upstream_manager.reconcile_provider(
                    provider_key=UPSTOX_PROVIDER_KEY,
                    instruments_by_key={},
                    driver_factory=lambda: UpstoxStreamDriver(
                        authorize_uri_fn=UpstoxMarketDataProvider(
                            db, app_settings
                        ).authorize_websocket_feed,
                        instrument_key_lookup={},
                    ),
                )

        # 2. Alpaca US personal stream
        if app_settings.US_MARKET_PROVIDER == ALPACA_PROVIDER_KEY:
            demanded_ids = self.stream_hub.get_active_instrument_ids(ALPACA_PROVIDER_KEY)
            us_instruments: dict[str, Instrument] = {}
            if demanded_ids:
                all_us = await market_repo.list_instruments(
                    market=MarketCode.US.value,
                    asset_class="EQUITY",
                )
                selected_us = [inst for inst in all_us if inst.id in demanded_ids]
                mappings = await ops_repo.get_provider_mappings_batch(
                    instrument_ids=[inst.id for inst in selected_us],
                    provider_key=ALPACA_PROVIDER_KEY,
                )
                for inst in selected_us:
                    m = mappings.get(inst.id)
                    token = m.provider_symbol if m is not None else inst.symbol
                    us_instruments[token] = inst

            states[ALPACA_PROVIDER_KEY] = await self.upstream_manager.reconcile_provider(
                provider_key=ALPACA_PROVIDER_KEY,
                instruments_by_key=us_instruments,
                driver_factory=lambda: AlpacaStreamDriver(app_settings),
            )

        return states

    async def aclose(self) -> None:
        """Gracefully stop all running upstream stream supervisors before shutdown."""
        await self.upstream_manager.stop_all()
        self.reset()

    def reset(self) -> None:
        """Clear ephemeral cache entries, stream hub, rate limiters, and breakers (for tests)."""
        self.quote_cache.clear()
        self.stream_hub.clear()
        self._rate_limiters.clear()
        self._circuit_breakers.clear()


_default_engine: MarketDataEngine | None = None


def get_market_data_engine(app_settings: Settings | None = None) -> MarketDataEngine:
    """Return the shared process-level MarketDataEngine singleton."""
    global _default_engine
    if _default_engine is None:
        _default_engine = MarketDataEngine(app_settings or get_settings())
    return _default_engine


async def aclose_market_data_engine() -> None:
    """Async shutdown helper stopping upstream WS supervisors cleanly on lifespan exit."""
    global _default_engine
    if _default_engine is not None:
        await _default_engine.aclose()
        _default_engine = None


def reset_market_data_engine() -> None:
    """Reset the shared engine state (called on test fixture reset & app shutdown)."""
    global _default_engine
    if _default_engine is not None:
        _default_engine.reset()
        _default_engine = None
