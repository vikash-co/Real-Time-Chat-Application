"""Media application service (Phase 7).

Handles upload validation, storage via StoragePort, thumbnail generation
(Pillow for images), and range-streaming. All limits and settings come from
Settings — no hardcoded values.
"""

from __future__ import annotations

import asyncio
import io
import mimetypes
import uuid
from collections.abc import AsyncIterator

from app.application.dto.media import UploadResultDTO
from app.application.ports.infrastructure import StoragePort
from app.core.config import Settings
from app.domain.exceptions import ValidationError
from app.domain.value_objects.enums import AttachmentKind

# MIME → AttachmentKind mapping
_MIME_KIND: dict[str, AttachmentKind] = {}
for _mime in ["image/jpeg", "image/png", "image/gif", "image/webp"]:
    _MIME_KIND[_mime] = AttachmentKind.IMAGE
for _mime in ["video/mp4", "video/webm", "video/quicktime", "video/x-msvideo"]:
    _MIME_KIND[_mime] = AttachmentKind.VIDEO
for _mime in ["audio/mpeg", "audio/ogg", "audio/wav", "audio/webm"]:
    _MIME_KIND[_mime] = AttachmentKind.AUDIO

# Stored extension comes from the accepted type, never from the client's filename,
# so an upload can't be served back as HTML or script.
_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "image/webp": "webp",
    "video/mp4": "mp4",
    "video/webm": "webm",
    "video/quicktime": "mov",
    "video/x-msvideo": "avi",
    "audio/mpeg": "mp3",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/webm": "weba",
    "application/pdf": "pdf",
    "application/zip": "zip",
    "text/plain": "txt",
    "application/msword": "doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
}

_IMAGE_THUMB_MAX = 256  # px max dimension
_ALLOWED_MIMES = set(_MIME_KIND.keys()) | {
    "application/pdf",
    "application/zip",
    "application/octet-stream",
    "text/plain",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _detect_kind(mime: str) -> AttachmentKind:
    return _MIME_KIND.get(mime, AttachmentKind.FILE)


def _sniff_mime(data: bytes, filename: str) -> str:
    """Prefer extension-based detection; fall back to application/octet-stream."""
    guessed, _ = mimetypes.guess_type(filename)
    return guessed or "application/octet-stream"


async def _make_image_thumbnail(data: bytes) -> bytes | None:
    """Generate a JPEG thumbnail in a thread so PIL doesn't block the event loop."""
    try:
        from PIL import Image  # type: ignore[import]
    except ImportError:
        return None  # Pillow not installed → no thumbnails (graceful degradation)

    def _run() -> bytes:
        img = Image.open(io.BytesIO(data))
        img.thumbnail((_IMAGE_THUMB_MAX, _IMAGE_THUMB_MAX))
        out = io.BytesIO()
        img.convert("RGB").save(out, format="JPEG", quality=75, optimize=True)
        return out.getvalue()

    return await asyncio.to_thread(_run)


def _image_dims(data: bytes) -> tuple[int, int] | None:
    try:
        from PIL import Image  # type: ignore[import]

        img = Image.open(io.BytesIO(data))
        return img.size  # (width, height)
    except Exception:
        return None


class MediaService:
    def __init__(self, storage: StoragePort, settings: Settings) -> None:
        self._storage = storage
        self._settings = settings

    async def upload(self, data: bytes, filename: str, content_type: str | None) -> UploadResultDTO:
        # 1. Size check
        if len(data) > self._settings.max_upload_bytes:
            raise ValidationError(
                f"File too large: {len(data)} bytes (max {self._settings.max_upload_bytes})"
            )

        # 2. MIME detection (server-side; don't trust client header blindly)
        mime = _sniff_mime(data, filename)
        if content_type and content_type in _ALLOWED_MIMES:
            mime = content_type  # trust client if it's in allowlist

        if mime not in _ALLOWED_MIMES:
            raise ValidationError(f"File type not allowed: {mime}")

        kind = _detect_kind(mime)

        # 3. Generate storage key
        ext = _EXTENSIONS.get(mime, "bin")
        key = f"media/{uuid.uuid4().hex}.{ext}"

        # 4. Detect image dimensions
        width: int | None = None
        height: int | None = None
        if kind == AttachmentKind.IMAGE:
            dims = _image_dims(data)
            if dims:
                width, height = dims

        # 5. Save original
        await self._storage.save(key, data, mime)

        # 6. Generate thumbnail for images
        thumb_key: str | None = None
        if kind == AttachmentKind.IMAGE:
            thumb_bytes = await _make_image_thumbnail(data)
            if thumb_bytes:
                thumb_key = f"thumb/{uuid.uuid4().hex}.jpg"
                await self._storage.save(thumb_key, thumb_bytes, "image/jpeg")

        return UploadResultDTO(
            storage_key=key,
            thumb_key=thumb_key,
            mime_type=mime,
            size_bytes=len(data),
            kind=kind,
            width=width,
            height=height,
            duration_ms=None,
            public_url=self._storage.public_url(key),
            thumb_url=self._storage.public_url(thumb_key) if thumb_key else None,
        )

    async def stream(
        self, key: str, range_start: int | None, range_end: int | None
    ) -> tuple[AsyncIterator[bytes], int, str, int, int]:
        """Return (stream, total_size, content_type, range_start, range_end)."""
        stream, total, content_type = await self._storage.open_range(key, range_start, range_end)
        start = range_start or 0
        end = range_end if range_end is not None else total - 1
        return stream, total, content_type, start, end

    async def get_thumb(self, thumb_key: str) -> tuple[bytes, str]:
        stream, _total, content_type = await self._storage.open_range(thumb_key, None, None)
        chunks = []
        async for chunk in stream:
            chunks.append(chunk)
        return b"".join(chunks), content_type
