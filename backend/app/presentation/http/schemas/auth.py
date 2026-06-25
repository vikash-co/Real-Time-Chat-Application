"""Pydantic v2 request/response schemas for the auth endpoints (Phase 4)."""

from __future__ import annotations

import re
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

_USERNAME_RE = re.compile(r"^[a-z0-9_.-]+$")


class DeviceIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    platform: str = Field(min_length=1, max_length=32)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    device: DeviceIn

    @field_validator("username", mode="before")
    @classmethod
    def _normalize_username(cls, v: object) -> object:
        # Accept any case; normalize to lowercase, then validate the charset.
        if isinstance(v, str):
            v = v.strip().lower()
            if not _USERNAME_RE.match(v):
                raise ValueError("Username may only contain letters, numbers, . _ -")
        return v


class LoginRequest(BaseModel):
    username: str
    password: str
    device: DeviceIn

    @field_validator("username", mode="before")
    @classmethod
    def _normalize_username(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: UUID
    username: str
    display_name: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int
    user: UserOut
