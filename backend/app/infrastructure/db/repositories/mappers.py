"""Mapping between ORM models and pure domain entities.

Keeps the domain free of SQLAlchemy. Each mapper converts in both directions.
``client_id`` lives only on the ORM model (idempotency concern), so it is passed
explicitly where needed rather than carried on the entity.
"""

from __future__ import annotations

from app.domain.entities.entities import (
    Attachment,
    Chat,
    ChatMember,
    Device,
    FriendRequest,
    Message,
    MessageDelete,
    MessageReaction,
    MessageReceipt,
    RefreshToken,
    User,
)
from app.domain.value_objects.enums import (
    AttachmentKind,
    ChatType,
    FriendStatus,
    MemberRole,
    MessageType,
    ReceiptStatus,
)
from app.infrastructure.db.models.models import (
    AttachmentModel,
    ChatMemberModel,
    ChatModel,
    DeviceModel,
    FriendRequestModel,
    MessageDeleteModel,
    MessageModel,
    MessageReactionModel,
    MessageReceiptModel,
    RefreshTokenModel,
    UserModel,
)


def user_to_entity(m: UserModel) -> User:
    return User(
        id=m.id,
        username=m.username,
        email=m.email,
        password_hash=m.password_hash,
        display_name=m.display_name,
        avatar_key=m.avatar_key,
        status_text=m.status_text,
        last_seen_at=m.last_seen_at,
        created_at=m.created_at,
    )


def user_to_model(e: User) -> UserModel:
    return UserModel(
        id=e.id,
        username=e.username,
        email=e.email,
        password_hash=e.password_hash,
        display_name=e.display_name,
        avatar_key=e.avatar_key,
        status_text=e.status_text,
        last_seen_at=e.last_seen_at,
        created_at=e.created_at,
    )


def device_to_entity(m: DeviceModel) -> Device:
    return Device(
        id=m.id,
        user_id=m.user_id,
        name=m.name,
        platform=m.platform,
        push_token=m.push_token,
        last_seen_at=m.last_seen_at,
        created_at=m.created_at,
    )


def device_to_model(e: Device) -> DeviceModel:
    return DeviceModel(
        id=e.id,
        user_id=e.user_id,
        name=e.name,
        platform=e.platform,
        push_token=e.push_token,
        last_seen_at=e.last_seen_at,
        created_at=e.created_at,
    )


def refresh_token_to_entity(m: RefreshTokenModel) -> RefreshToken:
    return RefreshToken(
        id=m.id,
        user_id=m.user_id,
        device_id=m.device_id,
        token_hash=m.token_hash,
        expires_at=m.expires_at,
        revoked_at=m.revoked_at,
        created_at=m.created_at,
    )


def refresh_token_to_model(e: RefreshToken) -> RefreshTokenModel:
    return RefreshTokenModel(
        id=e.id,
        user_id=e.user_id,
        device_id=e.device_id,
        token_hash=e.token_hash,
        expires_at=e.expires_at,
        revoked_at=e.revoked_at,
        created_at=e.created_at,
    )


def chat_to_entity(m: ChatModel) -> Chat:
    return Chat(
        id=m.id,
        type=ChatType(m.type),
        title=m.title,
        avatar_key=m.avatar_key,
        dm_key=m.dm_key,
        created_by=m.created_by,
        created_at=m.created_at,
    )


def chat_to_model(e: Chat) -> ChatModel:
    return ChatModel(
        id=e.id,
        type=e.type.value,
        title=e.title,
        avatar_key=e.avatar_key,
        dm_key=e.dm_key,
        created_by=e.created_by,
        created_at=e.created_at,
    )


def member_to_entity(m: ChatMemberModel) -> ChatMember:
    return ChatMember(
        id=m.id,
        chat_id=m.chat_id,
        user_id=m.user_id,
        role=MemberRole(m.role),
        last_read_message_id=m.last_read_message_id,
        muted_until=m.muted_until,
        joined_at=m.joined_at,
    )


