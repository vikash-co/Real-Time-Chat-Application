"""Repository + Unit of Work port protocols (Phase 3 §C, ADR-006).

Application services depend on these interfaces, never on SQLAlchemy sessions.
Concrete implementations live in ``app.infrastructure.db.repositories``.
"""

from __future__ import annotations

from typing import Protocol, TypeVar, runtime_checkable
from uuid import UUID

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

T = TypeVar("T")


@runtime_checkable
class Repository(Protocol[T]):
    """Generic CRUD contract shared by all repositories (DRY base)."""

    async def get(self, id: UUID) -> T | None: ...

    async def add(self, entity: T) -> T: ...

    async def update(self, entity: T) -> T: ...

    async def delete(self, id: UUID) -> None: ...


@runtime_checkable
class UserRepository(Repository[User], Protocol):
    async def get_by_username(self, username: str) -> User | None: ...

    async def get_by_email(self, email: str) -> User | None: ...


@runtime_checkable
class DeviceRepository(Repository[Device], Protocol):
    async def list_for_user(self, user_id: UUID) -> list[Device]: ...


@runtime_checkable
class RefreshTokenRepository(Repository[RefreshToken], Protocol):
    async def get_by_hash(self, token_hash: str) -> RefreshToken | None: ...

    async def revoke_for_device(self, user_id: UUID, device_id: UUID) -> None: ...


@runtime_checkable
class ChatRepository(Repository[Chat], Protocol):
    async def get_direct_by_key(self, dm_key: str) -> Chat | None: ...

    async def list_for_user(
        self, user_id: UUID, cursor: Cursor | None, limit: int
    ) -> Page[Chat]: ...


@runtime_checkable
class ChatMemberRepository(Repository[ChatMember], Protocol):
    async def get(self, id: UUID) -> ChatMember | None: ...

    async def get_membership(self, chat_id: UUID, user_id: UUID) -> ChatMember | None: ...

    async def list_for_chat(self, chat_id: UUID) -> list[ChatMember]: ...


@runtime_checkable
class MessageRepository(Repository[Message], Protocol):
    async def list_for_chat(
        self, chat_id: UUID, cursor: Cursor | None, limit: int
    ) -> Page[Message]: ...

    async def get_by_client_id(self, chat_id: UUID, client_id: str) -> Message | None: ...

    async def add_with_client_id(
        self, entity: Message, client_id: str | None
    ) -> Message: ...

    async def count_unread(
        self, chat_id: UUID, user_id: UUID, after_message_id: UUID | None
    ) -> int: ...

    async def get_last_for_chat(self, chat_id: UUID) -> Message | None: ...

    async def search(self, chat_id: UUID, query: str, limit: int = 20) -> list[Message]: ...


@runtime_checkable
class AttachmentRepository(Repository[Attachment], Protocol):
    async def list_for_message(self, message_id: UUID) -> list[Attachment]: ...


@runtime_checkable
class ReceiptRepository(Repository[MessageReceipt], Protocol):
    async def upsert(
        self, message_id: UUID, user_id: UUID, status: ReceiptStatus
    ) -> MessageReceipt: ...

    async def list_for_message(self, message_id: UUID) -> list[MessageReceipt]: ...


@runtime_checkable
class FriendRequestRepository(Repository[FriendRequest], Protocol):
    async def get_by_users(
        self, from_id: UUID, to_id: UUID
    ) -> FriendRequest | None: ...

    async def list_incoming(self, user_id: UUID) -> list[FriendRequest]: ...

    async def list_outgoing(self, user_id: UUID) -> list[FriendRequest]: ...

    async def list_friends(self, user_id: UUID) -> list[User]: ...

    async def update_status(self, id: UUID, status: FriendStatus) -> FriendRequest: ...


@runtime_checkable
class MessageDeleteRepository(Repository[MessageDelete], Protocol):
    async def get_by_message_and_user(
        self, message_id: UUID, user_id: UUID
    ) -> MessageDelete | None: ...

    async def list_deleted_message_ids(self, user_id: UUID, chat_id: UUID) -> list[UUID]: ...


@runtime_checkable
class MessageReactionRepository(Repository[MessageReaction], Protocol):
    async def list_for_message(self, message_id: UUID) -> list[MessageReaction]: ...

    async def get_by_message_user_emoji(
        self, message_id: UUID, user_id: UUID, emoji: str
    ) -> MessageReaction | None: ...

    async def delete_by_message_user_emoji(
        self, message_id: UUID, user_id: UUID, emoji: str
    ) -> None: ...


@runtime_checkable
class UnitOfWork(Protocol):
    """Transactional boundary aggregating all repositories (ADR-006).

    Usage::

        async with uow:
            await uow.messages.add(message)
            await uow.commit()
    """

    users: UserRepository
    devices: DeviceRepository
    refresh_tokens: RefreshTokenRepository
    chats: ChatRepository
    members: ChatMemberRepository
    messages: MessageRepository
    attachments: AttachmentRepository
    receipts: ReceiptRepository
    friend_requests: FriendRequestRepository
    message_deletes: MessageDeleteRepository
    reactions: MessageReactionRepository

    async def __aenter__(self) -> "UnitOfWork": ...

    async def __aexit__(self, *exc: object) -> None: ...

    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...
