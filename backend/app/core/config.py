"""Typed, environment-driven application settings (ADR-004).

Every configurable value lives here and is loaded from the environment. No business
code reads ``os.environ`` directly and no infrastructure detail (URL, path, secret,
adapter choice) is hardcoded anywhere else.
"""

from __future__ import annotations

import json
from enum import StrEnum
from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class AppEnv(StrEnum):
    LOCAL = "local"
    DEV = "dev"
    STAGING = "staging"
    PROD = "prod"


class DBBackend(StrEnum):
    SQLITE = "sqlite"
    POSTGRES = "postgres"


class CacheBackend(StrEnum):
    MEMORY = "memory"
    REDIS = "redis"


class QueueBackend(StrEnum):
    INPROCESS = "inprocess"
    REDIS = "redis"
    KAFKA = "kafka"


class PubSubBackend(StrEnum):
    INPROCESS = "inprocess"
    REDIS = "redis"


class PresenceBackend(StrEnum):
    MEMORY = "memory"
    REDIS = "redis"


class StorageBackend(StrEnum):
    LOCAL = "local"
    MINIO = "minio"
    S3 = "s3"


class NotifierBackend(StrEnum):
    DUMMY = "dummy"
    FIREBASE = "firebase"


class Settings(BaseSettings):
    """Application configuration. Instantiated once via :func:`get_settings`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- App ---
    app_name: str = "chatting"
    app_env: AppEnv = AppEnv.LOCAL
    app_debug: bool = True
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"

    # --- Security / Auth (Phase 4) ---
    jwt_secret: str = Field(default="change-me", min_length=8)
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_seconds: int = 2_592_000

    # --- CORS ---
    cors_allow_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://192.168.1.15:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]
    )

    # --- Infrastructure adapter selection (plug-and-play) ---
    db_backend: DBBackend = DBBackend.SQLITE
    cache_backend: CacheBackend = CacheBackend.MEMORY
    queue_backend: QueueBackend = QueueBackend.INPROCESS
    pubsub_backend: PubSubBackend = PubSubBackend.INPROCESS
    presence_backend: PresenceBackend = PresenceBackend.MEMORY
    storage_backend: StorageBackend = StorageBackend.LOCAL
    notifier_backend: NotifierBackend = NotifierBackend.DUMMY

    # --- Database ---
    database_url: str = "sqlite+aiosqlite:///./chatting.db"

    # --- Redis (Stage 2+) ---
    redis_url: str = "redis://localhost:6379/0"

    # --- Storage ---
    local_storage_dir: str = "./var/storage"
    media_public_base_url: str = ""

    # --- Limits ---
    max_upload_bytes: int = 26_214_400
    default_page_size: int = 30
    max_page_size: int = 100

    @field_validator("cors_allow_origins", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        """Allow ``CORS_ALLOW_ORIGINS`` to be a comma-separated string in env."""
        if isinstance(value, str):
            if value.strip().startswith("["):
                return json.loads(value)
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == AppEnv.PROD

    def validate_for_runtime(self) -> None:
        """Fail-fast guard run at boot (Phase 12 config contract).

        Catches dangerous defaults before serving traffic.
        """
        weak = self.jwt_secret.startswith("change-me") or len(self.jwt_secret) < 32
        if self.is_production and weak:
            raise RuntimeError("JWT_SECRET must be set to a strong value in production.")


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings singleton (cached)."""
    return Settings()
