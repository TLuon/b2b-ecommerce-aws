"""Redis caching and atomic Flash Sale quota client with automatic In-Memory fallback."""

from __future__ import annotations

import json
import threading
import time
from typing import Any

try:
    import redis
except ImportError:  # pragma: no cover - Lambda runtimes without redis layer
    redis = None  # type: ignore[assignment]

from backend.common.config import get_settings

# Atomic Redis Lua script: decrement quota only if current integer >= requested qty
_LUA_ATOMIC_CLAIM = """
local current = tonumber(redis.call('GET', KEYS[1]) or '-1')
local qty = tonumber(ARGV[1])
if current < 0 then
    return {-1, -1}
end
if current < qty then
    return {0, current}
end
local remaining = redis.call('DECRBY', KEYS[1], qty)
return {1, remaining}
"""


class CacheClient:
    """Dual-mode cache: real Redis (Docker / ElastiCache) or thread-safe In-Memory fallback."""

    def __init__(self, redis_url: str | None = None, *, force_memory: bool = False) -> None:
        self._lock = threading.RLock()
        self._memory_store: dict[str, tuple[Any, float | None]] = {}
        self._redis: Any = None
        self._lua_claim = None
        self.backend_mode: str = "memory"

        if not force_memory and redis is not None:
            url = redis_url or get_settings().redis_url
            if url:
                try:
                    client = redis.Redis.from_url(
                        url,
                        decode_responses=True,
                        socket_connect_timeout=0.5,
                        socket_timeout=0.5,
                    )
                    client.ping()
                    self._redis = client
                    self._lua_claim = client.register_script(_LUA_ATOMIC_CLAIM)
                    self.backend_mode = "redis"
                except Exception:
                    self._redis = None
                    self.backend_mode = "memory"

    def _mem_get_raw(self, key: str) -> Any | None:
        entry = self._memory_store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if expires_at is not None and time.time() >= expires_at:
            self._memory_store.pop(key, None)
            return None
        return value

    def get_json(self, key: str) -> Any | None:
        if self._redis is not None:
            raw = self._redis.get(key)
            return json.loads(raw) if raw is not None else None
        with self._lock:
            val = self._mem_get_raw(key)
            return json.loads(val) if isinstance(val, str) else val

    def set_json(self, key: str, value: Any, *, ttl_seconds: int | None = 300) -> None:
        encoded = json.dumps(value, ensure_ascii=False)
        if self._redis is not None:
            if ttl_seconds is not None:
                self._redis.setex(key, ttl_seconds, encoded)
            else:
                self._redis.set(key, encoded)
            return
        with self._lock:
            expires_at = (time.time() + ttl_seconds) if ttl_seconds is not None else None
            self._memory_store[key] = (encoded, expires_at)

    def delete(self, key: str) -> None:
        if self._redis is not None:
            self._redis.delete(key)
            return
        with self._lock:
            self._memory_store.pop(key, None)

    def delete_prefix(self, prefix: str) -> int:
        """Invalidate all cache keys starting with prefix (e.g., catalog cache invalidation)."""
        if self._redis is not None:
            keys = list(self._redis.scan_iter(match=f"{prefix}*"))
            if keys:
                return int(self._redis.delete(*keys))
            return 0
        with self._lock:
            matched = [k for k in list(self._memory_store.keys()) if k.startswith(prefix)]
            for k in matched:
                self._memory_store.pop(k, None)
            return len(matched)

    def set_quota(self, key: str, qty: int, *, ttl_seconds: int | None = 86400) -> None:
        """Initialize or reset Flash Sale quota counter."""
        if self._redis is not None:
            if ttl_seconds is not None:
                self._redis.setex(key, ttl_seconds, int(qty))
            else:
                self._redis.set(key, int(qty))
            return
        with self._lock:
            expires_at = (time.time() + ttl_seconds) if ttl_seconds is not None else None
            self._memory_store[key] = (int(qty), expires_at)

    def get_quota(self, key: str) -> int | None:
        if self._redis is not None:
            raw = self._redis.get(key)
            return int(raw) if raw is not None else None
        with self._lock:
            val = self._mem_get_raw(key)
            return int(val) if val is not None else None

    def atomic_claim_quota(self, key: str, qty: int = 1) -> tuple[bool, int, float]:
        """Atomically decrement Flash Sale quota without ever going negative.

        Returns (success, remaining_qty, latency_ms).
        If key does not exist, returns (False, -1, latency_ms).
        """
        start = time.perf_counter()
        if qty <= 0:
            elapsed = (time.perf_counter() - start) * 1000.0
            return False, -1, round(elapsed, 3)

        if self._redis is not None and self._lua_claim is not None:
            ok_flag, remaining = self._lua_claim(keys=[key], args=[int(qty)])
            elapsed = (time.perf_counter() - start) * 1000.0
            return bool(int(ok_flag) == 1), int(remaining), round(elapsed, 3)

        with self._lock:
            current = self._mem_get_raw(key)
            if current is None:
                elapsed = (time.perf_counter() - start) * 1000.0
                return False, -1, round(elapsed, 3)
            current_int = int(current)
            if current_int < qty:
                elapsed = (time.perf_counter() - start) * 1000.0
                return False, current_int, round(elapsed, 3)
            new_remaining = current_int - qty
            _, expires_at = self._memory_store[key]
            self._memory_store[key] = (new_remaining, expires_at)
            elapsed = (time.perf_counter() - start) * 1000.0
            return True, new_remaining, round(elapsed, 3)

    def clear_memory(self) -> None:
        with self._lock:
            self._memory_store.clear()


_cache_instance: CacheClient | None = None
_cache_lock = threading.Lock()


def get_cache() -> CacheClient:
    """Return process-wide CacheClient singleton."""
    global _cache_instance
    if _cache_instance is not None:
        return _cache_instance
    with _cache_lock:
        if _cache_instance is None:
            _cache_instance = CacheClient()
    return _cache_instance


def reset_cache_singleton(new_instance: CacheClient | None = None) -> None:
    """Reset or inject CacheClient singleton (used in unit tests)."""
    global _cache_instance
    with _cache_lock:
        _cache_instance = new_instance
