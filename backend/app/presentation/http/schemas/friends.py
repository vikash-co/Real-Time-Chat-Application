"""Pydantic v2 schemas for friend request endpoints."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.value_objects.enums import FriendStatus


class SendFriendRequestBody(BaseModel):
    to_username: str = Field(min_length=1, max_length=64)


class FriendRequestOut(BaseModel):
    id: UUID
    from_user_id: UUID
    to_user_id: UUID
    from_username: str
    to_username: str
    from_display_name: str
    to_display_name: str
    status: FriendStatus
    created_at: datetime
    updated_at: datetime
