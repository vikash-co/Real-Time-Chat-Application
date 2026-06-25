"""Cursor (keyset) pagination helpers (ADR-009).

A cursor is an opaque base64url token of ``{created_at, id}``. Encoding/decoding is
centralized here so REST routers and repositories share one format.
"""

from __future__ import annotations

import base64
import json
from datetime import datetime
from uuid import UUID

from app.domain.value_objects.pagination import Cursor


def encode_cursor(cursor: Cursor) -> str:
    raw = json.dumps({"c": cursor.created_at.isoformat(), "i": str(cursor.id)})
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(token: str) -> Cursor:
    raw = base64.urlsafe_b64decode(token.encode()).decode()
    data = json.loads(raw)
    return Cursor(created_at=datetime.fromisoformat(data["c"]), id=UUID(data["i"]))
