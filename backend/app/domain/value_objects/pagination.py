"""Cursor pagination value objects (ADR-009). Pure domain — no framework imports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Generic, TypeVar
from uuid import UUID

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Cursor:
    """Keyset cursor position over ``(created_at, id)`` (newest-first ordering)."""

    created_at: datetime
    id: UUID


@dataclass(frozen=True, slots=True)
class Page(Generic[T]):
    """A page of results plus the cursor to fetch the next page."""

    items: list[T]
    next_cursor: Cursor | None
    has_more: bool
