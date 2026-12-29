"""Media HTTP router (Phase 7).

POST /api/v1/media               — multipart file upload
GET  /api/v1/media/{key:path}    — range-aware streaming (206)
GET  /api/v1/media/thumb/{key:path} — thumbnail retrieval
"""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile, status
from fastapi.responses import StreamingResponse

from app.application.services.media_service import MediaService
from app.core.config import get_settings
from app.core.di import StorageDep
from app.domain.exceptions import ValidationError
from app.presentation.http.deps import AuthCtxDep

router = APIRouter(prefix="/media", tags=["media"])


def _get_media_service(storage: StorageDep) -> MediaService:
    return MediaService(storage, get_settings())


MediaSvcDep = Annotated[MediaService, Depends(_get_media_service)]

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


def _parse_range(range_header: str | None, total: int) -> tuple[int, int]:
    """Parse ``Range: bytes=start-end`` header into (start, end) indices."""
    if not range_header:
        return 0, total - 1
    m = _RANGE_RE.match(range_header)
    if not m:
        raise HTTPException(status_code=416, detail="Invalid Range header")
    s, e = m.group(1), m.group(2)
    start = int(s) if s else 0
    end = int(e) if e else total - 1
    if start > end or end >= total:
        raise HTTPException(
            status_code=416,
            detail=f"Range not satisfiable (total={total})",
            headers={"Content-Range": f"bytes */{total}"},
        )
    return start, end


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_file(
    _ctx: AuthCtxDep,
    svc: MediaSvcDep,
    file: UploadFile = File(...),
) -> dict:
    """Upload a file and receive its storage key + public URL."""
    data = await file.read()
    try:
        result = await svc.upload(data, file.filename or "upload", file.content_type)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "storage_key": result.storage_key,
        "thumb_key": result.thumb_key,
        "mime_type": result.mime_type,
        "size_bytes": result.size_bytes,
        "kind": result.kind.value,
        "width": result.width,
        "height": result.height,
        "duration_ms": result.duration_ms,
        "url": result.public_url,
        "thumb_url": result.thumb_url,
    }


@router.get("/{key:path}")
async def stream_file(
    key: str,
    svc: MediaSvcDep,
    range: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    """Range-aware streaming endpoint for stored media files."""
    # Prevent thumb key leaking through this endpoint
    if key.startswith("thumb/"):
        raise HTTPException(status_code=404, detail="Not found") from None

    try:
        # First probe total size
        stream, total, content_type, start, end = await svc.stream(key, None, None)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Media not found") from None

    start, end = _parse_range(range, total)
    length = end - start + 1
    is_partial = start != 0 or end != total - 1

    try:
        stream, total, content_type, start, end = await svc.stream(key, start, end)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Media not found") from None

    headers = {
        "Content-Length": str(length),
        "Content-Range": f"bytes {start}-{end}/{total}",
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "public, max-age=31536000, immutable",
    }

    inline = content_type.startswith(("image/", "video/", "audio/"))
    if not inline or content_type == "image/svg+xml":
        headers["Content-Disposition"] = "attachment"

    return StreamingResponse(
        stream,
        status_code=206 if is_partial else 200,
        headers=headers,
        media_type=content_type,
    )


@router.get("/thumb/{key:path}")
async def get_thumb(
    key: str,
    svc: MediaSvcDep,
) -> Response:
    """Return a thumbnail image (JPEG)."""
    full_key = f"thumb/{key}"
    try:
        data, content_type = await svc.get_thumb(full_key)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Thumbnail not found") from None
    return Response(content=data, media_type=content_type or "image/jpeg")
