"""Async engine + session factory selection (ADR-005, ADR-006).

The engine is built from ``Settings.database_url`` so the same code runs on SQLite
(Stage 1) and PostgreSQL (Stage 2+). No DB-specific logic leaks into business code.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def create_engine(database_url: str, *, echo: bool = False) -> AsyncEngine:
    connect_args: dict = {}
    if database_url.startswith("sqlite"):
        # Allow use across the asyncio event loop; aiosqlite handles concurrency.
        connect_args["check_same_thread"] = False
    return create_async_engine(database_url, echo=echo, future=True, connect_args=connect_args)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
