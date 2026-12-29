"""Chat-layer DTOs (Phase 5). Pure dataclasses."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from app.domain.value_objects.enums import (
    AttachmentKind,
    ChatType,
    MemberRole,
    MessageType,
    ReceiptStatus,
)


@dataclass(frozen=True, slots=True)
class AttachmentDTO:
    id: UUID
    kind: AttachmentKind
    storage_key: str
    mime_type: str
    size_bytes: int
    thumb_key: str | None
    width: int | None
    height: int | None
    duration_ms: int | None


@dataclass(frozen=True, slots=True)
class MessageDTO:
    id: UUID
    chat_id: UUID
    sender_id: UUID
    type: MessageType
    body: str | None
    reply_to_id: UUID | None
    edited_at: datetime | None
    deleted_at: datetime | None
    created_at: datetime
    client_id: str | None
    attachments: list[AttachmentDTO]
    # Aggregated receipt status for the sender: None=sent, delivered, read
    receipt_status: ReceiptStatus | None = None
    # Per-user soft-delete flag
    deleted_for_me: bool = False


@dataclass(frozen=True, slots=True)
class MemberDTO:
    id: UUID
    user_id: UUID
    chat_id: UUID
    role: MemberRole
    joined_at: datetime


@dataclass(frozen=True, slots=True)
class ChatDTO:
    id: UUID
    type: ChatType
    title: str | None
    avatar_key: str | None
    created_by: UUID
    created_at: datetime
    unread_count: int = 0
    members: list[MemberDTO] = field(default_factory=list)
    last_message: MessageDTO | None = None


@dataclass(frozen=True, slots=True)
class AttachmentInputDTO:
    """An uploaded media file to attach to a message (refs an already-stored key)."""

    kind: AttachmentKind
    storage_key: str
    mime_type: str
    size_bytes: int
    thumb_key: str | None = None
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None


@dataclass(frozen=True, slots=True)
class SendMessageDTO:
    chat_id: UUID
    sender_id: UUID
    device_id: UUID
    type: MessageType
    body: str | None
    client_id: str | None
    reply_to_id: UUID | None
    attachments: list[AttachmentInputDTO] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CreateDirectChatDTO:
    creator_id: UUID
    target_user_id: UUID


@dataclass(frozen=True, slots=True)
class CreateGroupChatDTO:
    creator_id: UUID
    title: str
    member_ids: list[UUID]
