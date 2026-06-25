"""Authentication application service (Phase 4).

Depends only on repository ports and Settings — no FastAPI, no SQLAlchemy.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from uuid import UUID

from app.application.dto.auth import (
    AuthContext,
    DeviceInfo,
    LoginDTO,
    RegisterDTO,
    TokenPairDTO,
    UserDTO,
)
from app.application.ports.repositories import UnitOfWork
from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    token_hash,
    verify_password,
)
from app.domain.entities.entities import Device, RefreshToken, User
from app.domain.exceptions import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)


def _user_to_dto(user: User) -> UserDTO:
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


def _make_token_pair(
    user: User, device_id: UUID, settings: Settings
) -> tuple[TokenPairDTO, str, datetime]:
    access_token, _exp = create_access_token(user.id, device_id, settings)
    refresh_token, refresh_exp = create_refresh_token(user.id, device_id, settings)
    dto = TokenPairDTO(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=settings.access_token_ttl_seconds,
        user_id=user.id,
        username=user.username,
        display_name=user.display_name,
    )
    return dto, refresh_token, refresh_exp


class AuthService:
    def __init__(self, uow: UnitOfWork, settings: Settings) -> None:
        self._uow = uow
        self._settings = settings

    async def register(self, dto: RegisterDTO) -> UserDTO:
        # Normalize so stored values are always lowercase/trimmed and login matches.
        username = dto.username.strip().lower()
        email = dto.email.strip().lower()
        async with self._uow as uow:
            if await uow.users.get_by_username(username) is not None:
                raise ConflictError(f"Username '{username}' already taken")
            if await uow.users.get_by_email(email) is not None:
                raise ConflictError(f"Email '{email}' already registered")

            now = datetime.now(UTC)
            user = User(
                id=uuid.uuid4(),
                username=username,
                email=email,
                password_hash=hash_password(dto.password),
                display_name=dto.display_name.strip(),
                created_at=now,
            )
            user = await uow.users.add(user)
            await uow.commit()
            return _user_to_dto(user)

    async def login(self, dto: LoginDTO) -> TokenPairDTO:
        async with self._uow as uow:
            user = await uow.users.get_by_username(dto.username.strip().lower())
            if user is None or not verify_password(dto.password, user.password_hash):
                raise PermissionDeniedError("Invalid credentials")

            now = datetime.now(UTC)
            device = Device(
                id=uuid.uuid4(),
                user_id=user.id,
                name=dto.device.name,
                platform=dto.device.platform,
                created_at=now,
                last_seen_at=now,
            )
            device = await uow.devices.add(device)

            pair, refresh_raw, refresh_exp = _make_token_pair(user, device.id, self._settings)
            rt = RefreshToken(
                id=uuid.uuid4(),
                user_id=user.id,
                device_id=device.id,
                token_hash=token_hash(refresh_raw),
                expires_at=refresh_exp,
                created_at=now,
            )
            await uow.refresh_tokens.add(rt)
            await uow.commit()
            return pair

    async def refresh(self, refresh_token_str: str) -> TokenPairDTO:
        try:
            data = decode_refresh_token(refresh_token_str, self._settings)
        except Exception as exc:
            raise PermissionDeniedError("Invalid refresh token") from exc

        async with self._uow as uow:
            th = token_hash(refresh_token_str)
            rt = await uow.refresh_tokens.get_by_hash(th)
            if rt is None or not rt.is_active:
                raise PermissionDeniedError("Refresh token revoked or not found")

            user = await uow.users.get(UUID(data["sub"]))
            if user is None:
                raise NotFoundError("User not found")

            device_id = UUID(data["device_id"])
            # Revoke old refresh token (rotation)
            await uow.refresh_tokens.revoke_for_device(user.id, device_id)

            now = datetime.now(UTC)
            pair, refresh_raw, refresh_exp = _make_token_pair(user, device_id, self._settings)
            new_rt = RefreshToken(
                id=uuid.uuid4(),
                user_id=user.id,
                device_id=device_id,
                token_hash=token_hash(refresh_raw),
                expires_at=refresh_exp,
                created_at=now,
            )
            await uow.refresh_tokens.add(new_rt)
            await uow.commit()
            return pair

    async def logout(self, ctx: AuthContext) -> None:
        async with self._uow as uow:
            await uow.refresh_tokens.revoke_for_device(ctx.user_id, ctx.device_id)
            await uow.commit()

    async def current_user(self, access_token: str) -> AuthContext:
        try:
            data = decode_access_token(access_token, self._settings)
        except Exception as exc:
            raise PermissionDeniedError("Invalid or expired token") from exc
        return AuthContext(user_id=UUID(data["sub"]), device_id=UUID(data["device_id"]))