def member_to_model(e: ChatMember) -> ChatMemberModel:
    return ChatMemberModel(
        id=e.id,
        chat_id=e.chat_id,
        user_id=e.user_id,
        role=e.role.value,
        last_read_message_id=e.last_read_message_id,
        muted_until=e.muted_until,
        joined_at=e.joined_at,
    )


def attachment_to_entity(m: AttachmentModel) -> Attachment:
    return Attachment(
        id=m.id,
        message_id=m.message_id,
        kind=AttachmentKind(m.kind),
        storage_key=m.storage_key,
        thumb_key=m.thumb_key,
        mime_type=m.mime_type,
        size_bytes=m.size_bytes,
        width=m.width,
        height=m.height,
        duration_ms=m.duration_ms,
    )


def attachment_to_model(e: Attachment) -> AttachmentModel:
    return AttachmentModel(
        id=e.id,
        message_id=e.message_id,
        kind=e.kind.value,
        storage_key=e.storage_key,
        thumb_key=e.thumb_key,
        mime_type=e.mime_type,
        size_bytes=e.size_bytes,
        width=e.width,
        height=e.height,
        duration_ms=e.duration_ms,
    )


def message_to_entity(m: MessageModel) -> Message:
    return Message(
        id=m.id,
        chat_id=m.chat_id,
        sender_id=m.sender_id,
        type=MessageType(m.type),
        body=m.body,
        reply_to_id=m.reply_to_id,
        edited_at=m.edited_at,
        deleted_at=m.deleted_at,
        created_at=m.created_at,
        attachments=[attachment_to_entity(a) for a in m.attachments],
    )


def message_to_model(e: Message, *, client_id: str | None = None) -> MessageModel:
    return MessageModel(
        id=e.id,
        chat_id=e.chat_id,
        sender_id=e.sender_id,
        client_id=client_id,
        type=e.type.value,
        body=e.body,
        reply_to_id=e.reply_to_id,
        edited_at=e.edited_at,
        deleted_at=e.deleted_at,
        created_at=e.created_at,
    )


def receipt_to_entity(m: MessageReceiptModel) -> MessageReceipt:
    return MessageReceipt(
        id=m.id,
        message_id=m.message_id,
        user_id=m.user_id,
        status=ReceiptStatus(m.status),
        at=m.at,
    )


def friend_request_to_entity(m: FriendRequestModel) -> FriendRequest:
    return FriendRequest(
        id=m.id,
        from_user_id=m.from_user_id,
        to_user_id=m.to_user_id,
        status=FriendStatus(m.status),
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def friend_request_to_model(e: FriendRequest) -> FriendRequestModel:
    return FriendRequestModel(
        id=e.id,
        from_user_id=e.from_user_id,
        to_user_id=e.to_user_id,
        status=e.status.value,
        created_at=e.created_at,
        updated_at=e.updated_at,
    )


def message_delete_to_entity(m: MessageDeleteModel) -> MessageDelete:
    return MessageDelete(
        id=m.id,
        message_id=m.message_id,
        user_id=m.user_id,
        deleted_at=m.deleted_at,
    )


def message_delete_to_model(e: MessageDelete) -> MessageDeleteModel:
    return MessageDeleteModel(
        id=e.id,
        message_id=e.message_id,
        user_id=e.user_id,
        deleted_at=e.deleted_at,
    )


def reaction_to_entity(m: MessageReactionModel) -> MessageReaction:
    return MessageReaction(
        id=m.id,
        message_id=m.message_id,
        user_id=m.user_id,
        emoji=m.emoji,
        created_at=m.created_at,
    )


def reaction_to_model(e: MessageReaction) -> MessageReactionModel:
    return MessageReactionModel(
        id=e.id,
        message_id=e.message_id,
        user_id=e.user_id,
        emoji=e.emoji,
        created_at=e.created_at,
    )
