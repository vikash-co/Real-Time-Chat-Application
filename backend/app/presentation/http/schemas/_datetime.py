"""Shared datetime serialization helper for API schemas.

SQLite stores datetimes as naive strings (no tzinfo), so values come back from the
DB without a timezone even though they were written as UTC. Serializing those with
the default ``.isoformat()`` yields strings like ``2026-06-23T02:23:13`` with no
offset, which browsers parse as *local* time — causing the "sent vs delivered time
mismatch" between live messages (which carried an offset) and reloaded history.

``UTCDateTime`` normalizes any datetime to UTC and always emits an explicit ``Z``
offset, so the client always parses the correct instant regardless of backend store.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from pydantic import PlainSerializer


def _to_utc_iso(value: datetime) -> str:
    # Treat naive datetimes (SQLite) as UTC; convert aware ones to UTC.
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    else:
        value = value.astimezone(UTC)
    # ".000Z" form — unambiguous UTC for JS `new Date(...)`.
    return value.isoformat().replace("+00:00", "Z")


UTCDateTime = Annotated[datetime, PlainSerializer(_to_utc_iso, return_type=str)]
"""A ``datetime`` that always serializes to an explicit-UTC ISO string."""
