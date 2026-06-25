"""SQLAlchemy ORM models (Phase 2 schema).

These map the domain entities to tables. Domain entities stay pure; mapping between
the two happens in the repositories. Indexes follow Phase 2.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.db.base import Base
from app.infrastructure.db.types import GUID


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    avatar_key: Mapped[str | None] = mapped_column(String(512))
    status_text: Mapped[str | None] = mapped_column(String(255))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DeviceModel(Base):
    __tablename__ = "devices"

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    push_token: Mapped[str | None] = mapped_column(String(512))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RefreshTokenModel(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (Index("ix_refresh_user_device", "user_id", "device_id"),)

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    device_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("devices.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChatModel(Base):
    __tablename__ = "chats"
    __table_args__ = (UniqueConstraint("dm_key", name="uq_chat_dm_key"),)

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str | None] = mapped_column(String(128))
    avatar_key: Mapped[str | None] = mapped_column(String(512))
    dm_key: Mapped[str | None] = mapped_column(String(128))
    created_by: Mapped[bytes] = mapped_column(GUID(), ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ChatMemberModel(Base):
    __tablename__ = "chat_members"
    __table_args__ = (
        UniqueConstraint("chat_id", "user_id", name="uq_member_chat_user"),
        Index("ix_member_user", "user_id"),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    chat_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    last_read_message_id: Mapped[bytes | None] = mapped_column(GUID())
    muted_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MessageModel(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_chat_created", "chat_id", "created_at", "id"),
        Index("ix_messages_chat_client", "chat_id", "client_id", unique=True),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    chat_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
    )
    sender_id: Mapped[bytes] = mapped_column(GUID(), ForeignKey("users.id"), nullable=False)
    # Client-supplied idempotency key for optimistic UI / dedupe (Phase 5).
    client_id: Mapped[str | None] = mapped_column(String(64))
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    reply_to_id: Mapped[bytes | None] = mapped_column(GUID(), ForeignKey("messages.id"))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    attachments: Mapped[list[AttachmentModel]] = relationship(
        back_populates="message", cascade="all, delete-orphan", lazy="selectin"
    )


class AttachmentModel(Base):
    __tablename__ = "attachments"

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    message_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    thumb_key: Mapped[str | None] = mapped_column(String(512))
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(Integer)

    message: Mapped[MessageModel] = relationship(back_populates="attachments")


class MessageReceiptModel(Base):
    __tablename__ = "message_receipts"
    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uq_receipt_message_user"),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    message_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FriendRequestModel(Base):
    __tablename__ = "friend_requests"
    __table_args__ = (
        UniqueConstraint("from_user_id", "to_user_id", name="uq_friend_request_pair"),
        Index("ix_friend_request_to", "to_user_id"),
        Index("ix_friend_request_from", "from_user_id"),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    from_user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    to_user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    from_user: Mapped[UserModel] = relationship(foreign_keys=[from_user_id], lazy="selectin")
    to_user: Mapped[UserModel] = relationship(foreign_keys=[to_user_id], lazy="selectin")


class MessageDeleteModel(Base):
    """Per-user 'delete for me' records."""
    __tablename__ = "message_deletes"
    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uq_message_delete_user"),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    message_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PinnedMessageModel(Base):
    """Pinned messages per chat."""
    __tablename__ = "pinned_messages"
    __table_args__ = (
        UniqueConstraint("chat_id", "message_id", name="uq_pinned_chat_msg"),
        Index("ix_pinned_chat", "chat_id"),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    chat_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("chats.id", ondelete="CASCADE"), nullable=False
    )
    message_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    pinned_by: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    pinned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class StarredMessageModel(Base):
    """Per-user starred (bookmarked) messages."""
    __tablename__ = "starred_messages"
    __table_args__ = (
        UniqueConstraint("user_id", "message_id", name="uq_starred_user_msg"),
        Index("ix_starred_user", "user_id"),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    message_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    starred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class MessageReactionModel(Base):
    """Emoji reactions on messages."""
    __tablename__ = "message_reactions"
    __table_args__ = (
        UniqueConstraint("message_id", "user_id", "emoji", name="uq_reaction_msg_user_emoji"),
        Index("ix_reaction_message", "message_id"),
    )

    id: Mapped[bytes] = mapped_column(GUID(), primary_key=True)
    message_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("messages.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[bytes] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    emoji: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
