"""Pydantic v2 schemas for chat/message endpoints (Phase 5)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.value_objects.enums import AttachmentKind, ChatType, MemberRole, MessageType, ReceiptStatus
from app.presentation.http.schemas._datetime import UTCDateTime


# --- Members ---------------------------------------------------------------


class MemberOut(BaseModel):
    id: UUID
    user_id: UUID
    chat_id: UUID
    role: MemberRole
    joined_at: UTCDateTime


# --- Chat ------------------------------------------------------------------


class ChatOut(BaseModel):
    id: UUID
    type: ChatType
    title: str | None
    avatar_key: str | None
    created_by: UUID
    created_at: UTCDateTime
    unread_count: int = 0
    members: list[MemberOut] = []
    last_message: 'MessageOut | None' = None


class ChatListResponse(BaseModel):
    items: list[ChatOut]
    next_cursor: str | None
    has_more: bool


class CreateDirectChatRequest(BaseModel):
    target_user_id: UUID


class CreateGroupChatRequest(BaseModel):
    title: str = Field(min_length=1, max_length=128)
    member_ids: list[UUID] = Field(default_factory=list)


class AddMemberRequest(BaseModel):
    user_id: UUID


# --- Attachments -----------------------------------------------------------


class AttachmentOut(BaseModel):
    id: UUID
    kind: AttachmentKind
    storage_key: str
    mime_type: str
    size_bytes: int
    thumb_key: str | None
    width: int | None
    height: int | None
    duration_ms: int | None


# --- Messages --------------------------------------------------------------


class MessageOut(BaseModel):
    id: UUID
    chat_id: UUID
    sender_id: UUID
    type: MessageType
    body: str | None
    reply_to_id: UUID | None
    edited_at: UTCDateTime | None
    deleted_at: UTCDateTime | None
    created_at: UTCDateTime
    client_id: str | None
    attachments: list[AttachmentOut] = []
    # Tick status for the sender: None=sent only, "delivered", "read"
    receipt_status: ReceiptStatus | None = None
    deleted_for_me: bool = False


class MessageListResponse(BaseModel):
    items: list[MessageOut]
    next_cursor: str | None
    has_more: bool


class AttachmentIn(BaseModel):
    kind: AttachmentKind
    storage_key: str
    mime_type: str
    size_bytes: int
    thumb_key: str | None = None
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None


class SendMessageRequest(BaseModel):
    client_id: str | None = None
    type: MessageType = MessageType.TEXT
    body: str | None = None
    reply_to_id: UUID | None = None
    attachments: list[AttachmentIn] = Field(default_factory=list)


class MarkReadRequest(BaseModel):
    up_to_message_id: UUID


# --- User ------------------------------------------------------------------


class UserProfileOut(BaseModel):
    id: UUID
    username: str
    email: str
    display_name: str
    avatar_key: str | None
    status_text: str | None
    last_seen_at: UTCDateTime | None
    created_at: UTCDateTime


class UpdateProfileRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    status_text: str | None = Field(default=None, max_length=255)


class EditMessageRequest(BaseModel):
    body: str = Field(min_length=1, max_length=10_000)


class ReactionRequest(BaseModel):
    emoji: str = Field(min_length=1, max_length=16)


class ReactionSummaryOut(BaseModel):
    emoji: str
    count: int
    user_ids: list[str]


class PresenceOut(BaseModel):
    user_id: UUID
    is_online: bool
