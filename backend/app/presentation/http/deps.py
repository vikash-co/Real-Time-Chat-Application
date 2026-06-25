"""FastAPI dependency factories for auth and RBAC (Phase 4/5).

``get_auth_context`` is the primary guard; ``require_member`` / ``require_admin``
build on top of it for chat-scoped authorization.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.application.dto.auth import AuthContext
from app.application.services.auth_service import AuthService
from app.core.config import Settings, get_settings
from app.core.di import UoWDep, get_uow
from app.domain.exceptions import PermissionDeniedError
from app.infrastructure.db.uow import SQLAlchemyUnitOfWork

_bearer = HTTPBearer(auto_error=False)


def _get_settings() -> Settings:
    return get_settings()


async def get_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    uow: UoWDep,
    settings: Annotated[Settings, Depends(_get_settings)],
) -> AuthContext:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "missing_token", "message": "Bearer token required"},
            headers={"WWW-Authenticate": "Bearer"},
        )
    svc = AuthService(uow, settings)
    try:
        return await svc.current_user(credentials.credentials)
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_token", "message": str(exc)},
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


AuthCtxDep = Annotated[AuthContext, Depends(get_auth_context)]


async def require_member(
    chat_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
) -> AuthContext:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "not_a_member", "message": "You are not a member of this chat"},
        )
    return ctx


async def require_admin(
    chat_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
) -> AuthContext:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail={"code": "not_a_member"})
    from app.domain.value_objects.enums import MemberRole
    if membership.role != MemberRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "not_admin", "message": "Admin role required"},
        )
    return ctx
