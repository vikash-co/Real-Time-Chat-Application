"""In-process async queue adapter (Stage 1). Implements :class:`QueuePort`.

Backed by per-topic :class:`asyncio.Queue` objects and background consumer tasks.
Replaced by Redis/Kafka adapters at Stage 2+ (``QUEUE_BACKEND``) with no caller change.
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import Awaitable, Callable


class InProcessQueue:
    def __init__(self) -> None:
        self._topics: dict[str, asyncio.Queue[dict]] = {}
        self._consumers: list[asyncio.Task[None]] = []

    def _topic(self, topic: str) -> asyncio.Queue[dict]:
        return self._topics.setdefault(topic, asyncio.Queue())

    async def enqueue(self, topic: str, payload: dict, *, delay_s: int = 0) -> str:
        job_id = str(uuid.uuid4())
        message = {"id": job_id, "payload": payload}
        if delay_s > 0:
            asyncio.create_task(self._delayed_put(topic, message, delay_s))
        else:
            self._topic(topic).put_nowait(message)
        return job_id

    async def _delayed_put(self, topic: str, message: dict, delay_s: int) -> None:
        await asyncio.sleep(delay_s)
        self._topic(topic).put_nowait(message)

    async def consume(self, topic: str, handler: Callable[[dict], Awaitable[None]]) -> None:
        queue = self._topic(topic)

        async def _worker() -> None:
            while True:
                message = await queue.get()
                try:
                    await handler(message["payload"])
                finally:
                    queue.task_done()

        self._consumers.append(asyncio.create_task(_worker()))

    async def shutdown(self) -> None:
        for task in self._consumers:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._consumers.clear()

    async def ping(self) -> bool:
        return True
