"""Simple RPM-based rate limiter for the Gemini free tier."""
from __future__ import annotations

import threading
import time


class RateLimiter:
    def __init__(self, rpm: int = 12):
        self.rpm = max(1, rpm)
        self.min_interval = 60.0 / self.rpm
        self._lock = threading.Lock()
        self._last = 0.0

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            wait = self.min_interval - (now - self._last)
            if wait > 0:
                time.sleep(wait)
                now = time.monotonic()
            self._last = now


# module-level singleton configured lazily
_limiter: RateLimiter | None = None


def get_limiter(rpm: int = 12) -> RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter(rpm)
    return _limiter