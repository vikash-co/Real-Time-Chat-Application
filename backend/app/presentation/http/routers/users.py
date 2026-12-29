"""Users router — /users/me, /users/{id}, presence (Phase 5+)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.application.services.chat_service import UserService
from app.core.di import PresenceDep, UoWDep
from app.domain.exceptions import NotFoundError
from app.presentation.http.deps import AuthCtxDep
from app.presentation.http.schemas.chat import PresenceOut, UpdateProfileRequest, UserProfileOut

router = APIRouter(prefix="/users", tags=["users"])


def _svc(uow: UoWDep) -> UserService:
    return UserService(uow)


def _to_profile(user: object) -> UserProfileOut:
    from app.application.dto.auth import UserDTO

    u: UserDTO = user  # type: ignore[assignment]
    return UserProfileOut(
        id=u.id,
        username=u.username,
        email=u.email,
        display_name=u.display_name,
        avatar_key=u.avatar_key,
        status_text=u.status_text,
        last_seen_at=u.last_seen_at,
        created_at=u.created_at,
    )


@router.get("/me", response_model=UserProfileOut)
async def get_me(ctx: AuthCtxDep, uow: UoWDep) -> UserProfileOut:
    try:
        user = await _svc(uow).get(ctx.user_id)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return _to_profile(user)


@router.patch("/me", response_model=UserProfileOut)
async def update_me(body: UpdateProfileRequest, ctx: AuthCtxDep, uow: UoWDep) -> UserProfileOut:
    user = await _svc(uow).update_profile(
        ctx.user_id,
        display_name=body.display_name,
        status_text=body.status_text,
    )
    return _to_profile(user)


@router.get("/{user_id}", response_model=UserProfileOut)
async def get_user(user_id: UUID, ctx: AuthCtxDep, uow: UoWDep) -> UserProfileOut:
    try:
        user = await _svc(uow).get(user_id)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return _to_profile(user)


@router.get("/{user_id}/presence", response_model=PresenceOut)
async def get_presence(user_id: UUID, ctx: AuthCtxDep, presence: PresenceDep) -> PresenceOut:
    is_online = await presence.is_online(user_id)
    return PresenceOut(user_id=user_id, is_online=is_online)


@router.post("/me/presence/ping", status_code=status.HTTP_204_NO_CONTENT)
async def ping_presence(ctx: AuthCtxDep, presence: PresenceDep) -> None:
    """Extend online TTL. Call every 60s from the client."""
    await presence.set_online(ctx.user_id, ctx.device_id)
