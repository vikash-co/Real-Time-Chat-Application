"""Security utilities: Argon2id password hashing and JWT encode/decode (Phase 4).

All cryptographic operations are centralised here so that the algorithm or key
material can be swapped by changing ``Settings`` — no business logic change required.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import Settings

_ph = PasswordHasher()


# ---------------------------------------------------------------------------
# Password
# ---------------------------------------------------------------------------


def hash_password(plaintext: str) -> str:
    return _ph.hash(plaintext)


def verify_password(plaintext: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, plaintext)
    except VerifyMismatchError:
        return False


# ---------------------------------------------------------------------------
# JWT
# ---------------------------------------------------------------------------

_ACCESS_TYPE = "access"
_REFRESH_TYPE = "refresh"


def _encode(payload: dict[str, Any], settings: Settings) -> str:
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _decode(token: str, settings: Settings) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        options={"verify_exp": True},
    )


def create_access_token(
    user_id: UUID, device_id: UUID, settings: Settings
) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    exp = now + timedelta(seconds=settings.access_token_ttl_seconds)
    payload = {
        "sub": str(user_id),
        "device_id": str(device_id),
        "jti": str(uuid.uuid4()),
        "type": _ACCESS_TYPE,
        "iat": now,
        "exp": exp,
    }
    return _encode(payload, settings), exp


def create_refresh_token(
    user_id: UUID, device_id: UUID, settings: Settings
) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    exp = now + timedelta(seconds=settings.refresh_token_ttl_seconds)
    payload = {
        "sub": str(user_id),
        "device_id": str(device_id),
        "jti": str(uuid.uuid4()),
        "type": _REFRESH_TYPE,
        "iat": now,
        "exp": exp,
    }
    return _encode(payload, settings), exp


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate an access token. Raises jwt.PyJWTError on failure."""
    data = _decode(token, settings)
    if data.get("type") != _ACCESS_TYPE:
        raise jwt.InvalidTokenError("Not an access token")
    return data


def decode_refresh_token(token: str, settings: Settings) -> dict[str, Any]:
    """Decode and validate a refresh token. Raises jwt.PyJWTError on failure."""
    data = _decode(token, settings)
    if data.get("type") != _REFRESH_TYPE:
        raise jwt.InvalidTokenError("Not a refresh token")
    return data


def token_hash(token: str) -> str:
    """Deterministic hash of a token for DB storage (not a security hash — just a lookup key)."""
    import hashlib
    return hashlib.sha256(token.encode()).hexdigest()
