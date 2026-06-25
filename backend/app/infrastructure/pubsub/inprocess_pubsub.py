"""In-process pub/sub adapter (Stage 1). Implements :class:`PubSubPort`.

Delivers published messages to subscribers within the same process. Swapped for the
Redis PubSub adapter at Stage 3 (``PUBSUB_BACKEND=redis``) to fan out across nodes,
with no change to publishers or subscribers.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator


class InProcessPubSub:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict]]] = {}
        self._lock = asyncio.Lock()

    async def publish(self, channel: str, message: dict) -> None:
        async with self._lock:
            queues = list(self._subscribers.get(channel, set()))
        for queue in queues:
            queue.put_nowait(message)

    async def subscribe(self, channel: str) -> AsyncIterator[dict]:
        queue: asyncio.Queue[dict] = asyncio.Queue()
        async with self._lock:
            self._subscribers.setdefault(channel, set()).add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            async with self._lock:
                subscribers = self._subscribers.get(channel)
                if subscribers is not None:
                    subscribers.discard(queue)
                    if not subscribers:
                        del self._subscribers[channel]

    async def ping(self) -> bool:
        return True
