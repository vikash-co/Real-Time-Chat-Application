"""Dummy notifier adapter (Stage 1). Implements :class:`NotifierPort`.

Logs notifications instead of sending them. Replaced by the Firebase adapter
(``NOTIFIER_BACKEND=firebase``) without changing callers.
"""

from __future__ import annotations

import logging
from uuid import UUID

logger = logging.getLogger("chatting.notifier")


class DummyNotifier:
    async def notify(self, user_id: UUID, payload: dict) -> None:
        logger.info("notify user=%s payload=%s", user_id, payload)

    async def ping(self) -> bool:
        return True
