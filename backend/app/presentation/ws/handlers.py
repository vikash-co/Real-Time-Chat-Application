"""WebSocket endpoint and event handlers (Phase 6).

Authenticates via the token query param, registers with ConnectionManager,
dispatches inbound events to Phase 5 services, and subscribes to pubsub channels
for fan-out delivery.
"""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect

from app.application.dto.chat import SendMessageDTO
from app.application.ports.infrastructure import PresencePort, PubSubPort, QueuePort
from app.application.ports.repositories import UnitOfWork
from app.application.services.auth_service import AuthService
from app.application.services.chat_service import MessageService
from app.core.config import Settings
from app.domain.exceptions import DomainError, PermissionDeniedError
from app.domain.value_objects.enums import MessageType
from app.presentation.ws.connection_manager import ConnectionManager
from app.presentation.ws.events import (
    connection_ready,
    error_event,
    make_envelope,
    pong,
)

logger = logging.getLogger("chatting.ws")


async def websocket_endpoint(
    ws: WebSocket,
    token: str,
    uow_factory: object,  # callable -> UnitOfWork (di.get_uow)
    settings: Settings,
    pubsub: PubSubPort,
    presence: PresencePort,
    queue: QueuePort,
    conn_mgr: ConnectionManager,
) -> None:
    from collections.abc import Callable
    from typing import cast

    make_uow: Callable[[], UnitOfWork] = cast(Callable[[], UnitOfWork], uow_factory)

    # 1. Authenticate using a short-lived UoW
    auth_svc = AuthService(make_uow(), settings)
    try:
        ctx = await auth_svc.current_user(token)
    except PermissionDeniedError:
        await ws.close(code=4001, reason="Unauthorized")
        return

    await ws.accept()
    await conn_mgr.register(ctx.user_id, ctx.device_id, ws)
    await presence.set_online(ctx.user_id, ctx.device_id)

    # 2. Send connection.ready
    await ws.send_json(connection_ready(str(ctx.user_id), str(ctx.device_id)))

    # 3. Fetch user's chat IDs for pubsub subscription
    chat_ids: list[UUID] = []
    async with make_uow() as u:
        page = await u.chats.list_for_user(ctx.user_id, None, 200)
        chat_ids = [c.id for c in page.items]

    # 4. Start pubsub fan-out task and receive loop concurrently
    receive_task = asyncio.create_task(
        _receive_loop(ws, ctx.user_id, ctx.device_id, make_uow, pubsub, queue, conn_mgr)
    )
    fanout_task = asyncio.create_task(
        _fanout_loop(ctx.user_id, ctx.device_id, chat_ids, pubsub, conn_mgr)
    )

    try:
        _done, pending = await asyncio.wait(
            [receive_task, fanout_task],
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
    finally:
        await conn_mgr.unregister(ctx.user_id, ctx.device_id)
        await presence.set_offline(ctx.user_id, ctx.device_id)
        logger.info("WS session ended user=%s device=%s", ctx.user_id, ctx.device_id)


async def _receive_loop(
    ws: WebSocket,
    user_id: UUID,
    device_id: UUID,
    make_uow: object,
    pubsub: PubSubPort,
    queue: QueuePort,
    conn_mgr: ConnectionManager,
) -> None:
    from collections.abc import Callable

    from app.application.ports.repositories import UnitOfWork as _UoW

    _make: Callable[[], _UoW] = make_uow  # type: ignore[assignment]

    try:
        while True:
            data = await ws.receive_json()
            event_type: str = data.get("type", "")
            event_data: dict = data.get("data", {})

            match event_type:
                case "ping":
                    await conn_mgr.send_to_device(user_id, device_id, pong())

                case "message.send":
                    msg_svc = MessageService(_make(), pubsub, queue)
                    await _handle_message_send(user_id, device_id, event_data, msg_svc, conn_mgr)

                case "message.read":
                    chat_id = UUID(event_data["chat_id"])
                    up_to = UUID(event_data["up_to_message_id"])
                    try:
                        await MessageService(_make(), pubsub, queue).mark_read(
                            chat_id, user_id, up_to
                        )
                    except DomainError as exc:
                        await conn_mgr.send_to_device(
                            user_id, device_id, error_event(exc.code, str(exc))
                        )

                case "typing.start" | "typing.stop":
                    chat_id_str = event_data.get("chat_id", "")
                    state = "start" if event_type == "typing.start" else "stop"
                    try:
                        await MessageService(_make(), pubsub, queue).ensure_member(
                            UUID(chat_id_str), user_id
                        )
                    except (ValueError, PermissionDeniedError):
                        continue
                    await pubsub.publish(
                        f"chat:{chat_id_str}",
                        make_envelope(
                            "typing",
                            {"chat_id": chat_id_str, "user_id": str(user_id), "state": state},
                        ),
                    )

                case _:
                    await conn_mgr.send_to_device(
                        user_id,
                        device_id,
                        error_event("unknown_event", f"Unknown event type: {event_type}"),
                    )
    except (WebSocketDisconnect, RuntimeError):
        pass


async def _handle_message_send(
    user_id: UUID,
    device_id: UUID,
    data: dict,
    msg_svc: MessageService,
    conn_mgr: ConnectionManager,
) -> None:
    try:
        chat_id = UUID(data["chat_id"])
        msg_type_str: str = data.get("type", "text")
        try:
            msg_type = MessageType(msg_type_str)
        except ValueError:
            msg_type = MessageType.TEXT

        from app.application.dto.chat import AttachmentInputDTO
        from app.domain.value_objects.enums import AttachmentKind

        attachments = []
        for a in data.get("attachments", []) or []:
            try:
                attachments.append(
                    AttachmentInputDTO(
                        kind=AttachmentKind(a.get("kind", "file")),
                        storage_key=a["storage_key"],
                        mime_type=a.get("mime_type", "application/octet-stream"),
                        size_bytes=int(a.get("size_bytes", 0)),
                        thumb_key=a.get("thumb_key"),
                        width=a.get("width"),
                        height=a.get("height"),
                        duration_ms=a.get("duration_ms"),
                    )
                )
            except (KeyError, ValueError):
                continue

        dto = SendMessageDTO(
            chat_id=chat_id,
            sender_id=user_id,
            device_id=device_id,
            type=msg_type,
            body=data.get("body"),
            client_id=data.get("client_id"),
            reply_to_id=UUID(data["reply_to_id"]) if data.get("reply_to_id") else None,
            attachments=attachments,
        )
        msg = await msg_svc.send(dto)
        await conn_mgr.send_to_device(
            user_id,
            device_id,
            make_envelope(
                "message.ack",
                {
                    "client_id": msg.client_id,
                    "id": str(msg.id),
                    "chat_id": str(msg.chat_id),
                    "created_at": msg.created_at.isoformat(),
                },
            ),
        )
    except Exception as exc:
        await conn_mgr.send_to_device(user_id, device_id, error_event("send_failed", str(exc)))


async def _fanout_loop(
    user_id: UUID,
    device_id: UUID,
    chat_ids: list[UUID],
    pubsub: PubSubPort,
    conn_mgr: ConnectionManager,
) -> None:
    """Subscribe to pubsub channels for all chats and the user's personal channel.

    Chat subscriptions are dynamic: when the user is added to a chat mid-session
    (e.g. someone adds them to a group), an ``chat.subscribe`` control event is
    published to their ``user:`` channel, and this loop spins up a subscription
    for the new ``chat:`` channel without requiring a reconnect.
    """
    tasks: dict[str, asyncio.Task] = {}

    def _subscribe_chat(cid_str: str) -> None:
        channel = f"chat:{cid_str}"
        if channel in tasks:
            return
        tasks[channel] = asyncio.create_task(_sub_chat(channel))

    async def _sub_chat(channel: str) -> None:
        async for event in pubsub.subscribe(channel):
            if conn_mgr.is_local(user_id):
                await conn_mgr.send_to_user(user_id, event)

    async def _sub_user(channel: str) -> None:
        async for event in pubsub.subscribe(channel):
            # Control event: subscribe to a newly-joined chat without reconnect.
            if event.get("type") == "chat.subscribe":
                cid = (event.get("data") or {}).get("chat_id")
                if cid:
                    _subscribe_chat(str(cid))
                continue
            if conn_mgr.is_local(user_id):
                await conn_mgr.send_to_user(user_id, event)

    # Always subscribe to the personal user channel (friend requests, notifications,
    # and chat.subscribe control events).
    tasks[f"user:{user_id}"] = asyncio.create_task(_sub_user(f"user:{user_id}"))
    for cid in chat_ids:
        _subscribe_chat(str(cid))

    try:
        # Keep the loop alive; new chat tasks are added dynamically above.
        while True:
            current = list(tasks.values())
            await asyncio.wait(current, return_when=asyncio.FIRST_COMPLETED)
            # If the user channel task ended, the session is over.
            if tasks[f"user:{user_id}"].done():
                break
            # Drop any finished chat tasks (channel closed) and keep going.
            for ch, t in list(tasks.items()):
                if t.done() and ch != f"user:{user_id}":
                    del tasks[ch]
    except asyncio.CancelledError:
        for t in tasks.values():
            t.cancel()
        raise
    finally:
        for t in tasks.values():
            t.cancel()
