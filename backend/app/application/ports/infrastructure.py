"""Infrastructure port protocols (Phase 3 §C).

These are the swappable seams of the system. Concrete adapters live in
``app.infrastructure`` and are selected at startup by the DI container based on
``Settings``. Application services depend only on these protocols.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Protocol, runtime_checkable
from uuid import UUID


@runtime_checkable
class StoragePort(Protocol):
    """Object storage (Local FS -> MinIO -> S3)."""

    async def save(self, key: str, data: bytes, content_type: str) -> str: ...

    async def open_range(
        self, key: str, start: int | None, end: int | None
    ) -> tuple[AsyncIterator[bytes], int, str]:
        """Return ``(stream, total_size, content_type)`` for range streaming."""
        ...

    async def delete(self, key: str) -> None: ...

    async def exists(self, key: str) -> bool: ...

    def public_url(self, key: str) -> str:
        """CDN-aware public URL for a stored object."""
        ...

    async def ping(self) -> bool:
        """Readiness probe (Phase 9)."""
        ...


@runtime_checkable
class CachePort(Protocol):
    """Key/value cache (Memory -> Redis)."""

    async def get(self, key: str) -> bytes | None: ...

    async def set(self, key: str, value: bytes, ttl_s: int | None = None) -> None: ...

    async def incr(self, key: str, by: int = 1) -> int: ...

    async def delete(self, key: str) -> None: ...

    async def ping(self) -> bool: ...


@runtime_checkable
class QueuePort(Protocol):
    """Async work queue (InProcess -> Redis -> Kafka)."""

    async def enqueue(self, topic: str, payload: dict, *, delay_s: int = 0) -> str: ...

    async def consume(self, topic: str, handler: Callable[[dict], Awaitable[None]]) -> None: ...

    async def ping(self) -> bool: ...


@runtime_checkable
class PubSubPort(Protocol):
    """Publish/subscribe fan-out (InProcess -> Redis PubSub)."""

    async def publish(self, channel: str, message: dict) -> None: ...

    def subscribe(self, channel: str) -> AsyncIterator[dict]: ...

    async def ping(self) -> bool: ...


@runtime_checkable
class PresencePort(Protocol):
    """Online presence + active devices (Memory -> Redis)."""

    async def set_online(self, user_id: UUID, device_id: UUID) -> None: ...

    async def set_offline(self, user_id: UUID, device_id: UUID) -> None: ...

    async def is_online(self, user_id: UUID) -> bool: ...

    async def active_devices(self, user_id: UUID) -> list[UUID]: ...

    async def ping(self) -> bool: ...


@runtime_checkable
class NotifierPort(Protocol):
    """Push notification dispatch (Dummy -> Firebase)."""

    async def notify(self, user_id: UUID, payload: dict) -> None: ...

    async def ping(self) -> bool: ...
