"""WebSocket connection manager (Phase 6).

Tracks connected sockets on this node: ``user_id → {device_id → WebSocket}``.
Replaced with a distributed variant at Stage 3 — pubsub fan-out already handles
cross-node delivery; this class handles local delivery only.
"""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from fastapi import WebSocket

logger = logging.getLogger("chatting.ws")


class ConnectionManager:
    def __init__(self) -> None:
        # user_id → device_id → websocket
        self._connections: dict[UUID, dict[UUID, WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def register(self, user_id: UUID, device_id: UUID, ws: WebSocket) -> None:
        async with self._lock:
            self._connections.setdefault(user_id, {})[device_id] = ws
        logger.info("WS connected user=%s device=%s", user_id, device_id)

    async def unregister(self, user_id: UUID, device_id: UUID) -> None:
        async with self._lock:
            devices = self._connections.get(user_id)
            if devices is not None:
                devices.pop(device_id, None)
                if not devices:
                    del self._connections[user_id]
        logger.info("WS disconnected user=%s device=%s", user_id, device_id)

    async def send_to_user(self, user_id: UUID, event: dict) -> None:
        """Send to all local connections for this user."""
        async with self._lock:
            devices = dict(self._connections.get(user_id, {}))
        dead: list[UUID] = []
        for device_id, ws in devices.items():
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(device_id)
        for did in dead:
            await self.unregister(user_id, did)

    async def send_to_device(self, user_id: UUID, device_id: UUID, event: dict) -> None:
        async with self._lock:
            ws = self._connections.get(user_id, {}).get(device_id)
        if ws is not None:
            try:
                await ws.send_json(event)
            except Exception:
                await self.unregister(user_id, device_id)

    def local_devices(self, user_id: UUID) -> list[UUID]:
        return list(self._connections.get(user_id, {}).keys())

    def is_local(self, user_id: UUID) -> bool:
        return user_id in self._connections


# Process-wide singleton (one node = one manager)
_manager: ConnectionManager | None = None


def get_connection_manager() -> ConnectionManager:
    global _manager
    if _manager is None:
        _manager = ConnectionManager()
    return _manager
