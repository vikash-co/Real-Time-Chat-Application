"""Auth-layer DTOs (Phase 4). Pure dataclasses — no FastAPI / Pydantic dependency."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    name: str
    platform: str


@dataclass(frozen=True, slots=True)
class RegisterDTO:
    username: str
    email: str
    password: str
    display_name: str
    device: DeviceInfo


@dataclass(frozen=True, slots=True)
class LoginDTO:
    username: str
    password: str
    device: DeviceInfo


@dataclass(frozen=True, slots=True)
class TokenPairDTO:
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    user_id: UUID
    username: str
    display_name: str


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Injected into every protected route handler."""

    user_id: UUID
    device_id: UUID


@dataclass(frozen=True, slots=True)
class UserDTO:
    id: UUID
    username: str
    email: str
    display_name: str
    avatar_key: str | None
    status_text: str | None
    last_seen_at: datetime | None
    created_at: datetime
