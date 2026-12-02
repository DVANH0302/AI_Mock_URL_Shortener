"""Fixed-window rate limiting (spec §4 Rate limits, R8).

Per-IP buckets for auth and redirect, per-user bucket for /urls routes.
Over the limit -> 429 rate_limited with an integer Retry-After header.
"""
import math
import threading
from collections.abc import Callable

from fastapi import Depends, Request

from app.auth import get_current_user
from app.errors import ApiError


class FixedWindowLimiter:
    # in-memory, per-process (prototype; production would use Redis)
    def __init__(self, clock: Callable[[], float], window_seconds: int = 60):  # spec §4: fixed 1-minute window
        self._clock = clock
        self._window = window_seconds
        self._buckets: dict[str, tuple[int, int]] = {}  # key -> (window_id, count)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int) -> int | None:
        """Count a request; None if allowed, else the Retry-After seconds."""
        now = self._clock()
        window_id = int(now // self._window)
        with self._lock:
            wid, count = self._buckets.get(key, (window_id, 0))
            if wid != window_id:  # entry from an old window: reset
                count = 0
            count += 1
            self._buckets[key] = (window_id, count)
        if count <= limit:
            return None
        return max(1, math.ceil((window_id + 1) * self._window - now))


def _check(request: Request, key: str, limit: int) -> None:
    retry_after = request.app.state.limiter.hit(key, limit)
    if retry_after is not None:
        # R8: 429 + Retry-After
        raise ApiError(429, "rate_limited", "too many requests", headers={"Retry-After": str(retry_after)})


def limit_by_ip(scope: str, setting: str):
    """Dependency factory: per-IP limit; limit read from Settings.<setting>."""

    def dependency(request: Request) -> None:
        host = request.client.host if request.client else "unknown"
        _check(request, f"{scope}:{host}", getattr(request.app.state.settings, setting))

    return dependency


def limit_by_user(request: Request, user_id: int = Depends(get_current_user)) -> int:
    # auth first, so unauthenticated requests aren't counted
    _check(request, f"user:{user_id}", request.app.state.settings.rate_user_per_min)
    return user_id
