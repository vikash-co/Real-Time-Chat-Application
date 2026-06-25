"""Media-layer DTOs (Phase 7)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.domain.value_objects.enums import AttachmentKind


@dataclass(frozen=True, slots=True)
class UploadResultDTO:
    storage_key: str
    thumb_key: str | None
    mime_type: str
    size_bytes: int
    kind: AttachmentKind
    width: int | None
    height: int | None
    duration_ms: int | None
    public_url: str
    thumb_url: str | None
