"""WebSocket event envelope and payload definitions (Phase 3 §B / Phase 6)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any


def make_envelope(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "v": 1,
        "type": event_type,
        "id": str(uuid.uuid4()),
        "ts": datetime.now(UTC).isoformat(),
        "data": data,
    }


# Server → Client helpers


def connection_ready(user_id: str, device_id: str) -> dict:
    return make_envelope(
        "connection.ready",
        {
            "user_id": user_id,
            "device_id": device_id,
            "server_time": datetime.now(UTC).isoformat(),
        },
    )


def pong() -> dict:
    return make_envelope("pong", {})


def error_event(code: str, message: str) -> dict:
    return make_envelope("error", {"code": code, "message": message})
