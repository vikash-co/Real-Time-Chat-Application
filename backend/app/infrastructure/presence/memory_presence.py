"""In-memory presence adapter (Stage 1). Implements :class:`PresencePort`.

Tracks active devices per user in this process. Replaced by the Redis adapter at
Stage 2 (``PRESENCE_BACKEND=redis``) so presence is shared across nodes.
"""

from __future__ import annotations

import asyncio
from uuid import UUID


class MemoryPresence:
    def __init__(self) -> None:
        self._online: dict[UUID, set[UUID]] = {}
        self._lock = asyncio.Lock()

    async def set_online(self, user_id: UUID, device_id: UUID) -> None:
        async with self._lock:
            self._online.setdefault(user_id, set()).add(device_id)

    async def set_offline(self, user_id: UUID, device_id: UUID) -> None:
        async with self._lock:
            devices = self._online.get(user_id)
            if devices is not None:
                devices.discard(device_id)
                if not devices:
                    del self._online[user_id]

    async def is_online(self, user_id: UUID) -> bool:
        async with self._lock:
            return bool(self._online.get(user_id))

    async def active_devices(self, user_id: UUID) -> list[UUID]:
        async with self._lock:
            return list(self._online.get(user_id, set()))

    async def ping(self) -> bool:
        return True
