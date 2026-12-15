"""Fixed-window rate limiter backed by Redis, with an in-process fallback if Redis is unreachable."""
from __future__ import annotations

import logging
import threading
import time

import redis

from app.core.config import settings
from app.core.errors import AppError

log = logging.getLogger("skillbridge.ratelimit")
_mem: dict[str, tuple[int, float]] = {}
_lock = threading.Lock()
_client: redis.Redis | None = None


def _redis() -> redis.Redis | None:
    global _client
    if _client is None:
        try:
            _client = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.5, socket_timeout=0.5)
            _client.ping()
        except Exception:  # pragma: no cover - depends on environment
            _client = None
    return _client


def hit(key: str, limit: int, window_seconds: int) -> None:
    """Record a hit; raise 429 if the limit is exceeded."""
    if not settings.RATE_LIMIT_ENABLED:
        return
    bucket = f"rl:{key}:{int(time.time() // window_seconds)}"
    count: int
    client = _redis()
    if client is not None:
        try:
            pipe = client.pipeline()
            pipe.incr(bucket)
            pipe.expire(bucket, window_seconds)
            count = int(pipe.execute()[0])
        except Exception:
            client = None
    if client is None:
        with _lock:
            c, exp = _mem.get(bucket, (0, time.time() + window_seconds))
            c += 1
            _mem[bucket] = (c, exp)
            count = c
            for k in [k for k, (_, e) in _mem.items() if e < time.time()]:
                _mem.pop(k, None)
    if count > limit:
        raise AppError(429, "rate_limited", "Too many attempts. Please wait and try again later.")


def reset_memory() -> None:
    with _lock:
        _mem.clear()
