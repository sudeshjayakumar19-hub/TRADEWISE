from __future__ import annotations

from app.core.config import Settings, get_settings
from app.providers.cache import InMemoryTTLQuoteCache
from app.providers.rate_limiter import (
    ProviderCircuitBreaker,
    ProviderRetryPolicy,
    ProviderTokenBucket,
)
from app.providers.streaming import WebSocketStreamHub


class MarketDataEngine:
    """Process-scoped resilient data engine holding cache, limiters, breakers & WS hub."""

    def __init__(self, app_settings: Settings) -> None:
        self._settings = app_settings
        self.quote_cache = InMemoryTTLQuoteCache()
        self.stream_hub = WebSocketStreamHub()
        self._rate_limiters: dict[str, ProviderTokenBucket] = {}
        self._circuit_breakers: dict[str, ProviderCircuitBreaker] = {}

    def _rps_for_provider(self, provider_key: str) -> float:
        if provider_key == "upstox_personal":
            return self._settings.PROVIDER_RATE_LIMIT_UPSTOX_RPS
        if provider_key == "alpaca_personal":
            return self._settings.PROVIDER_RATE_LIMIT_ALPACA_RPS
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


def reset_market_data_engine() -> None:
    """Reset the shared engine state (called on test fixture reset & app shutdown)."""
    global _default_engine
    if _default_engine is not None:
        _default_engine.reset()
        _default_engine = None
