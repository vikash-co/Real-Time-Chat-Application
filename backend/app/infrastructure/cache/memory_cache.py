"""In-memory cache adapter (Stage 1). Implements :class:`CachePort`.

Single-process only; replaced by the Redis adapter at Stage 2 via the
``CACHE_BACKEND`` setting. No behavioural difference to callers.
"""

from __future__ import annotations

import asyncio
import time


class MemoryCache:
    def __init__(self) -> None:
        self._store: dict[str, tuple[bytes, float | None]] = {}
        self._lock = asyncio.Lock()

    def _is_expired(self, expires_at: float | None) -> bool:
        return expires_at is not None and time.monotonic() >= expires_at

    async def get(self, key: str) -> bytes | None:
        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if self._is_expired(expires_at):
                del self._store[key]
                return None
            return value

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None:
        expires_at = time.monotonic() + ttl_s if ttl_s else None
        async with self._lock:
            self._store[key] = (value, expires_at)

    async def incr(self, key: str, by: int = 1) -> int:
        async with self._lock:
            entry = self._store.get(key)
            current = 0
            if entry is not None and not self._is_expired(entry[1]):
                current = int(entry[0].decode())
            current += by
            self._store[key] = (str(current).encode(), entry[1] if entry else None)
            return current

    async def delete(self, key: str) -> None:
        async with self._lock:
            self._store.pop(key, None)

    async def ping(self) -> bool:
        return True
