"""Chat + Message application services (Phase 5).

UserService, ChatService, MessageService — depend only on ports.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from uuid import UUID

from app.application.dto.auth import UserDTO
from app.application.dto.chat import (
    AttachmentDTO,
    ChatDTO,
    CreateDirectChatDTO,
    CreateGroupChatDTO,
    MemberDTO,
    MessageDTO,
    SendMessageDTO,
)
from app.application.ports.infrastructure import PubSubPort, QueuePort
from app.application.ports.repositories import UnitOfWork
from app.core.pagination import decode_cursor, encode_cursor
from app.domain.entities.entities import Chat, ChatMember, Message, MessageDelete, MessageReaction
from app.domain.exceptions import NotFoundError, PermissionDeniedError
from app.domain.value_objects.enums import ChatType, MemberRole, ReceiptStatus
from app.domain.value_objects.pagination import Cursor

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _msg_to_dto(m: Message, client_id: str | None = None) -> MessageDTO:
    return MessageDTO(
        id=m.id,
        chat_id=m.chat_id,
        sender_id=m.sender_id,
        type=m.type,
        body=m.body if not m.is_deleted else None,
        reply_to_id=m.reply_to_id,
        edited_at=m.edited_at,
        deleted_at=m.deleted_at,
        created_at=m.created_at,
        client_id=client_id,
        attachments=[
            AttachmentDTO(
                id=a.id,
                kind=a.kind,
                storage_key=a.storage_key,
                mime_type=a.mime_type,
                size_bytes=a.size_bytes,
                thumb_key=a.thumb_key,
                width=a.width,
                height=a.height,
                duration_ms=a.duration_ms,
            )
            for a in m.attachments
        ],
    )


def _aggregate_reactions(reactions: list) -> list[dict]:
    """Group reactions by emoji, return [{emoji, count, user_ids}]."""
    groups: dict[str, list[str]] = {}
    for r in reactions:
        groups.setdefault(r.emoji, []).append(str(r.user_id))
    return [{"emoji": e, "count": len(uids), "user_ids": uids} for e, uids in groups.items()]


def _dm_key(a: UUID, b: UUID) -> str:
    """Canonical sorted key for a direct-message pair."""
    ids = sorted([str(a), str(b)])
    return f"{ids[0]}:{ids[1]}"


# ---------------------------------------------------------------------------
# UserService
# ---------------------------------------------------------------------------


class UserService:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    async def get(self, user_id: UUID) -> UserDTO:
        async with self._uow as uow:
            user = await uow.users.get(user_id)
        if user is None:
            raise NotFoundError(f"User {user_id} not found")
        return UserDTO(
            id=user.id,
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            avatar_key=user.avatar_key,
            status_text=user.status_text,
            last_seen_at=user.last_seen_at,
            created_at=user.created_at,
        )

    async def update_profile(
        self,
        user_id: UUID,
        *,
        display_name: str | None = None,
        status_text: str | None = None,
        avatar_key: str | None = None,
    ) -> UserDTO:
        async with self._uow as uow:
            user = await uow.users.get(user_id)
            if user is None:
                raise NotFoundError(f"User {user_id} not found")
            from dataclasses import replace

            updates: dict = {}
            if display_name is not None:
                updates["display_name"] = display_name
            if status_text is not None:
                updates["status_text"] = status_text
            if avatar_key is not None:
                updates["avatar_key"] = avatar_key
            user = replace(user, **updates)
            user = await uow.users.update(user)
            await uow.commit()
        return UserDTO(
            id=user.id,
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            avatar_key=user.avatar_key,
            status_text=user.status_text,
            last_seen_at=user.last_seen_at,
            created_at=user.created_at,
        )

    async def touch_last_seen(self, user_id: UUID) -> None:
        async with self._uow as uow:
            user = await uow.users.get(user_id)
            if user is None:
                return
            from dataclasses import replace

            user = replace(user, last_seen_at=datetime.now(UTC))
            await uow.users.update(user)
            await uow.commit()


# ---------------------------------------------------------------------------
# ChatService
# ---------------------------------------------------------------------------


class ChatService:
    def __init__(self, uow: UnitOfWork, pubsub: PubSubPort) -> None:
        self._uow = uow
        self._pubsub = pubsub

    async def get_or_create_direct(self, dto: CreateDirectChatDTO) -> ChatDTO:
        key = _dm_key(dto.creator_id, dto.target_user_id)
        async with self._uow as uow:
            existing = await uow.chats.get_direct_by_key(key)
            if existing is not None:
                members = await uow.members.list_for_chat(existing.id)
                return ChatDTO(
                    id=existing.id,
                    type=existing.type,
                    title=existing.title,
                    avatar_key=existing.avatar_key,
                    created_by=existing.created_by,
                    created_at=existing.created_at,
                    members=[
                        MemberDTO(
                            id=m.id,
                            user_id=m.user_id,
                            chat_id=m.chat_id,
                            role=m.role,
                            joined_at=m.joined_at,
                        )
                        for m in members
                    ],
                )

            now = datetime.now(UTC)
            chat = Chat(
                id=uuid.uuid4(),
                type=ChatType.DIRECT,
                created_by=dto.creator_id,
                created_at=now,
                dm_key=key,
            )
            chat = await uow.chats.add(chat)
            for uid in [dto.creator_id, dto.target_user_id]:
                m = ChatMember(
                    id=uuid.uuid4(),
                    chat_id=chat.id,
                    user_id=uid,
                    role=MemberRole.MEMBER,
                    joined_at=now,
                )
                await uow.members.add(m)
            await uow.commit()
            members = await uow.members.list_for_chat(chat.id)
        return ChatDTO(
            id=chat.id,
            type=chat.type,
            title=chat.title,
            avatar_key=chat.avatar_key,
            created_by=chat.created_by,
            created_at=chat.created_at,
            members=[
                MemberDTO(
                    id=m.id,
                    user_id=m.user_id,
                    chat_id=m.chat_id,
                    role=m.role,
                    joined_at=m.joined_at,
                )
                for m in members
            ],
        )

    async def create_group(self, dto: CreateGroupChatDTO) -> ChatDTO:
        now = datetime.now(UTC)
        async with self._uow as uow:
            chat = Chat(
                id=uuid.uuid4(),
                type=ChatType.GROUP,
                title=dto.title,
                created_by=dto.creator_id,
                created_at=now,
            )
            chat = await uow.chats.add(chat)
            admin = ChatMember(
                id=uuid.uuid4(),
                chat_id=chat.id,
                user_id=dto.creator_id,
                role=MemberRole.ADMIN,
                joined_at=now,
            )
            await uow.members.add(admin)
            for uid in dto.member_ids:
                if uid == dto.creator_id:
                    continue
                m = ChatMember(
                    id=uuid.uuid4(),
                    chat_id=chat.id,
                    user_id=uid,
                    role=MemberRole.MEMBER,
                    joined_at=now,
                )
                await uow.members.add(m)
            await uow.commit()
            members = await uow.members.list_for_chat(chat.id)
        return ChatDTO(
            id=chat.id,
            type=chat.type,
            title=chat.title,
            avatar_key=chat.avatar_key,
            created_by=chat.created_by,
            created_at=chat.created_at,
            members=[
                MemberDTO(
                    id=m.id,
                    user_id=m.user_id,
                    chat_id=m.chat_id,
                    role=m.role,
                    joined_at=m.joined_at,
                )
                for m in members
            ],
        )

    async def list_for_user(
        self,
        user_id: UUID,
        cursor_token: str | None,
        limit: int,
    ) -> tuple[list[ChatDTO], str | None, bool]:
        cursor: Cursor | None = None
        if cursor_token:
            cursor = decode_cursor(cursor_token)
        async with self._uow as uow:
            page = await uow.chats.list_for_user(user_id, cursor, limit)
            dtos: list[ChatDTO] = []
            for chat in page.items:
                membership = await uow.members.get_membership(chat.id, user_id)
                unread = await uow.messages.count_unread(
                    chat.id,
                    user_id,
                    membership.last_read_message_id if membership else None,
                )
                last_msg = await uow.messages.get_last_for_chat(chat.id)
                last_msg_dto = _msg_to_dto(last_msg) if last_msg else None
                members = await uow.members.list_for_chat(chat.id)
                dtos.append(
                    ChatDTO(
                        id=chat.id,
                        type=chat.type,
                        title=chat.title,
                        avatar_key=chat.avatar_key,
                        created_by=chat.created_by,
                        created_at=chat.created_at,
                        unread_count=unread,
                        last_message=last_msg_dto,
                        members=[
                            MemberDTO(
                                id=m.id,
                                user_id=m.user_id,
                                chat_id=m.chat_id,
                                role=m.role,
                                joined_at=m.joined_at,
                            )
                            for m in members
                        ],
                    )
                )
        next_token = encode_cursor(page.next_cursor) if page.next_cursor else None
        return dtos, next_token, page.has_more

    async def get(self, chat_id: UUID, user_id: UUID) -> ChatDTO:
        async with self._uow as uow:
            chat = await uow.chats.get(chat_id)
            if chat is None:
                raise NotFoundError(f"Chat {chat_id} not found")
            membership = await uow.members.get_membership(chat_id, user_id)
            if membership is None:
                raise PermissionDeniedError("Not a member")
            members = await uow.members.list_for_chat(chat_id)
        return ChatDTO(
            id=chat.id,
            type=chat.type,
            title=chat.title,
            avatar_key=chat.avatar_key,
            created_by=chat.created_by,
            created_at=chat.created_at,
            members=[
                MemberDTO(
                    id=m.id,
                    user_id=m.user_id,
                    chat_id=m.chat_id,
                    role=m.role,
                    joined_at=m.joined_at,
                )
                for m in members
            ],
        )

    async def add_member(self, chat_id: UUID, user_id: UUID) -> None:
        now = datetime.now(UTC)
        async with self._uow as uow:
            existing = await uow.members.get_membership(chat_id, user_id)
            if existing is not None:
                return
            m = ChatMember(
                id=uuid.uuid4(),
                chat_id=chat_id,
                user_id=user_id,
                role=MemberRole.MEMBER,
                joined_at=now,
            )
            await uow.members.add(m)
            await uow.commit()
        await self._pubsub.publish(
            f"chat:{chat_id}", {"type": "chat.updated", "chat_id": str(chat_id)}
        )

    async def remove_member(self, chat_id: UUID, user_id: UUID) -> None:
        async with self._uow as uow:
            existing = await uow.members.get_membership(chat_id, user_id)
            if existing is None:
                return
            await uow.members.delete(existing.id)
            await uow.commit()


# ---------------------------------------------------------------------------
# MessageService
# ---------------------------------------------------------------------------


class MessageService:
    def __init__(self, uow: UnitOfWork, pubsub: PubSubPort, queue: QueuePort) -> None:
        self._uow = uow
        self._pubsub = pubsub
        self._queue = queue

    @staticmethod
    async def _require_member(uow: UnitOfWork, chat_id: UUID, user_id: UUID) -> None:
        if await uow.members.get_membership(chat_id, user_id) is None:
            raise PermissionDeniedError("Not a member of this chat")

    @staticmethod
    async def _require_in_chat(uow: UnitOfWork, chat_id: UUID, message_id: UUID) -> None:
        msg = await uow.messages.get(message_id)
        if msg is None or msg.chat_id != chat_id:
            raise NotFoundError("Message not in this chat")

    async def ensure_member(self, chat_id: UUID, user_id: UUID) -> None:
        async with self._uow as uow:
            await self._require_member(uow, chat_id, user_id)

    async def send(self, dto: SendMessageDTO) -> MessageDTO:
        async with self._uow as uow:
            await self._require_member(uow, dto.chat_id, dto.sender_id)
            if dto.reply_to_id:
                await self._require_in_chat(uow, dto.chat_id, dto.reply_to_id)
            if dto.client_id:
                existing = await uow.messages.get_by_client_id(dto.chat_id, dto.client_id)
                if existing is not None:
                    return _msg_to_dto(existing, client_id=dto.client_id)

            now = datetime.now(UTC)
            msg = Message(
                id=uuid.uuid4(),
                chat_id=dto.chat_id,
                sender_id=dto.sender_id,
                type=dto.type,
                body=dto.body,
                reply_to_id=dto.reply_to_id,
                created_at=now,
            )
            msg = await uow.messages.add_with_client_id(msg, dto.client_id)
            for att in dto.attachments:
                from app.domain.entities.entities import Attachment

                await uow.attachments.add(
                    Attachment(
                        id=uuid.uuid4(),
                        message_id=msg.id,
                        kind=att.kind,
                        storage_key=att.storage_key,
                        mime_type=att.mime_type,
                        size_bytes=att.size_bytes,
                        thumb_key=att.thumb_key,
                        width=att.width,
                        height=att.height,
                        duration_ms=att.duration_ms,
                    )
                )
            await uow.receipts.upsert(msg.id, dto.sender_id, ReceiptStatus.DELIVERED)
            await uow.commit()
            # Re-fetch so the returned message carries its attachments.
            if dto.attachments:
                msg = await uow.messages.get(msg.id) or msg

        msg_dto = _msg_to_dto(msg, client_id=dto.client_id)
        await self._pubsub.publish(
            f"chat:{dto.chat_id}",
            {
                "type": "message.created",
                "data": {
                    "id": str(msg.id),
                    "chat_id": str(dto.chat_id),
                    "sender_id": str(dto.sender_id),
                    "type": dto.type.value,
                    "body": dto.body,
                    "client_id": dto.client_id,
                    "created_at": now.isoformat().replace("+00:00", "Z"),
                    "reply_to_id": str(dto.reply_to_id) if dto.reply_to_id else None,
                    "attachments": [
                        {
                            "id": str(a.id),
                            "kind": a.kind.value if hasattr(a.kind, "value") else a.kind,
                            "storage_key": a.storage_key,
                            "mime_type": a.mime_type,
                            "size_bytes": a.size_bytes,
                            "thumb_key": a.thumb_key,
                            "width": a.width,
                            "height": a.height,
                            "duration_ms": a.duration_ms,
                        }
                        for a in msg_dto.attachments
                    ],
                },
            },
        )
        await self._queue.enqueue(
            "notify",
            {
                "chat_id": str(dto.chat_id),
                "sender_id": str(dto.sender_id),
                "body": dto.body,
            },
        )
        return msg_dto

    async def list_history(
        self,
        chat_id: UUID,
        user_id: UUID,
        cursor_token: str | None,
        limit: int,
    ) -> tuple[list[MessageDTO], str | None, bool]:
        cursor: Cursor | None = None
        if cursor_token:
            cursor = decode_cursor(cursor_token)
        async with self._uow as uow:
            await self._require_member(uow, chat_id, user_id)
            page = await uow.messages.list_for_chat(chat_id, cursor, limit)
            deleted_ids = set(await uow.message_deletes.list_deleted_message_ids(user_id, chat_id))
            dtos: list[MessageDTO] = []
            for m in page.items:
                receipts = await uow.receipts.list_for_message(m.id)
                # Aggregate: if all non-sender recipients read → "read"; any delivered → "delivered"
                other_receipts = [r for r in receipts if r.user_id != m.sender_id]
                receipt_status: ReceiptStatus | None = None
                if other_receipts:
                    statuses = {r.status for r in other_receipts}
                    if ReceiptStatus.READ in statuses:
                        receipt_status = ReceiptStatus.READ
                    else:
                        receipt_status = ReceiptStatus.DELIVERED
                base = _msg_to_dto(m)
                from dataclasses import replace as _replace

                dtos.append(
                    _replace(
                        base,
                        receipt_status=receipt_status,
                        deleted_for_me=m.id in deleted_ids,
                    )
                )
        next_token = encode_cursor(page.next_cursor) if page.next_cursor else None
        return dtos, next_token, page.has_more

    async def mark_read(self, chat_id: UUID, user_id: UUID, up_to_message_id: UUID) -> None:
        async with self._uow as uow:
            membership = await uow.members.get_membership(chat_id, user_id)
            if membership is None:
                return
            await self._require_in_chat(uow, chat_id, up_to_message_id)
            from dataclasses import replace

            membership = replace(membership, last_read_message_id=up_to_message_id)
            await uow.members.update(membership)
            await uow.receipts.upsert(up_to_message_id, user_id, ReceiptStatus.READ)
            await uow.commit()

        await self._pubsub.publish(
            f"chat:{chat_id}",
            {
                "type": "message.read",
                "data": {
                    "chat_id": str(chat_id),
                    "up_to_message_id": str(up_to_message_id),
                    "user_id": str(user_id),
                },
            },
        )

    async def edit_message(
        self,
        chat_id: UUID,
        message_id: UUID,
        user_id: UUID,
        new_body: str,
    ) -> MessageDTO:
        async with self._uow as uow:
            msg = await uow.messages.get(message_id)
            if msg is None:
                raise NotFoundError(f"Message {message_id} not found")
            if msg.chat_id != chat_id:
                raise NotFoundError("Message not in this chat")
            if msg.sender_id != user_id:
                raise PermissionDeniedError("Can only edit your own messages")
            if msg.is_deleted:
                raise PermissionDeniedError("Cannot edit a deleted message")
            from dataclasses import replace

            msg = replace(msg, body=new_body, edited_at=datetime.now(UTC))
            msg = await uow.messages.update(msg)
            await uow.commit()

        msg_dto = _msg_to_dto(msg)
        await self._pubsub.publish(
            f"chat:{chat_id}",
            {
                "type": "message.edited",
                "data": {
                    "id": str(msg.id),
                    "chat_id": str(chat_id),
                    "body": new_body,
                    "edited_at": msg.edited_at.isoformat() if msg.edited_at else None,
                },
            },
        )
        return msg_dto

    async def toggle_reaction(
        self,
        chat_id: UUID,
        message_id: UUID,
        user_id: UUID,
        emoji: str,
    ) -> list[dict]:
        """Toggle an emoji reaction. Returns updated reaction summary."""
        async with self._uow as uow:
            await self._require_member(uow, chat_id, user_id)
            msg = await uow.messages.get(message_id)
            if msg is None:
                raise NotFoundError(f"Message {message_id} not found")
            if msg.chat_id != chat_id:
                raise NotFoundError("Message not in this chat")

            existing = await uow.reactions.get_by_message_user_emoji(message_id, user_id, emoji)
            if existing is not None:
                await uow.reactions.delete_by_message_user_emoji(message_id, user_id, emoji)
            else:
                reaction = MessageReaction(
                    id=uuid.uuid4(),
                    message_id=message_id,
                    user_id=user_id,
                    emoji=emoji,
                    created_at=datetime.now(UTC),
                )
                await uow.reactions.add(reaction)
            await uow.commit()

            all_reactions = await uow.reactions.list_for_message(message_id)

        summary = _aggregate_reactions(all_reactions)
        await self._pubsub.publish(
            f"chat:{chat_id}",
            {
                "type": "message.reaction",
                "data": {
                    "message_id": str(message_id),
                    "chat_id": str(chat_id),
                    "reactions": summary,
                },
            },
        )
        return summary

    async def get_reactions(self, chat_id: UUID, message_id: UUID, user_id: UUID) -> list[dict]:
        async with self._uow as uow:
            await self._require_member(uow, chat_id, user_id)
            await self._require_in_chat(uow, chat_id, message_id)
            reactions = await uow.reactions.list_for_message(message_id)
        return _aggregate_reactions(reactions)

    async def search_messages(
        self, chat_id: UUID, user_id: UUID, query: str, limit: int = 20
    ) -> list[MessageDTO]:
        async with self._uow as uow:
            membership = await uow.members.get_membership(chat_id, user_id)
            if membership is None:
                raise PermissionDeniedError("Not a member of this chat")
            if not query.strip():
                return []
            messages = await uow.messages.search(chat_id, query.strip(), limit)
            deleted_ids = set(await uow.message_deletes.list_deleted_message_ids(user_id, chat_id))
            return [_msg_to_dto(m) for m in messages if m.id not in deleted_ids]

    async def soft_delete(self, message_id: UUID, user_id: UUID) -> MessageDTO:
        async with self._uow as uow:
            msg = await uow.messages.get(message_id)
            if msg is None:
                raise NotFoundError(f"Message {message_id} not found")
            if msg.sender_id != user_id:
                raise PermissionDeniedError("Cannot delete another user's message")
            from dataclasses import replace

            msg = replace(msg, deleted_at=datetime.now(UTC))
            msg = await uow.messages.update(msg)
            await uow.commit()
        return _msg_to_dto(msg)

    async def clear_chat(self, chat_id: UUID, user_id: UUID) -> int:
        """Clear all messages in a chat for this user only (delete-for-me in bulk)."""
        async with self._uow as uow:
            membership = await uow.members.get_membership(chat_id, user_id)
            if membership is None:
                raise PermissionDeniedError("Not a member of this chat")
            count = await uow.message_deletes.clear_chat_for_user(chat_id, user_id)
            await uow.commit()
        # Tell only this user's own sockets to drop the cleared chat from view.
        await self._pubsub.publish(
            f"user:{user_id}",
            {"type": "chat.cleared", "data": {"chat_id": str(chat_id)}},
        )
        return count

    async def delete_message(
        self,
        chat_id: UUID,
        message_id: UUID,
        user_id: UUID,
        for_everyone: bool,
    ) -> MessageDTO:
        async with self._uow as uow:
            msg = await uow.messages.get(message_id)
            if msg is None:
                raise NotFoundError(f"Message {message_id} not found")
            if msg.chat_id != chat_id:
                raise NotFoundError("Message not in this chat")

            if for_everyone:
                if msg.sender_id != user_id:
                    membership = await uow.members.get_membership(chat_id, user_id)
                    from app.domain.value_objects.enums import MemberRole

                    if membership is None or membership.role != MemberRole.ADMIN:
                        raise PermissionDeniedError(
                            "Only the sender or an admin can delete for everyone"
                        )
                from dataclasses import replace

                msg = replace(msg, deleted_at=datetime.now(UTC))
                msg = await uow.messages.update(msg)
            else:
                existing = await uow.message_deletes.get_by_message_and_user(message_id, user_id)
                if existing is None:
                    md = MessageDelete(
                        id=uuid.uuid4(),
                        message_id=message_id,
                        user_id=user_id,
                        deleted_at=datetime.now(UTC),
                    )
                    await uow.message_deletes.add(md)
            await uow.commit()

        msg_dto = _msg_to_dto(msg)

        if for_everyone:
            await self._pubsub.publish(
                f"chat:{chat_id}",
                {
                    "type": "message.deleted",
                    "data": {
                        "message_id": str(message_id),
                        "chat_id": str(chat_id),
                        "for_everyone": True,
                    },
                },
            )
        else:
            await self._pubsub.publish(
                f"user:{user_id}",
                {
                    "type": "message.deleted",
                    "data": {
                        "message_id": str(message_id),
                        "chat_id": str(chat_id),
                        "for_everyone": False,
                    },
                },
            )
        return msg_dto
