"""Generic SQLAlchemy repository (ADR-006, DRY base).

Concrete repositories subclass this and add domain-specific queries. The base owns
ORM<->entity mapping and the shared CRUD shape so it is never duplicated.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Generic, TypeVar
from uuid import UUID

from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.base import Base

TModel = TypeVar("TModel", bound=Base)
TEntity = TypeVar("TEntity")


class SQLAlchemyRepository(Generic[TModel, TEntity]):
    """Base CRUD repository with pluggable ORM<->entity mappers."""

    model: type[TModel]

    def __init__(
        self,
        session: AsyncSession,
        *,
        to_entity: Callable[[TModel], TEntity],
        to_model: Callable[[TEntity], TModel],
    ) -> None:
        self._session = session
        self._to_entity = to_entity
        self._to_model = to_model

    async def get(self, id: UUID) -> TEntity | None:
        instance = await self._session.get(self.model, id)
        return self._to_entity(instance) if instance is not None else None

    async def add(self, entity: TEntity) -> TEntity:
        instance = self._to_model(entity)
        self._session.add(instance)
        await self._session.flush()
        return self._to_entity(instance)

    async def update(self, entity: TEntity) -> TEntity:
        instance = await self._session.merge(self._to_model(entity))
        await self._session.flush()
        return self._to_entity(instance)

    async def delete(self, id: UUID) -> None:
        await self._session.execute(sa_delete(self.model).where(self.model.id == id))

    async def _first(self, stmt: object) -> TEntity | None:
        result = await self._session.execute(stmt)  # type: ignore[arg-type]
        instance = result.scalar_one_or_none()
        return self._to_entity(instance) if instance is not None else None

    async def _all(self, stmt: object) -> list[TEntity]:
        result = await self._session.execute(stmt)  # type: ignore[arg-type]
        return [self._to_entity(row) for row in result.scalars().all()]

    def _select(self) -> object:
        return select(self.model)
