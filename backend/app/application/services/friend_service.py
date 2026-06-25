"""Friend request / social graph application service."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from uuid import UUID

from app.application.dto.auth import UserDTO
from app.application.ports.infrastructure import PubSubPort
from app.application.ports.repositories import UnitOfWork
from app.domain.entities.entities import FriendRequest
from app.domain.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from app.domain.value_objects.enums import FriendStatus


def _user_to_dto(user: object) -> UserDTO:
    return UserDTO(
        id=user.id,  # type: ignore[attr-defined]
        username=user.username,  # type: ignore[attr-defined]
        email=user.email,  # type: ignore[attr-defined]
        display_name=user.display_name,  # type: ignore[attr-defined]
        avatar_key=user.avatar_key,  # type: ignore[attr-defined]
        status_text=user.status_text,  # type: ignore[attr-defined]
        last_seen_at=user.last_seen_at,  # type: ignore[attr-defined]
        created_at=user.created_at,  # type: ignore[attr-defined]
    )


class FriendService:
    def __init__(self, uow: UnitOfWork, pubsub: PubSubPort) -> None:
        self._uow = uow
        self._pubsub = pubsub

    async def search_user(self, username: str) -> UserDTO:
        async with self._uow as uow:
            user = await uow.users.get_by_username(username)
        if user is None:
            raise NotFoundError(f"User @{username} not found")
        return _user_to_dto(user)

    async def send_request(self, from_id: UUID, to_username: str) -> FriendRequest:
        async with self._uow as uow:
            target = await uow.users.get_by_username(to_username)
            if target is None:
                raise NotFoundError(f"User @{to_username} not found")
            if target.id == from_id:
                raise ConflictError("Cannot send a friend request to yourself")

            # Check reverse direction too — no duplicate in either direction
            existing = await uow.friend_requests.get_by_users(from_id, target.id)
            reverse = await uow.friend_requests.get_by_users(target.id, from_id)
            if existing is not None and existing.status == FriendStatus.PENDING:
                raise ConflictError("Friend request already sent")
            if existing is not None and existing.status == FriendStatus.ACCEPTED:
                raise ConflictError("Already friends")
            if reverse is not None and reverse.status == FriendStatus.PENDING:
                raise ConflictError("This user already sent you a request — accept it instead")
            if reverse is not None and reverse.status == FriendStatus.ACCEPTED:
                raise ConflictError("Already friends")

            now = datetime.now(UTC)
            req = FriendRequest(
                id=uuid.uuid4(),
                from_user_id=from_id,
                to_user_id=target.id,
                status=FriendStatus.PENDING,
                created_at=now,
                updated_at=now,
            )
            req = await uow.friend_requests.add(req)
            await uow.commit()

        await self._pubsub.publish(
            f"user:{target.id}",
            {
                "type": "friend_request.received",
                "data": {
                    "id": str(req.id),
                    "from_user_id": str(from_id),
                },
            },
        )
        return req

    async def respond_request(
        self, request_id: UUID, user_id: UUID, accept: bool
    ) -> FriendRequest:
        async with self._uow as uow:
            req = await uow.friend_requests.get(request_id)
            if req is None:
                raise NotFoundError("Friend request not found")
            if req.to_user_id != user_id:
                raise PermissionDeniedError("Not your request to respond to")
            if req.status != FriendStatus.PENDING:
                raise ConflictError("Request already responded to")

            new_status = FriendStatus.ACCEPTED if accept else FriendStatus.REJECTED
            req = await uow.friend_requests.update_status(request_id, new_status)
            await uow.commit()

        if accept:
            await self._pubsub.publish(
                f"user:{req.from_user_id}",
                {
                    "type": "friend_request.accepted",
                    "data": {
                        "id": str(req.id),
                        "from_user_id": str(req.from_user_id),
                        "to_user_id": str(req.to_user_id),
                    },
                },
            )
        return req

    async def cancel_request(self, request_id: UUID, user_id: UUID) -> None:
        async with self._uow as uow:
            req = await uow.friend_requests.get(request_id)
            if req is None:
                raise NotFoundError("Friend request not found")
            if req.from_user_id != user_id:
                raise PermissionDeniedError("Not your request to cancel")
            if req.status != FriendStatus.PENDING:
                raise ConflictError("Request is no longer pending")
            await uow.friend_requests.delete(request_id)
            await uow.commit()

    async def list_incoming(self, user_id: UUID) -> list[FriendRequest]:
        async with self._uow as uow:
            return await uow.friend_requests.list_incoming(user_id)

    async def list_outgoing(self, user_id: UUID) -> list[FriendRequest]:
        async with self._uow as uow:
            return await uow.friend_requests.list_outgoing(user_id)

    async def list_friends(self, user_id: UUID) -> list[UserDTO]:
        async with self._uow as uow:
            users = await uow.friend_requests.list_friends(user_id)
        return [_user_to_dto(u) for u in users]

    async def block_user(self, user_id: UUID, target_id: UUID) -> None:
        async with self._uow as uow:
            existing = await uow.friend_requests.get_by_users(user_id, target_id)
            reverse = await uow.friend_requests.get_by_users(target_id, user_id)
            now = datetime.now(UTC)

            req_to_update = existing or reverse
            if req_to_update is not None:
                await uow.friend_requests.update_status(req_to_update.id, FriendStatus.BLOCKED)
            else:
                req = FriendRequest(
                    id=uuid.uuid4(),
                    from_user_id=user_id,
                    to_user_id=target_id,
                    status=FriendStatus.BLOCKED,
                    created_at=now,
                    updated_at=now,
                )
                await uow.friend_requests.add(req)
            await uow.commit()

    async def unblock_user(self, user_id: UUID, target_id: UUID) -> None:
        async with self._uow as uow:
            existing = await uow.friend_requests.get_by_users(user_id, target_id)
            if existing is not None and existing.status == FriendStatus.BLOCKED:
                await uow.friend_requests.delete(existing.id)
                await uow.commit()
