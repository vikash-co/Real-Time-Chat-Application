"""Domain entities (Phase 2 model, pure dataclasses).

These carry business identity and rules and have **zero** dependency on SQLAlchemy,
FastAPI, or any infrastructure. Persistence is handled by mappers in the
infrastructure layer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from app.domain.value_objects.enums import (
    AttachmentKind,
    ChatType,
    FriendStatus,
    MemberRole,
    MessageType,
    ReceiptStatus,
)


@dataclass(slots=True)
class User:
    id: UUID
    username: str
    email: str
    password_hash: str
    display_name: str
    created_at: datetime
    avatar_key: str | None = None
    status_text: str | None = None
    last_seen_at: datetime | None = None


@dataclass(slots=True)
class Device:
    id: UUID
    user_id: UUID
    name: str
    platform: str
    created_at: datetime
    push_token: str | None = None
    last_seen_at: datetime | None = None


@dataclass(slots=True)
class RefreshToken:
    id: UUID
    user_id: UUID
    device_id: UUID
    token_hash: str
    expires_at: datetime
    created_at: datetime
    revoked_at: datetime | None = None

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None


@dataclass(slots=True)
class Chat:
    id: UUID
    type: ChatType
    created_by: UUID
    created_at: datetime
    title: str | None = None
    avatar_key: str | None = None
    # Canonical sorted user-id pair for direct chats; enforces one DM per pair.
    dm_key: str | None = None


@dataclass(slots=True)
class ChatMember:
    id: UUID
    chat_id: UUID
    user_id: UUID
    role: MemberRole
    joined_at: datetime
    last_read_message_id: UUID | None = None
    muted_until: datetime | None = None


@dataclass(slots=True)
class Attachment:
    id: UUID
    message_id: UUID
    kind: AttachmentKind
    storage_key: str
    mime_type: str
    size_bytes: int
    thumb_key: str | None = None
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None


@dataclass(slots=True)
class Message:
    id: UUID
    chat_id: UUID
    sender_id: UUID
    type: MessageType
    created_at: datetime
    body: str | None = None
    reply_to_id: UUID | None = None
    edited_at: datetime | None = None
    deleted_at: datetime | None = None
    attachments: list[Attachment] = field(default_factory=list)

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None


@dataclass(slots=True)
class MessageReceipt:
    id: UUID
    message_id: UUID
    user_id: UUID
    status: ReceiptStatus
    at: datetime


@dataclass(slots=True)
class FriendRequest:
    id: UUID
    from_user_id: UUID
    to_user_id: UUID
    status: FriendStatus
    created_at: datetime
    updated_at: datetime


@dataclass(slots=True)
class MessageDelete:
    """Tracks per-user 'delete for me' on a message."""

    id: UUID
    message_id: UUID
    user_id: UUID
    deleted_at: datetime


@dataclass(slots=True)
class MessageReaction:
    """Single emoji reaction by a user on a message."""

    id: UUID
    message_id: UUID
    user_id: UUID
    emoji: str
    created_at: datetime
