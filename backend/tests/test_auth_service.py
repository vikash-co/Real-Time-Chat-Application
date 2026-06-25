"""Unit tests for AuthService — register, login, refresh rotation.

Uses an in-memory fake UoW so no real DB is needed. All state is stored in
plain dicts; the fake repos implement the Repository protocol minimally.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest

from app.application.dto.auth import DeviceInfo, LoginDTO, RegisterDTO
from app.application.services.auth_service import AuthService
from app.core.config import Settings
from app.core.security import hash_password, token_hash
from app.domain.entities.entities import Device, RefreshToken, User
from app.domain.exceptions import ConflictError, PermissionDeniedError
from app.domain.value_objects.pagination import Cursor, Page


# ---------------------------------------------------------------------------
# Fakes
# ---------------------------------------------------------------------------


class FakeUserRepo:
    def __init__(self) -> None:
        self._by_id: dict[UUID, User] = {}
        self._by_username: dict[str, User] = {}
        self._by_email: dict[str, User] = {}

    async def get(self, id: UUID) -> User | None:
        return self._by_id.get(id)

    async def get_by_username(self, username: str) -> User | None:
        return self._by_username.get(username)

    async def get_by_email(self, email: str) -> User | None:
        return self._by_email.get(email)

    async def add(self, entity: User) -> User:
        self._by_id[entity.id] = entity
        self._by_username[entity.username] = entity
        self._by_email[entity.email] = entity
        return entity

    async def update(self, entity: User) -> User:
        return await self.add(entity)

    async def delete(self, id: UUID) -> None:
        u = self._by_id.pop(id, None)
        if u:
            self._by_username.pop(u.username, None)
            self._by_email.pop(u.email, None)


class FakeDeviceRepo:
    def __init__(self) -> None:
        self._store: dict[UUID, Device] = {}

    async def get(self, id: UUID) -> Device | None:
        return self._store.get(id)

    async def add(self, entity: Device) -> Device:
        self._store[entity.id] = entity
        return entity

    async def update(self, entity: Device) -> Device:
        return await self.add(entity)

    async def delete(self, id: UUID) -> None:
        self._store.pop(id, None)

    async def list_for_user(self, user_id: UUID) -> list[Device]:
        return [d for d in self._store.values() if d.user_id == user_id]


class FakeRefreshTokenRepo:
    def __init__(self) -> None:
        self._by_id: dict[UUID, RefreshToken] = {}
        self._by_hash: dict[str, RefreshToken] = {}

    async def get(self, id: UUID) -> RefreshToken | None:
        return self._by_id.get(id)

    async def get_by_hash(self, h: str) -> RefreshToken | None:
        return self._by_hash.get(h)

    async def add(self, entity: RefreshToken) -> RefreshToken:
        self._by_id[entity.id] = entity
        self._by_hash[entity.token_hash] = entity
        return entity

    async def update(self, entity: RefreshToken) -> RefreshToken:
        return await self.add(entity)

    async def delete(self, id: UUID) -> None:
        rt = self._by_id.pop(id, None)
        if rt:
            self._by_hash.pop(rt.token_hash, None)

    async def revoke_for_device(self, user_id: UUID, device_id: UUID) -> None:
        for rt in list(self._by_id.values()):
            if rt.user_id == user_id and rt.device_id == device_id:
                from dataclasses import replace
                revoked = replace(rt, revoked_at=datetime.now(UTC))
                self._by_id[rt.id] = revoked
                self._by_hash[rt.token_hash] = revoked


class FakeUoW:
    """Minimal fake UnitOfWork — all repos backed by dicts."""

    def __init__(self) -> None:
        self.users = FakeUserRepo()
        self.devices = FakeDeviceRepo()
        self.refresh_tokens = FakeRefreshTokenRepo()
        self._committed = False

    async def __aenter__(self) -> "FakeUoW":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        pass

    async def commit(self) -> None:
        self._committed = True

    async def rollback(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        jwt_secret="test-secret-for-auth",
        access_token_ttl_seconds=900,
        refresh_token_ttl_seconds=86400,
    )


@pytest.fixture()
def uow() -> FakeUoW:
    return FakeUoW()


@pytest.fixture()
def svc(uow: FakeUoW, settings: Settings) -> AuthService:
    return AuthService(uow, settings)  # type: ignore[arg-type]


_DEVICE_INFO = DeviceInfo(name="iPhone", platform="ios")

_REGISTER_DTO = RegisterDTO(
    username="alice",
    email="alice@example.com",
    password="Password1!",
    display_name="Alice",
    device=_DEVICE_INFO,
)


# ---------------------------------------------------------------------------
# register
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_creates_user(svc: AuthService, uow: FakeUoW):
    user_dto = await svc.register(_REGISTER_DTO)
    assert user_dto.username == "alice"
    assert user_dto.email == "alice@example.com"
    assert uow._committed


@pytest.mark.asyncio
async def test_register_duplicate_username_raises(svc: AuthService):
    await svc.register(_REGISTER_DTO)
    with pytest.raises(ConflictError, match="Username"):
        await svc.register(_REGISTER_DTO)


@pytest.mark.asyncio
async def test_register_duplicate_email_raises(svc: AuthService):
    await svc.register(_REGISTER_DTO)
    dto2 = RegisterDTO(
        username="bob",
        email="alice@example.com",  # same email
        password="pass",
        display_name="Bob",
        device=_DEVICE_INFO,
    )
    with pytest.raises(ConflictError, match="Email"):
        await svc.register(dto2)


# ---------------------------------------------------------------------------
# login
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_login_returns_token_pair(svc: AuthService):
    await svc.register(_REGISTER_DTO)
    pair = await svc.login(LoginDTO(username="alice", password="Password1!", device=_DEVICE_INFO))
    assert pair.access_token
    assert pair.refresh_token
    assert pair.token_type == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password_raises(svc: AuthService):
    await svc.register(_REGISTER_DTO)
    with pytest.raises(PermissionDeniedError):
        await svc.login(LoginDTO(username="alice", password="wrong", device=_DEVICE_INFO))


@pytest.mark.asyncio
async def test_login_unknown_user_raises(svc: AuthService):
    with pytest.raises(PermissionDeniedError):
        await svc.login(LoginDTO(username="ghost", password="x", device=_DEVICE_INFO))


# ---------------------------------------------------------------------------
# refresh rotation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_refresh_issues_new_pair(svc: AuthService, settings: Settings):
    await svc.register(_REGISTER_DTO)
    pair = await svc.login(LoginDTO(username="alice", password="Password1!", device=_DEVICE_INFO))

    new_pair = await svc.refresh(pair.refresh_token)
    assert new_pair.access_token != pair.access_token
    assert new_pair.refresh_token != pair.refresh_token


@pytest.mark.asyncio
async def test_refresh_old_token_rejected(svc: AuthService):
    await svc.register(_REGISTER_DTO)
    pair = await svc.login(LoginDTO(username="alice", password="Password1!", device=_DEVICE_INFO))

    # First refresh — rotates the token
    await svc.refresh(pair.refresh_token)

    # Replaying the old refresh token must be rejected
    with pytest.raises(PermissionDeniedError):
        await svc.refresh(pair.refresh_token)


# ---------------------------------------------------------------------------
# current_user
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_current_user_returns_context(svc: AuthService):
    await svc.register(_REGISTER_DTO)
    pair = await svc.login(LoginDTO(username="alice", password="Password1!", device=_DEVICE_INFO))

    ctx = await svc.current_user(pair.access_token)
    assert ctx.user_id is not None
    assert ctx.device_id is not None


@pytest.mark.asyncio
async def test_current_user_invalid_token_raises(svc: AuthService):
    with pytest.raises(PermissionDeniedError):
        await svc.current_user("not.a.valid.jwt")
