"""Dependency injection container (composition root, ADR-004).

Builds all infrastructure adapters from ``Settings`` and exposes them as
FastAPI dependencies. Application services receive their ports via ``Depends``
injection — never by importing concrete classes directly.

Swap any backend by changing environment variables; no business logic changes.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.application.ports.infrastructure import (
    CachePort,
    NotifierPort,
    PresencePort,
    PubSubPort,
    QueuePort,
    StoragePort,
)
from app.core.config import (
    CacheBackend,
    NotifierBackend,
    PresenceBackend,
    PubSubBackend,
    QueueBackend,
    Settings,
    StorageBackend,
    get_settings,
)
from app.infrastructure.cache.memory_cache import MemoryCache
from app.infrastructure.db.base import create_engine, create_session_factory
from app.infrastructure.db.uow import SQLAlchemyUnitOfWork
from app.infrastructure.notifier.dummy_notifier import DummyNotifier
from app.infrastructure.presence.memory_presence import MemoryPresence
from app.infrastructure.pubsub.inprocess_pubsub import InProcessPubSub
from app.infrastructure.queue.inprocess_queue import InProcessQueue
from app.infrastructure.storage.local_storage import LocalStorage

# ---------------------------------------------------------------------------
# Singletons — built once per process
# ---------------------------------------------------------------------------


class _Container:
    """Lazily initialized process-wide singletons."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None

        # Adapters — constructed once
        self._cache: CachePort = self._build_cache()
        self._queue: QueuePort = self._build_queue()
        self._pubsub: PubSubPort = self._build_pubsub()
        self._presence: PresencePort = self._build_presence()
        self._storage: StoragePort = self._build_storage()
        self._notifier: NotifierPort = self._build_notifier()

    # ---- engine / session -------------------------------------------------

    def engine(self) -> AsyncEngine:
        if self._engine is None:
            self._engine = create_engine(
                self._settings.database_url,
                echo=self._settings.app_debug,
            )
        return self._engine

    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        if self._session_factory is None:
            self._session_factory = create_session_factory(self.engine())
        return self._session_factory

    def uow(self) -> SQLAlchemyUnitOfWork:
        return SQLAlchemyUnitOfWork(self.session_factory())

    # ---- adapters ---------------------------------------------------------

    def cache(self) -> CachePort:
        return self._cache

    def queue(self) -> QueuePort:
        return self._queue

    def pubsub(self) -> PubSubPort:
        return self._pubsub

    def presence(self) -> PresencePort:
        return self._presence

    def storage(self) -> StoragePort:
        return self._storage

    def notifier(self) -> NotifierPort:
        return self._notifier

    # ---- builders ---------------------------------------------------------

    def _build_cache(self) -> CachePort:
        match self._settings.cache_backend:
            case CacheBackend.REDIS:
                from app.infrastructure.cache.redis_cache import RedisCache  # type: ignore[import]

                return RedisCache(self._settings.redis_url)
            case _:
                return MemoryCache()

    def _build_queue(self) -> QueuePort:
        match self._settings.queue_backend:
            case QueueBackend.REDIS | QueueBackend.KAFKA:
                raise NotImplementedError("Redis/Kafka queue adapter not yet wired")
            case _:
                return InProcessQueue()

    def _build_pubsub(self) -> PubSubPort:
        match self._settings.pubsub_backend:
            case PubSubBackend.REDIS:
                from app.infrastructure.pubsub.redis_pubsub import RedisPubSub  # type: ignore[import]

                return RedisPubSub(self._settings.redis_url)
            case _:
                return InProcessPubSub()

    def _build_presence(self) -> PresencePort:
        match self._settings.presence_backend:
            case PresenceBackend.REDIS:
                from app.infrastructure.presence.redis_presence import RedisPresence  # type: ignore[import]

                return RedisPresence(self._settings.redis_url)
            case _:
                return MemoryPresence()

    def _build_storage(self) -> StoragePort:
        match self._settings.storage_backend:
            case StorageBackend.MINIO | StorageBackend.S3:
                raise NotImplementedError("MinIO/S3 adapter not yet wired")
            case _:
                return LocalStorage(
                    self._settings.local_storage_dir,
                    self._settings.media_public_base_url,
                )

    def _build_notifier(self) -> NotifierPort:
        match self._settings.notifier_backend:
            case NotifierBackend.FIREBASE:
                raise NotImplementedError("Firebase adapter not yet wired")
            case _:
                return DummyNotifier()


@lru_cache
def _get_container() -> _Container:
    return _Container(get_settings())


# ---------------------------------------------------------------------------
# FastAPI dependency providers
# ---------------------------------------------------------------------------


def get_uow() -> SQLAlchemyUnitOfWork:
    return _get_container().uow()


def get_cache() -> CachePort:
    return _get_container().cache()


def get_pubsub() -> PubSubPort:
    return _get_container().pubsub()


def get_presence() -> PresencePort:
    return _get_container().presence()


def get_storage() -> StoragePort:
    return _get_container().storage()


def get_notifier() -> NotifierPort:
    return _get_container().notifier()


def get_queue() -> QueuePort:
    return _get_container().queue()


def get_engine() -> AsyncEngine:
    return _get_container().engine()


# Annotated shorthand helpers for router signatures
UoWDep = Annotated[SQLAlchemyUnitOfWork, Depends(get_uow)]
CacheDep = Annotated[CachePort, Depends(get_cache)]
PubSubDep = Annotated[PubSubPort, Depends(get_pubsub)]
StorageDep = Annotated[StoragePort, Depends(get_storage)]
PresenceDep = Annotated[PresencePort, Depends(get_presence)]
QueueDep = Annotated[QueuePort, Depends(get_queue)]
NotifierDep = Annotated[NotifierPort, Depends(get_notifier)]
