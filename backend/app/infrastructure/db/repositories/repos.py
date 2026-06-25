"""Concrete SQLAlchemy repository implementations (Phase 3/5).

Every domain-specific query method lives here. Generic CRUD is inherited from
``SQLAlchemyRepository``. Application services depend only on the port protocols;
these classes are wired in the DI container.
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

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
from app.domain.value_objects.enums import FriendStatus, ReceiptStatus
from app.domain.value_objects.pagination import Cursor, Page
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
from app.infrastructure.db.repositories.base import SQLAlchemyRepository
from app.infrastructure.db.repositories.mappers import (
    attachment_to_entity,
    attachment_to_model,
    chat_to_entity,
    chat_to_model,
    device_to_entity,
    device_to_model,
    friend_request_to_entity,
    friend_request_to_model,
    member_to_entity,
    member_to_model,
    message_delete_to_entity,
    message_delete_to_model,
    message_to_entity,
    message_to_model,
    reaction_to_entity,
    reaction_to_model,
    receipt_to_entity,
    refresh_token_to_entity,
    refresh_token_to_model,
    user_to_entity,
    user_to_model,
)


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------


class UserRepo(SQLAlchemyRepository[UserModel, User]):
    model = UserModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, to_entity=user_to_entity, to_model=user_to_model)

    async def get_by_username(self, username: str) -> User | None:
        # Case-insensitive so "LoginTest" matches stored "logintest".
        return await self._first(
            self._select().where(func.lower(UserModel.username) == username.lower())
        )

    async def get_by_email(self, email: str) -> User | None:
        # Case-insensitive — emails are not case-sensitive in practice.
        return await self._first(
            self._select().where(func.lower(UserModel.email) == email.lower())
        )


# ---------------------------------------------------------------------------
# Device
# ---------------------------------------------------------------------------


class DeviceRepo(SQLAlchemyRepository[DeviceModel, Device]):
    model = DeviceModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, to_entity=device_to_entity, to_model=device_to_model)

    async def list_for_user(self, user_id: UUID) -> list[Device]:
        return await self._all(self._select().where(DeviceModel.user_id == user_id))


# ---------------------------------------------------------------------------
# RefreshToken
# ---------------------------------------------------------------------------


class RefreshTokenRepo(SQLAlchemyRepository[RefreshTokenModel, RefreshToken]):
    model = RefreshTokenModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(
            session,
            to_entity=refresh_token_to_entity,
            to_model=refresh_token_to_model,
        )

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        return await self._first(
            self._select().where(RefreshTokenModel.token_hash == token_hash)
        )

    async def revoke_for_device(self, user_id: UUID, device_id: UUID) -> None:
        now = datetime.now(UTC)
        await self._session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.device_id == device_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


class ChatRepo(SQLAlchemyRepository[ChatModel, Chat]):
    model = ChatModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, to_entity=chat_to_entity, to_model=chat_to_model)

    async def get_direct_by_key(self, dm_key: str) -> Chat | None:
        return await self._first(self._select().where(ChatModel.dm_key == dm_key))

    async def list_for_user(
        self, user_id: UUID, cursor: Cursor | None, limit: int
    ) -> Page[Chat]:
        # Join chat_members to get chats the user belongs to, ordered newest-first.
        stmt = (
            select(ChatModel)
            .join(ChatMemberModel, ChatMemberModel.chat_id == ChatModel.id)
            .where(ChatMemberModel.user_id == user_id)
            .order_by(ChatModel.created_at.desc(), ChatModel.id.desc())
        )
        if cursor is not None:
            stmt = stmt.where(
                (ChatModel.created_at < cursor.created_at)
                | (
                    (ChatModel.created_at == cursor.created_at)
                    & (ChatModel.id < cursor.id)
                )
            )
        stmt = stmt.limit(limit + 1)
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        has_more = len(rows) > limit
        items_raw = rows[:limit]
        items = [chat_to_entity(r) for r in items_raw]
        next_cursor: Cursor | None = None
        if has_more and items:
            last = items[-1]
            next_cursor = Cursor(created_at=last.created_at, id=last.id)
        return Page(items=items, next_cursor=next_cursor, has_more=has_more)


# ---------------------------------------------------------------------------
# ChatMember
# ---------------------------------------------------------------------------


class ChatMemberRepo(SQLAlchemyRepository[ChatMemberModel, ChatMember]):
    model = ChatMemberModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, to_entity=member_to_entity, to_model=member_to_model)

    async def get_membership(self, chat_id: UUID, user_id: UUID) -> ChatMember | None:
        return await self._first(
            self._select().where(
                ChatMemberModel.chat_id == chat_id,
                ChatMemberModel.user_id == user_id,
            )
        )

    async def list_for_chat(self, chat_id: UUID) -> list[ChatMember]:
        return await self._all(self._select().where(ChatMemberModel.chat_id == chat_id))


# ---------------------------------------------------------------------------
# Message
# ---------------------------------------------------------------------------


class MessageRepo(SQLAlchemyRepository[MessageModel, Message]):
    model = MessageModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, to_entity=message_to_entity, to_model=message_to_model)

    def _msg_select(self):
        return select(MessageModel).options(selectinload(MessageModel.attachments))

    async def _fetch_one(self, stmt) -> Message | None:
        result = await self._session.execute(stmt)
        instance = result.unique().scalar_one_or_none()
        return message_to_entity(instance) if instance is not None else None

    async def _fetch_all(self, stmt) -> list[Message]:
        result = await self._session.execute(stmt)
        return [message_to_entity(r) for r in result.unique().scalars().all()]

    async def get(self, id: UUID) -> Message | None:
        return await self._fetch_one(self._msg_select().where(MessageModel.id == id))

    async def update(self, entity: Message) -> Message:
        instance = await self._session.merge(message_to_model(entity))
        await self._session.flush()
        return await self._fetch_one(self._msg_select().where(MessageModel.id == instance.id))  # type: ignore[return-value]

    async def list_for_chat(
        self, chat_id: UUID, cursor: Cursor | None, limit: int
    ) -> Page[Message]:
        stmt = (
            self._msg_select()
            .where(MessageModel.chat_id == chat_id)
            .order_by(MessageModel.created_at.desc(), MessageModel.id.desc())
        )
        if cursor is not None:
            stmt = stmt.where(
                (MessageModel.created_at < cursor.created_at)
                | (
                    (MessageModel.created_at == cursor.created_at)
                    & (MessageModel.id < cursor.id)
                )
            )
        stmt = stmt.limit(limit + 1)
        rows = await self._fetch_all(stmt)
        has_more = len(rows) > limit
        items = rows[:limit]
        next_cursor: Cursor | None = None
        if has_more and items:
            last = items[-1]
            next_cursor = Cursor(created_at=last.created_at, id=last.id)
        return Page(items=items, next_cursor=next_cursor, has_more=has_more)

    async def get_by_client_id(self, chat_id: UUID, client_id: str) -> Message | None:
        return await self._fetch_one(
            self._msg_select().where(
                MessageModel.chat_id == chat_id,
                MessageModel.client_id == client_id,
            )
        )

    async def count_unread(
        self, chat_id: UUID, user_id: UUID, after_message_id: UUID | None
    ) -> int:
        if after_message_id is None:
            stmt = (
                select(func.count(MessageModel.id))
                .select_from(MessageModel)
                .where(
                    MessageModel.chat_id == chat_id,
                    MessageModel.sender_id != user_id,
                    MessageModel.deleted_at.is_(None),
                )
            )
        else:
            sub = (
                select(MessageModel.created_at)
                .where(MessageModel.id == after_message_id)
                .scalar_subquery()
            )
            stmt = (
                select(func.count(MessageModel.id))
                .select_from(MessageModel)
                .where(
                    MessageModel.chat_id == chat_id,
                    MessageModel.sender_id != user_id,
                    MessageModel.deleted_at.is_(None),
                    MessageModel.created_at > sub,
                )
            )
        result = await self._session.execute(stmt)
        return result.scalar_one()

    async def get_last_for_chat(self, chat_id: UUID) -> Message | None:
        return await self._fetch_one(
            self._msg_select()
            .where(MessageModel.chat_id == chat_id, MessageModel.deleted_at.is_(None))
            .order_by(MessageModel.created_at.desc())
            .limit(1)
        )

    async def add_with_client_id(
        self, entity: Message, client_id: str | None
    ) -> Message:
        instance = message_to_model(entity, client_id=client_id)
        self._session.add(instance)
        await self._session.flush()
        return await self._fetch_one(self._msg_select().where(MessageModel.id == instance.id))  # type: ignore[return-value]

    async def search(self, chat_id: UUID, query: str, limit: int = 20) -> list[Message]:
        stmt = (
            self._msg_select()
            .where(
                MessageModel.chat_id == chat_id,
                MessageModel.deleted_at.is_(None),
                MessageModel.body.ilike(f"%{query}%"),
            )
            .order_by(MessageModel.created_at.desc())
            .limit(limit)
        )
        return await self._fetch_all(stmt)


# ---------------------------------------------------------------------------
# Attachment
# ---------------------------------------------------------------------------


class AttachmentRepo(SQLAlchemyRepository[AttachmentModel, Attachment]):
    model = AttachmentModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(
            session,
            to_entity=attachment_to_entity,
            to_model=attachment_to_model,
        )

    async def list_for_message(self, message_id: UUID) -> list[Attachment]:
        return await self._all(
            self._select().where(AttachmentModel.message_id == message_id)
        )


# ---------------------------------------------------------------------------
# Receipt
# ---------------------------------------------------------------------------


class ReceiptRepo(SQLAlchemyRepository[MessageReceiptModel, MessageReceipt]):
    model = MessageReceiptModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(
            session,
            to_entity=receipt_to_entity,
            to_model=lambda e: MessageReceiptModel(
                id=e.id,
                message_id=e.message_id,
                user_id=e.user_id,
                status=e.status.value,
                at=e.at,
            ),
        )

    async def list_for_message(self, message_id: UUID) -> list[MessageReceipt]:
        return await self._all(
            self._select().where(MessageReceiptModel.message_id == message_id)
        )

    async def upsert(
        self, message_id: UUID, user_id: UUID, status: ReceiptStatus
    ) -> MessageReceipt:
        existing = await self._first(
            self._select().where(
                MessageReceiptModel.message_id == message_id,
                MessageReceiptModel.user_id == user_id,
            )
        )
        now = datetime.now(UTC)
        if existing is not None:
            await self._session.execute(
                update(MessageReceiptModel)
                .where(
                    MessageReceiptModel.message_id == message_id,
                    MessageReceiptModel.user_id == user_id,
                )
                .values(status=status.value, at=now)
            )
            existing.status = status  # type: ignore[assignment]
            existing.at = now  # type: ignore[assignment]
            return existing
        import uuid as _uuid

        new_receipt = MessageReceipt(
            id=_uuid.uuid4(),
            message_id=message_id,
            user_id=user_id,
            status=status,
            at=now,
        )
        return await super().add(new_receipt)


# ---------------------------------------------------------------------------
# FriendRequest
# ---------------------------------------------------------------------------


class FriendRequestRepo(SQLAlchemyRepository[FriendRequestModel, FriendRequest]):
    model = FriendRequestModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(
            session,
            to_entity=friend_request_to_entity,
            to_model=friend_request_to_model,
        )

    async def get_by_users(
        self, from_id: UUID, to_id: UUID
    ) -> FriendRequest | None:
        return await self._first(
            self._select().where(
                FriendRequestModel.from_user_id == from_id,
                FriendRequestModel.to_user_id == to_id,
            )
        )

    async def list_incoming(self, user_id: UUID) -> list[FriendRequest]:
        return await self._all(
            self._select().where(
                FriendRequestModel.to_user_id == user_id,
                FriendRequestModel.status == FriendStatus.PENDING.value,
            )
        )

    async def list_outgoing(self, user_id: UUID) -> list[FriendRequest]:
        return await self._all(
            self._select().where(
                FriendRequestModel.from_user_id == user_id,
                FriendRequestModel.status == FriendStatus.PENDING.value,
            )
        )

    async def list_friends(self, user_id: UUID) -> list[User]:
        stmt = (
            select(UserModel)
            .join(
                FriendRequestModel,
                (
                    (
                        (FriendRequestModel.from_user_id == user_id)
                        & (FriendRequestModel.to_user_id == UserModel.id)
                    )
                    | (
                        (FriendRequestModel.to_user_id == user_id)
                        & (FriendRequestModel.from_user_id == UserModel.id)
                    )
                ),
            )
            .where(FriendRequestModel.status == FriendStatus.ACCEPTED.value)
        )
        result = await self._session.execute(stmt)
        return [user_to_entity(row) for row in result.scalars().all()]

    async def update_status(self, id: UUID, status: FriendStatus) -> FriendRequest:
        now = datetime.now(UTC)
        await self._session.execute(
            update(FriendRequestModel)
            .where(FriendRequestModel.id == id)
            .values(status=status.value, updated_at=now)
        )
        updated = await self._session.get(FriendRequestModel, id)
        return friend_request_to_entity(updated)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# MessageDelete
# ---------------------------------------------------------------------------


class MessageDeleteRepo(SQLAlchemyRepository[MessageDeleteModel, MessageDelete]):
    model = MessageDeleteModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(
            session,
            to_entity=message_delete_to_entity,
            to_model=message_delete_to_model,
        )

    async def get_by_message_and_user(
        self, message_id: UUID, user_id: UUID
    ) -> MessageDelete | None:
        return await self._first(
            self._select().where(
                MessageDeleteModel.message_id == message_id,
                MessageDeleteModel.user_id == user_id,
            )
        )

    async def list_deleted_message_ids(self, user_id: UUID, chat_id: UUID) -> list[UUID]:
        stmt = (
            select(MessageDeleteModel.message_id)
            .join(MessageModel, MessageModel.id == MessageDeleteModel.message_id)
            .where(
                MessageDeleteModel.user_id == user_id,
                MessageModel.chat_id == chat_id,
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def clear_chat_for_user(self, chat_id: UUID, user_id: UUID) -> int:
        """Record a delete-for-me for every message in the chat not already cleared.

        Implements WhatsApp-style "Clear chat": messages vanish for this user only;
        other participants are unaffected. Returns the number of messages cleared.
        """
        already = select(MessageDeleteModel.message_id).where(
            MessageDeleteModel.user_id == user_id
        )
        to_clear = await self._session.execute(
            select(MessageModel.id).where(
                MessageModel.chat_id == chat_id,
                MessageModel.id.notin_(already),
            )
        )
        ids = list(to_clear.scalars().all())
        now = datetime.now(UTC)
        import uuid as _uuid

        for mid in ids:
            self._session.add(
                MessageDeleteModel(
                    id=_uuid.uuid4(),
                    message_id=mid,
                    user_id=user_id,
                    deleted_at=now,
                )
            )
        return len(ids)


# ---------------------------------------------------------------------------
# MessageReaction
# ---------------------------------------------------------------------------


class MessageReactionRepo(SQLAlchemyRepository[MessageReactionModel, MessageReaction]):
    model = MessageReactionModel

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(
            session,
            to_entity=reaction_to_entity,
            to_model=reaction_to_model,
        )

    async def list_for_message(self, message_id: UUID) -> list[MessageReaction]:
        return await self._all(
            self._select().where(MessageReactionModel.message_id == message_id)
        )

    async def get_by_message_user_emoji(
        self, message_id: UUID, user_id: UUID, emoji: str
    ) -> MessageReaction | None:
        return await self._first(
            self._select().where(
                MessageReactionModel.message_id == message_id,
                MessageReactionModel.user_id == user_id,
                MessageReactionModel.emoji == emoji,
            )
        )

    async def delete_by_message_user_emoji(
        self, message_id: UUID, user_id: UUID, emoji: str
    ) -> None:
        from sqlalchemy import delete as sql_delete
        await self._session.execute(
            sql_delete(MessageReactionModel).where(
                MessageReactionModel.message_id == message_id,
                MessageReactionModel.user_id == user_id,
                MessageReactionModel.emoji == emoji,
            )
        )


# ---------------------------------------------------------------------------
# PinnedMessage (direct ORM — no domain entity needed)
# ---------------------------------------------------------------------------


class PinnedMessageRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_chat(self, chat_id: UUID) -> list[dict]:
        from app.infrastructure.db.models.models import PinnedMessageModel
        stmt = (
            select(MessageModel).options(selectinload(MessageModel.attachments))
            .join(PinnedMessageModel, PinnedMessageModel.message_id == MessageModel.id)
            .where(PinnedMessageModel.chat_id == chat_id)
            .order_by(PinnedMessageModel.pinned_at.desc())
        )
        result = await self._session.execute(stmt)
        msgs = result.unique().scalars().all()
        return [message_to_entity(m) for m in msgs]

    async def pin(self, chat_id: UUID, message_id: UUID, user_id: UUID) -> None:
        from app.infrastructure.db.models.models import PinnedMessageModel
        from datetime import UTC, datetime
        import uuid as _uuid
        existing = await self._session.execute(
            select(PinnedMessageModel).where(
                PinnedMessageModel.chat_id == chat_id,
                PinnedMessageModel.message_id == message_id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            return
        pm = PinnedMessageModel(
            id=_uuid.uuid4(),
            chat_id=chat_id,
            message_id=message_id,
            pinned_by=user_id,
            pinned_at=datetime.now(UTC),
        )
        self._session.add(pm)
        await self._session.flush()

    async def unpin(self, chat_id: UUID, message_id: UUID) -> None:
        from app.infrastructure.db.models.models import PinnedMessageModel
        from sqlalchemy import delete as sql_delete
        await self._session.execute(
            sql_delete(PinnedMessageModel).where(
                PinnedMessageModel.chat_id == chat_id,
                PinnedMessageModel.message_id == message_id,
            )
        )


# ---------------------------------------------------------------------------
# StarredMessage
# ---------------------------------------------------------------------------


class StarredMessageRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_user(self, user_id: UUID) -> list:
        from app.infrastructure.db.models.models import StarredMessageModel
        stmt = (
            select(MessageModel).options(selectinload(MessageModel.attachments))
            .join(StarredMessageModel, StarredMessageModel.message_id == MessageModel.id)
            .where(StarredMessageModel.user_id == user_id)
            .order_by(StarredMessageModel.starred_at.desc())
        )
        result = await self._session.execute(stmt)
        return [message_to_entity(m) for m in result.unique().scalars().all()]

    async def is_starred(self, user_id: UUID, message_id: UUID) -> bool:
        from app.infrastructure.db.models.models import StarredMessageModel
        r = await self._session.execute(
            select(StarredMessageModel).where(
                StarredMessageModel.user_id == user_id,
                StarredMessageModel.message_id == message_id,
            )
        )
        return r.scalar_one_or_none() is not None

    async def star(self, user_id: UUID, message_id: UUID) -> None:
        from app.infrastructure.db.models.models import StarredMessageModel
        from datetime import UTC, datetime
        import uuid as _uuid
        if await self.is_starred(user_id, message_id):
            return
        self._session.add(StarredMessageModel(
            id=_uuid.uuid4(),
            user_id=user_id,
            message_id=message_id,
            starred_at=datetime.now(UTC),
        ))
        await self._session.flush()

    async def unstar(self, user_id: UUID, message_id: UUID) -> None:
        from app.infrastructure.db.models.models import StarredMessageModel
        from sqlalchemy import delete as sql_delete
        await self._session.execute(
            sql_delete(StarredMessageModel).where(
                StarredMessageModel.user_id == user_id,
                StarredMessageModel.message_id == message_id,
            )
        )
