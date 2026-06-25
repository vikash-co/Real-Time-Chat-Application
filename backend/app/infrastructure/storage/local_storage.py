"""Local filesystem storage adapter (Stage 1). Implements :class:`StoragePort`.

Stores objects under a configurable base directory. Replaced by MinIO/S3 adapters
(``STORAGE_BACKEND``) with no caller change; callers only ever hold opaque ``key``s
and use :meth:`public_url`.
"""

from __future__ import annotations

import asyncio
import contextlib
import mimetypes
import os
from collections.abc import AsyncIterator
from pathlib import Path

_CHUNK_SIZE = 64 * 1024


class LocalStorage:
    def __init__(self, base_dir: str, public_base_url: str = "") -> None:
        self._base = Path(base_dir).resolve()
        self._base.mkdir(parents=True, exist_ok=True)
        self._public_base_url = public_base_url.rstrip("/")

    def _path_for(self, key: str) -> Path:
        # Prevent path traversal: resolve and ensure it stays under the base dir.
        candidate = (self._base / key).resolve()
        if not str(candidate).startswith(str(self._base)):
            raise ValueError(f"Invalid storage key: {key!r}")
        return candidate

    async def save(self, key: str, data: bytes, content_type: str) -> str:
        path = self._path_for(key)

        def _write() -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        await asyncio.to_thread(_write)
        return key

    async def open_range(
        self, key: str, start: int | None, end: int | None
    ) -> tuple[AsyncIterator[bytes], int, str]:
        path = self._path_for(key)
        if not path.exists():
            raise FileNotFoundError(key)
        total = path.stat().st_size
        content_type = mimetypes.guess_type(str(path))[0] or "application/octet-stream"

        begin = start or 0
        finish = total - 1 if end is None else min(end, total - 1)

        async def _stream() -> AsyncIterator[bytes]:
            remaining = finish - begin + 1
            with path.open("rb") as fh:
                fh.seek(begin)
                while remaining > 0:
                    chunk = await asyncio.to_thread(fh.read, min(_CHUNK_SIZE, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        return _stream(), total, content_type

    async def delete(self, key: str) -> None:
        path = self._path_for(key)
        with contextlib.suppress(FileNotFoundError):
            await asyncio.to_thread(os.remove, path)

    async def exists(self, key: str) -> bool:
        return await asyncio.to_thread(self._path_for(key).exists)

    def public_url(self, key: str) -> str:
        if self._public_base_url:
            return f"{self._public_base_url}/{key}"
        # No CDN configured: served via the media API route.
        return f"/api/v1/media/{key}"

    async def ping(self) -> bool:
        return self._base.is_dir()
