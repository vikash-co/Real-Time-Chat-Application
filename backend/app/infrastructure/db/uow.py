"""SQLAlchemy Unit of Work (ADR-006, Phase 3 §C).

Aggregates all repositories behind a single transactional boundary. Application
services open a ``async with uow`` block, operate on repositories, and call
``uow.commit()`` or let the context manager roll back on exception.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.db.repositories.repos import (
    AttachmentRepo,
    ChatMemberRepo,
    ChatRepo,
    DeviceRepo,
    FriendRequestRepo,
    MessageDeleteRepo,
    MessageReactionRepo,
    MessageRepo,
    PinnedMessageRepo,
    ReceiptRepo,
    RefreshTokenRepo,
    StarredMessageRepo,
    UserRepo,
)


class SQLAlchemyUnitOfWork:
    """Concrete UnitOfWork backed by an async SQLAlchemy session."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __aenter__(self) -> SQLAlchemyUnitOfWork:
        self._session: AsyncSession = self._session_factory()
        self.users = UserRepo(self._session)
        self.devices = DeviceRepo(self._session)
        self.refresh_tokens = RefreshTokenRepo(self._session)
        self.chats = ChatRepo(self._session)
        self.members = ChatMemberRepo(self._session)
        self.messages = MessageRepo(self._session)
        self.attachments = AttachmentRepo(self._session)
        self.receipts = ReceiptRepo(self._session)
        self.friend_requests = FriendRequestRepo(self._session)
        self.message_deletes = MessageDeleteRepo(self._session)
        self.reactions = MessageReactionRepo(self._session)
        self.pinned = PinnedMessageRepo(self._session)
        self.starred = StarredMessageRepo(self._session)
        return self

    async def __aexit__(self, *exc: object) -> None:
        if exc[0] is not None:
            await self.rollback()
        await self._session.close()

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
