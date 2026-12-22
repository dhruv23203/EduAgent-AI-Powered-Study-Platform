"""Redis for shared short-lived state: caches, counters, rate limits, locks.

Without REDIS_URL (local development only) the same interface runs in memory.
Caching fails soft: if Redis is down, reads miss and the app keeps serving.
"""

import json
import logging
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import redis

from config import get_settings

log = logging.getLogger("eduagent.cache")
PREFIX = "edu:"


class Memory:
    def __init__(self) -> None:
        self._data: dict[str, tuple[Any, float]] = {}
        self._lock = threading.Lock()

    def _live(self, key: str) -> Any:
        value, expires = self._data.get(key, (None, 0.0))
        if expires and expires < time.time():
            self._data.pop(key, None)
            return None
        return value

    def get(self, key: str) -> Any:
        with self._lock:
            return self._live(key)

    def set(self, key: str, value: Any, ex: int, nx: bool = False) -> bool:
        with self._lock:
            if nx and self._live(key) is not None:
                return False
            self._data[key] = (value, time.time() + ex)
            return True

    def getdel(self, key: str) -> Any:
        with self._lock:
            value = self._live(key)
            self._data.pop(key, None)
            return value

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def count(self, key: str, amount: int, ttl: int) -> int:
        with self._lock:
            value = int(self._live(key) or 0) + amount
            expires = self._data[key][1] if key in self._data else time.time() + ttl
            self._data[key] = (value, expires)
            return value

    def ping(self) -> bool:
        return True


class Redis:
    def __init__(self, url: str) -> None:
        self._client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=2, socket_connect_timeout=2, health_check_interval=30)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    def count(self, key: str, amount: int, ttl: int) -> int:
        pipe = self._client.pipeline()
        pipe.set(key, 0, ex=ttl, nx=True)
        pipe.incrby(key, amount)
        return int(pipe.execute()[1])


_backend: Memory | Redis = Redis(get_settings().redis_url) if get_settings().redis_url else Memory()


def _safe(action: str, default: Any, *args: Any, **kwargs: Any) -> Any:
    try:
        return getattr(_backend, action)(*args, **kwargs)
    except redis.RedisError as exc:
        log.warning("redis %s failed: %s", action, exc)
        return default


def ping() -> bool:
    return bool(_safe("ping", False))


def get(key: str) -> Any:
    raw = _safe("get", None, PREFIX + key)
    return json.loads(str(raw)) if raw is not None else None


def put(key: str, value: Any, ttl: int) -> None:
    _safe("set", None, PREFIX + key, json.dumps(value), ex=ttl)


def pop(key: str) -> Any:
    """Read once: used for single-use password reset tokens."""
    raw = _safe("getdel", None, PREFIX + key)
    return json.loads(raw) if raw is not None else None


def delete(key: str) -> None:
    _safe("delete", None, PREFIX + key)


def count(key: str, ttl: int, amount: int = 1) -> int:
    return int(_safe("count", 0, PREFIX + key, amount, ttl))


@contextmanager
def lock(key: str, ttl: int = 90) -> Iterator[bool]:
    """Yields False when someone else already holds the lock."""
    name = f"{PREFIX}lock:{key}"
    held = bool(_safe("set", True, name, "1", ex=ttl, nx=True))
    try:
        yield held
    finally:
        if held:
            _safe("delete", None, name)
