"""Auth router — /auth/register|login|refresh|logout (Phase 4)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.application.dto.auth import DeviceInfo, LoginDTO, RegisterDTO
from app.application.services.auth_service import AuthService
from app.core.config import get_settings
from app.core.di import UoWDep
from app.domain.exceptions import ConflictError, PermissionDeniedError
from app.presentation.http.deps import AuthCtxDep
from app.presentation.http.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _svc(uow: UoWDep) -> AuthService:
    return AuthService(uow, get_settings())


@router.post("/register", response_model=dict, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, uow: UoWDep) -> dict:
    svc = _svc(uow)
    try:
        user = await svc.register(
            RegisterDTO(
                username=body.username,
                email=body.email,
                password=body.password,
                display_name=body.display_name,
                device=DeviceInfo(name=body.device.name, platform=body.device.platform),
            )
        )
    except ConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return {"id": str(user.id), "username": user.username, "display_name": user.display_name}


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, uow: UoWDep) -> TokenResponse:
    svc = _svc(uow)
    try:
        pair = await svc.login(
            LoginDTO(
                username=body.username,
                password=body.password,
                device=DeviceInfo(name=body.device.name, platform=body.device.platform),
            )
        )
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        token_type=pair.token_type,
        expires_in=pair.expires_in,
        user=UserOut(id=pair.user_id, username=pair.username, display_name=pair.display_name),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, uow: UoWDep) -> TokenResponse:
    svc = _svc(uow)
    try:
        pair = await svc.refresh(body.refresh_token)
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return TokenResponse(
        access_token=pair.access_token,
        refresh_token=pair.refresh_token,
        token_type=pair.token_type,
        expires_in=pair.expires_in,
        user=UserOut(id=pair.user_id, username=pair.username, display_name=pair.display_name),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(ctx: AuthCtxDep, uow: UoWDep) -> None:
    svc = _svc(uow)
    await svc.logout(ctx)
