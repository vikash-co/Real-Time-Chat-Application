"""Unit tests for app.core.security — password hashing and JWT."""

from __future__ import annotations

import time
import uuid

import jwt
import pytest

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


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        jwt_secret="test-secret-value",
        jwt_algorithm="HS256",
        access_token_ttl_seconds=900,
        refresh_token_ttl_seconds=86400,
    )


@pytest.fixture()
def user_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture()
def device_id() -> uuid.UUID:
    return uuid.uuid4()


# ---------------------------------------------------------------------------
# Password tests
# ---------------------------------------------------------------------------


def test_hash_password_returns_different_string():
    plain = "SuperSecret123!"
    h = hash_password(plain)
    assert h != plain


def test_hash_password_is_not_deterministic():
    plain = "SuperSecret123!"
    assert hash_password(plain) != hash_password(plain)


def test_verify_password_correct():
    plain = "SuperSecret123!"
    assert verify_password(plain, hash_password(plain)) is True


def test_verify_password_wrong():
    h = hash_password("correct")
    assert verify_password("wrong", h) is False


def test_verify_password_empty_vs_nonempty():
    assert verify_password("", hash_password("nonempty")) is False


# ---------------------------------------------------------------------------
# Access token tests
# ---------------------------------------------------------------------------


def test_create_access_token_returns_string(settings, user_id, device_id):
    token, exp = create_access_token(user_id, device_id, settings)
    assert isinstance(token, str)
    assert len(token) > 10


def test_decode_access_token_claims(settings, user_id, device_id):
    token, _ = create_access_token(user_id, device_id, settings)
    claims = decode_access_token(token, settings)
    assert claims["sub"] == str(user_id)
    assert claims["device_id"] == str(device_id)
    assert claims["type"] == "access"


def test_access_token_wrong_secret(settings, user_id, device_id):
    token, _ = create_access_token(user_id, device_id, settings)
    bad_settings = Settings(jwt_secret="other-secret-value")
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(token, bad_settings)


def test_refresh_token_rejected_as_access(settings, user_id, device_id):
    refresh, _ = create_refresh_token(user_id, device_id, settings)
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(refresh, settings)


def test_access_token_expired(user_id, device_id):
    short_settings = Settings(
        jwt_secret="test-secret-value",
        access_token_ttl_seconds=1,
    )
    token, _ = create_access_token(user_id, device_id, short_settings)
    time.sleep(2)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token, short_settings)


# ---------------------------------------------------------------------------
# Refresh token tests
# ---------------------------------------------------------------------------


def test_decode_refresh_token_claims(settings, user_id, device_id):
    token, _ = create_refresh_token(user_id, device_id, settings)
    claims = decode_refresh_token(token, settings)
    assert claims["sub"] == str(user_id)
    assert claims["type"] == "refresh"


def test_access_token_rejected_as_refresh(settings, user_id, device_id):
    access, _ = create_access_token(user_id, device_id, settings)
    with pytest.raises(jwt.InvalidTokenError):
        decode_refresh_token(access, settings)


# ---------------------------------------------------------------------------
# token_hash
# ---------------------------------------------------------------------------


def test_token_hash_deterministic():
    t = "some.jwt.token"
    assert token_hash(t) == token_hash(t)


def test_token_hash_different_inputs():
    assert token_hash("a") != token_hash("b")


def test_token_hash_length():
    # SHA-256 hex = 64 chars
    assert len(token_hash("x")) == 64
