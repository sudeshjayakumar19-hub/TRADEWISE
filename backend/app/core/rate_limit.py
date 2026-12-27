from __future__ import annotations

import math
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    remaining: int
    retry_after_seconds: int


class InMemoryRateLimiter:
    """Sliding-window in-memory rate limiter (swappable with Redis in multi-worker prod)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, *, max_requests: int, window_seconds: int) -> RateLimitDecision:
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                retry_after = max(1, math.ceil(bucket[0] + window_seconds - now))
                return RateLimitDecision(
                    allowed=False,
                    remaining=0,
                    retry_after_seconds=retry_after,
                )

            bucket.append(now)
            remaining = max(0, max_requests - len(bucket))
            return RateLimitDecision(
                allowed=True,
                remaining=remaining,
                retry_after_seconds=0,
            )

    def reset(self) -> None:
        """Clear all tracked rate-limit windows (useful for isolated tests)."""
        with self._lock:
            self._hits.clear()


rate_limiter = InMemoryRateLimiter()


def extract_client_ip(request: Request) -> str:
    """Resolve client IP for rate limiting and session audit metadata."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first_ip = forwarded.split(",")[0].strip()
        if first_ip:
            return first_ip
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_dependency(
    scope: str,
    *,
    max_requests: int,
    window_seconds: int,
) -> Callable[[Request], None]:
    """Build a FastAPI dependency that enforces a per-IP sliding-window rate limit."""

    def _enforce(request: Request) -> None:
        current_settings = get_settings()
        if not current_settings.RATE_LIMIT_ENABLED:
            return

        client_ip = extract_client_ip(request)
        decision = rate_limiter.check(
            f"{scope}:{client_ip}",
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
        if not decision.allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait before trying again.",
                headers={"Retry-After": str(decision.retry_after_seconds)},
            )

    return _enforce
