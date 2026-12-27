from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from app.providers.base import ProviderUnavailableError

T = TypeVar("T")


class ProviderRateLimitError(RuntimeError):
    """Raised when an upstream provider responds with HTTP 429 Too Many Requests."""

    def __init__(
        self,
        provider_key: str,
        message: str = "Upstream provider rate limit exceeded (HTTP 429).",
        *,
        retry_after_seconds: float | None = None,
    ) -> None:
        self.provider_key = provider_key
        self.retry_after_seconds = retry_after_seconds
        super().__init__(message)


class ProviderTransientError(RuntimeError):
    """Raised on transient upstream errors (HTTP 5xx, network timeout, reset)."""

    def __init__(self, provider_key: str, message: str) -> None:
        self.provider_key = provider_key
        super().__init__(message)


class ProviderAuthExpiredError(ProviderUnavailableError):
    """Raised on HTTP 401/403 token expiration (never retried blindly)."""


class ProviderCircuitOpenError(ProviderUnavailableError):
    """Raised when a provider circuit breaker is open due to repeated failures."""


@dataclass(frozen=True, slots=True)
class ProviderRetryPolicy:
    """Configurable retry and exponential backoff policy with jitter."""

    max_attempts: int = 3
    base_delay_seconds: float = 0.5
    max_delay_seconds: float = 8.0


class ProviderTokenBucket:
    """Async per-provider token-bucket rate limiter with injectable clock/sleep for testing."""

    def __init__(
        self,
        *,
        rate_per_second: float,
        burst: int = 10,
        monotonic_fn: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._rate = max(0.1, float(rate_per_second))
        self._capacity = max(1.0, float(burst))
        self._tokens = self._capacity
        self._monotonic = monotonic_fn
        self._sleep = sleep_fn
        self._last_refill = self._monotonic()
        self._lock = asyncio.Lock()
        self.total_acquired = 0
        self.total_waited_seconds = 0.0

    def _refill(self, now: float) -> None:
        elapsed = max(0.0, now - self._last_refill)
        self._tokens = min(self._capacity, self._tokens + elapsed * self._rate)
        self._last_refill = now

    async def acquire(self, tokens: float = 1.0) -> float:
        """Acquire rate-limit tokens, sleeping cleanly when the bucket is depleted.

        Returns the wait duration in seconds (0.0 when immediately available).
        """
        needed = min(max(0.1, tokens), self._capacity)
        waited_total = 0.0
        while True:
            wait_seconds = 0.0
            async with self._lock:
                now = self._monotonic()
                self._refill(now)
                if self._tokens >= needed:
                    self._tokens -= needed
                    self.total_acquired += 1
                    return waited_total
                deficit = needed - self._tokens
                wait_seconds = deficit / self._rate
            await self._sleep(wait_seconds)
            waited_total += wait_seconds
            self.total_waited_seconds += wait_seconds


class ProviderCircuitBreaker:
    """Tracks consecutive provider failures and opens circuit to prevent cascading retries."""

    def __init__(
        self,
        *,
        provider_key: str,
        failure_threshold: int = 5,
        cooldown_seconds: float = 60.0,
        monotonic_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.provider_key = provider_key
        self._threshold = max(1, failure_threshold)
        self._cooldown = max(1.0, cooldown_seconds)
        self._monotonic = monotonic_fn
        self._consecutive_failures = 0
        self._opened_until: float | None = None

    @property
    def consecutive_failures(self) -> int:
        return self._consecutive_failures

    @property
    def is_open(self) -> bool:
        if self._opened_until is None:
            return False
        if self._monotonic() >= self._opened_until:
            # Cooldown expired -> transition to half-open (allow probe).
            self._opened_until = None
            return False
        return True

    def ensure_closed(self) -> None:
        if self.is_open:
            remaining = max(0.0, (self._opened_until or 0.0) - self._monotonic())
            raise ProviderCircuitOpenError(
                self.provider_key,
                f"Circuit breaker open after {self._consecutive_failures} failures "
                f"(retry in {int(remaining)}s).",
            )

    def record_success(self) -> None:
        self._consecutive_failures = 0
        self._opened_until = None

    def record_failure(self) -> None:
        self._consecutive_failures += 1
        if self._consecutive_failures >= self._threshold:
            self._opened_until = self._monotonic() + self._cooldown

    def reset(self) -> None:
        self._consecutive_failures = 0
        self._opened_until = None


def compute_backoff_with_jitter(
    *,
    attempt: int,
    policy: ProviderRetryPolicy,
    retry_after_seconds: float | None = None,
    rand_fn: Callable[[float, float], float] = random.uniform,
) -> float:
    """Compute bounded exponential backoff with full/half jitter, honoring Retry-After."""
    if retry_after_seconds is not None and retry_after_seconds > 0:
        return min(policy.max_delay_seconds, float(retry_after_seconds))
    raw = min(policy.max_delay_seconds, policy.base_delay_seconds * (2**attempt))
    jitter_factor = rand_fn(0.5, 1.0)
    return max(0.0, raw * jitter_factor)


async def execute_with_resilience(
    *,
    provider_key: str,
    operation: Callable[[], Awaitable[T]],
    rate_limiter: ProviderTokenBucket | None = None,
    circuit_breaker: ProviderCircuitBreaker | None = None,
    retry_policy: ProviderRetryPolicy | None = None,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
    rand_fn: Callable[[float, float], float] = random.uniform,
) -> T:
    """Execute an upstream provider operation with circuit breaker, rate limit, and backoff."""
    policy = retry_policy or ProviderRetryPolicy()
    max_attempts = max(1, policy.max_attempts)

    if circuit_breaker is not None:
        circuit_breaker.ensure_closed()

    last_error: Exception | None = None
    for attempt in range(max_attempts):
        if rate_limiter is not None:
            await rate_limiter.acquire()

        try:
            result = await operation()
            if circuit_breaker is not None:
                circuit_breaker.record_success()
            return result
        except ProviderAuthExpiredError:
            if circuit_breaker is not None:
                circuit_breaker.record_failure()
            raise
        except ProviderRateLimitError as exc:
            last_error = exc
            if circuit_breaker is not None:
                circuit_breaker.record_failure()
            if attempt + 1 >= max_attempts:
                raise ProviderUnavailableError(
                    provider_key,
                    f"Rate limited after {max_attempts} attempts: {exc}",
                ) from exc
            delay = compute_backoff_with_jitter(
                attempt=attempt,
                policy=policy,
                retry_after_seconds=exc.retry_after_seconds,
                rand_fn=rand_fn,
            )
            await sleep_fn(delay)
        except ProviderTransientError as exc:
            last_error = exc
            if circuit_breaker is not None:
                circuit_breaker.record_failure()
            if attempt + 1 >= max_attempts:
                raise ProviderUnavailableError(
                    provider_key,
                    f"Transient provider failure after {max_attempts} attempts: {exc}",
                ) from exc
            delay = compute_backoff_with_jitter(
                attempt=attempt,
                policy=policy,
                rand_fn=rand_fn,
            )
            await sleep_fn(delay)

    raise ProviderUnavailableError(
        provider_key,
        f"Provider operation failed: {last_error}",
    )
