"""Friend request and contacts HTTP endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.application.services.friend_service import FriendService
from app.core.di import PubSubDep, UoWDep
from app.domain.entities.entities import FriendRequest
from app.domain.exceptions import ConflictError, NotFoundError, PermissionDeniedError
from app.presentation.http.deps import AuthCtxDep
from app.presentation.http.schemas.chat import UserProfileOut
from app.presentation.http.schemas.friends import FriendRequestOut, SendFriendRequestBody

router = APIRouter(tags=["friends"])


def _svc(uow: UoWDep, pubsub: PubSubDep) -> FriendService:
    return FriendService(uow, pubsub)


def _handle_domain(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": str(exc)}
        )
    if isinstance(exc, ConflictError):
        return HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail={"code": "conflict", "message": str(exc)}
        )
    if isinstance(exc, PermissionDeniedError):
        return HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail={"code": "forbidden", "message": str(exc)}
        )
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


async def _enrich(req: FriendRequest, uow: UoWDep) -> FriendRequestOut:
    async with uow as u:
        from_user = await u.users.get(req.from_user_id)
        to_user = await u.users.get(req.to_user_id)
    return FriendRequestOut(
        id=req.id,
        from_user_id=req.from_user_id,
        to_user_id=req.to_user_id,
        from_username=from_user.username if from_user else str(req.from_user_id),
        to_username=to_user.username if to_user else str(req.to_user_id),
        from_display_name=from_user.display_name if from_user else "",
        to_display_name=to_user.display_name if to_user else "",
        status=req.status,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


# ---------------------------------------------------------------------------
# User search
# ---------------------------------------------------------------------------


@router.get("/users/search", response_model=UserProfileOut)
async def search_user(
    username: str,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> UserProfileOut:
    try:
        user = await _svc(uow, pubsub).search_user(username)
    except (NotFoundError, ConflictError, PermissionDeniedError) as exc:
        raise _handle_domain(exc) from exc
    return UserProfileOut(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        avatar_key=user.avatar_key,
        status_text=user.status_text,
        last_seen_at=user.last_seen_at,
        created_at=user.created_at,
    )


# ---------------------------------------------------------------------------
# Friend requests
# ---------------------------------------------------------------------------


@router.post(
    "/friends/requests", response_model=FriendRequestOut, status_code=status.HTTP_201_CREATED
)
async def send_friend_request(
    body: SendFriendRequestBody,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> FriendRequestOut:
    try:
        req = await _svc(uow, pubsub).send_request(ctx.user_id, body.to_username)
    except (NotFoundError, ConflictError, PermissionDeniedError) as exc:
        raise _handle_domain(exc) from exc
    return await _enrich(req, uow)


@router.get("/friends/requests/incoming", response_model=list[FriendRequestOut])
async def list_incoming(
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> list[FriendRequestOut]:
    reqs = await _svc(uow, pubsub).list_incoming(ctx.user_id)
    return [await _enrich(r, uow) for r in reqs]


@router.get("/friends/requests/outgoing", response_model=list[FriendRequestOut])
async def list_outgoing(
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> list[FriendRequestOut]:
    reqs = await _svc(uow, pubsub).list_outgoing(ctx.user_id)
    return [await _enrich(r, uow) for r in reqs]


@router.post("/friends/requests/{request_id}/accept", response_model=FriendRequestOut)
async def accept_request(
    request_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> FriendRequestOut:
    try:
        req = await _svc(uow, pubsub).respond_request(request_id, ctx.user_id, accept=True)
    except (NotFoundError, ConflictError, PermissionDeniedError) as exc:
        raise _handle_domain(exc) from exc
    return await _enrich(req, uow)


@router.post("/friends/requests/{request_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
async def reject_request(
    request_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> None:
    try:
        await _svc(uow, pubsub).respond_request(request_id, ctx.user_id, accept=False)
    except (NotFoundError, ConflictError, PermissionDeniedError) as exc:
        raise _handle_domain(exc) from exc


@router.delete("/friends/requests/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_request(
    request_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> None:
    try:
        await _svc(uow, pubsub).cancel_request(request_id, ctx.user_id)
    except (NotFoundError, ConflictError, PermissionDeniedError) as exc:
        raise _handle_domain(exc) from exc


# ---------------------------------------------------------------------------
# Friends list
# ---------------------------------------------------------------------------


@router.get("/friends", response_model=list[UserProfileOut])
async def list_friends(
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> list[UserProfileOut]:
    friends = await _svc(uow, pubsub).list_friends(ctx.user_id)
    return [
        UserProfileOut(
            id=f.id,
            username=f.username,
            email=f.email,
            display_name=f.display_name,
            avatar_key=f.avatar_key,
            status_text=f.status_text,
            last_seen_at=f.last_seen_at,
            created_at=f.created_at,
        )
        for f in friends
    ]


# ---------------------------------------------------------------------------
# Block / unblock
# ---------------------------------------------------------------------------


@router.post("/friends/{user_id}/block", status_code=status.HTTP_204_NO_CONTENT)
async def block_user(
    user_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> None:
    await _svc(uow, pubsub).block_user(ctx.user_id, user_id)


@router.delete("/friends/{user_id}/block", status_code=status.HTTP_204_NO_CONTENT)
async def unblock_user(
    user_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> None:
    await _svc(uow, pubsub).unblock_user(ctx.user_id, user_id)
