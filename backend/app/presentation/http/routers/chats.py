"""Chats + messages router (Phase 5)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel

from app.application.dto.chat import (
    CreateDirectChatDTO,
    CreateGroupChatDTO,
    SendMessageDTO,
)
from app.application.services.chat_service import ChatService, MessageService
from app.core.di import PubSubDep, QueueDep, UoWDep
from app.domain.exceptions import NotFoundError, PermissionDeniedError
from app.presentation.http.deps import AuthCtxDep
from app.presentation.http.schemas.chat import (
    AddMemberRequest,
    ChatListResponse,
    ChatOut,
    CreateDirectChatRequest,
    CreateGroupChatRequest,
    EditMessageRequest,
    MarkReadRequest,
    MemberOut,
    MessageListResponse,
    MessageOut,
    ReactionRequest,
    ReactionSummaryOut,
    SendMessageRequest,
)

router = APIRouter(prefix="/chats", tags=["chats"])


async def _require_in_chat(u: UoWDep, chat_id: UUID, message_id: UUID) -> None:
    msg = await u.messages.get(message_id)
    if msg is None or msg.chat_id != chat_id:
        raise HTTPException(status_code=404, detail="Message not in this chat")


def _chat_svc(uow: UoWDep, pubsub: PubSubDep) -> ChatService:
    return ChatService(uow, pubsub)


def _msg_svc(uow: UoWDep, pubsub: PubSubDep, queue: QueueDep) -> MessageService:
    return MessageService(uow, pubsub, queue)


def _to_chat_out(dto: object) -> ChatOut:
    from app.application.dto.chat import ChatDTO

    d: ChatDTO = dto  # type: ignore[assignment]
    return ChatOut(
        id=d.id,
        type=d.type,
        title=d.title,
        avatar_key=d.avatar_key,
        created_by=d.created_by,
        created_at=d.created_at,
        unread_count=d.unread_count,
        members=[
            MemberOut(
                id=m.id, user_id=m.user_id, chat_id=m.chat_id, role=m.role, joined_at=m.joined_at
            )
            for m in d.members
        ],
        last_message=_to_msg_out(d.last_message) if d.last_message is not None else None,
    )


def _to_msg_out(dto: object) -> MessageOut:
    from app.application.dto.chat import MessageDTO

    d: MessageDTO = dto  # type: ignore[assignment]
    from app.presentation.http.schemas.chat import AttachmentOut

    return MessageOut(
        id=d.id,
        chat_id=d.chat_id,
        sender_id=d.sender_id,
        type=d.type,
        body=d.body,
        reply_to_id=d.reply_to_id,
        edited_at=d.edited_at,
        deleted_at=d.deleted_at,
        created_at=d.created_at,
        client_id=d.client_id,
        receipt_status=d.receipt_status,
        deleted_for_me=d.deleted_for_me,
        attachments=[
            AttachmentOut(
                id=a.id,
                kind=a.kind,
                storage_key=a.storage_key,
                mime_type=a.mime_type,
                size_bytes=a.size_bytes,
                thumb_key=a.thumb_key,
                width=a.width,
                height=a.height,
                duration_ms=a.duration_ms,
            )
            for a in d.attachments
        ],
    )


# ---------------------------------------------------------------------------
# Chat endpoints
# ---------------------------------------------------------------------------


@router.get("", response_model=ChatListResponse)
async def list_chats(
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
) -> ChatListResponse:
    svc = _chat_svc(uow, pubsub)
    items, next_cursor, has_more = await svc.list_for_user(ctx.user_id, cursor, limit)
    return ChatListResponse(
        items=[_to_chat_out(c) for c in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/direct", response_model=ChatOut, status_code=status.HTTP_200_OK)
async def get_or_create_direct(
    body: CreateDirectChatRequest, ctx: AuthCtxDep, uow: UoWDep, pubsub: PubSubDep
) -> ChatOut:
    svc = _chat_svc(uow, pubsub)
    chat = await svc.get_or_create_direct(
        CreateDirectChatDTO(creator_id=ctx.user_id, target_user_id=body.target_user_id)
    )
    # Live sockets for both participants should start receiving this chat's fan-out
    # immediately, even if they were connected before the DM existed.
    for uid in (ctx.user_id, body.target_user_id):
        await pubsub.publish(
            f"user:{uid}",
            {"type": "chat.subscribe", "data": {"chat_id": str(chat.id)}},
        )
    return _to_chat_out(chat)


@router.post("/group", response_model=ChatOut, status_code=status.HTTP_201_CREATED)
async def create_group(
    body: CreateGroupChatRequest, ctx: AuthCtxDep, uow: UoWDep, pubsub: PubSubDep
) -> ChatOut:
    svc = _chat_svc(uow, pubsub)
    chat = await svc.create_group(
        CreateGroupChatDTO(
            creator_id=ctx.user_id,
            title=body.title,
            member_ids=body.member_ids,
        )
    )
    # Subscribe every initial member's live socket(s) to the new group's fan-out.
    member_ids = {ctx.user_id, *body.member_ids}
    for uid in member_ids:
        await pubsub.publish(
            f"user:{uid}",
            {"type": "chat.subscribe", "data": {"chat_id": str(chat.id)}},
        )
    return _to_chat_out(chat)


@router.get("/starred", response_model=MessageListResponse)
async def list_starred(
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> MessageListResponse:
    async with uow as u:
        msgs = await u.starred.list_for_user(ctx.user_id)
    from app.application.services.chat_service import _msg_to_dto

    return MessageListResponse(
        items=[_to_msg_out(_msg_to_dto(m)) for m in msgs],
        next_cursor=None,
        has_more=False,
    )


@router.get("/{chat_id}", response_model=ChatOut)
async def get_chat(chat_id: UUID, ctx: AuthCtxDep, uow: UoWDep, pubsub: PubSubDep) -> ChatOut:
    try:
        chat = await _chat_svc(uow, pubsub).get(chat_id, ctx.user_id)
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=403, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return _to_chat_out(chat)


# NOTE: add_member / remove_member are defined further below (the admin-checked
# versions under "Group management"). Earlier duplicate stubs were removed because
# Starlette matches the FIRST route registered for a path, so the stubs shadowed
# the real handlers — which also meant the member.added / chat.subscribe fan-out
# never ran (Bug #2: mid-session group members got no live messages).


# ---------------------------------------------------------------------------
# Message endpoints
# ---------------------------------------------------------------------------


@router.get("/{chat_id}/messages", response_model=MessageListResponse)
async def list_messages(
    chat_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
) -> MessageListResponse:
    svc = _msg_svc(uow, pubsub, queue)
    items, next_cursor, has_more = await svc.list_history(chat_id, ctx.user_id, cursor, limit)
    return MessageListResponse(
        items=[_to_msg_out(m) for m in items],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.post("/{chat_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def send_message(
    chat_id: UUID,
    body: SendMessageRequest,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> MessageOut:
    from app.application.dto.chat import AttachmentInputDTO

    svc = _msg_svc(uow, pubsub, queue)
    msg = await svc.send(
        SendMessageDTO(
            chat_id=chat_id,
            sender_id=ctx.user_id,
            device_id=ctx.device_id,
            type=body.type,
            body=body.body,
            client_id=body.client_id,
            reply_to_id=body.reply_to_id,
            attachments=[
                AttachmentInputDTO(
                    kind=a.kind,
                    storage_key=a.storage_key,
                    mime_type=a.mime_type,
                    size_bytes=a.size_bytes,
                    thumb_key=a.thumb_key,
                    width=a.width,
                    height=a.height,
                    duration_ms=a.duration_ms,
                )
                for a in body.attachments
            ],
        )
    )
    return _to_msg_out(msg)


@router.post("/{chat_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(
    chat_id: UUID,
    body: MarkReadRequest,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> None:
    await _msg_svc(uow, pubsub, queue).mark_read(chat_id, ctx.user_id, body.up_to_message_id)


@router.delete("/{chat_id}/messages", status_code=status.HTTP_200_OK)
async def clear_chat(
    chat_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> dict:
    """Clear chat — remove all messages for the current user only (WhatsApp-style)."""
    try:
        cleared = await _msg_svc(uow, pubsub, queue).clear_chat(chat_id, ctx.user_id)
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=403, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return {"cleared": cleared}


@router.delete(
    "/{chat_id}/messages/{message_id}",
    response_model=MessageOut,
    status_code=status.HTTP_200_OK,
)
async def delete_message(
    chat_id: UUID,
    message_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
    for_everyone: bool = Query(default=False),
) -> MessageOut:
    try:
        msg = await _msg_svc(uow, pubsub, queue).delete_message(
            chat_id, message_id, ctx.user_id, for_everyone
        )
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=403, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return _to_msg_out(msg)


@router.patch("/{chat_id}/messages/{message_id}", response_model=MessageOut)
async def edit_message(
    chat_id: UUID,
    message_id: UUID,
    body: EditMessageRequest,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> MessageOut:
    try:
        msg = await _msg_svc(uow, pubsub, queue).edit_message(
            chat_id, message_id, ctx.user_id, body.body
        )
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=403, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return _to_msg_out(msg)


@router.post("/{chat_id}/messages/{message_id}/reactions", response_model=list[ReactionSummaryOut])
async def toggle_reaction(
    chat_id: UUID,
    message_id: UUID,
    body: ReactionRequest,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> list[ReactionSummaryOut]:
    try:
        summary = await _msg_svc(uow, pubsub, queue).toggle_reaction(
            chat_id, message_id, ctx.user_id, body.emoji
        )
    except NotFoundError as exc:
        raise HTTPException(
            status_code=404, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=403, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return [ReactionSummaryOut(**r) for r in summary]


@router.get("/{chat_id}/messages/{message_id}/reactions", response_model=list[ReactionSummaryOut])
async def get_reactions(
    chat_id: UUID,
    message_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> list[ReactionSummaryOut]:
    summary = await _msg_svc(uow, pubsub, queue).get_reactions(chat_id, message_id, ctx.user_id)
    return [ReactionSummaryOut(**r) for r in summary]


@router.get("/{chat_id}/search", response_model=MessageListResponse)
async def search_messages(
    chat_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(default=20, ge=1, le=50),
) -> MessageListResponse:
    try:
        msgs = await _msg_svc(uow, pubsub, queue).search_messages(chat_id, ctx.user_id, q, limit)
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=403, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    return MessageListResponse(
        items=[_to_msg_out(m) for m in msgs], next_cursor=None, has_more=False
    )


# ---------------------------------------------------------------------------
# Pinned messages
# ---------------------------------------------------------------------------


@router.get("/{chat_id}/pinned", response_model=MessageListResponse)
async def list_pinned(
    chat_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> MessageListResponse:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        msgs = await u.pinned.list_for_chat(chat_id)
    from app.application.services.chat_service import _msg_to_dto

    return MessageListResponse(
        items=[_to_msg_out(_msg_to_dto(m)) for m in msgs],
        next_cursor=None,
        has_more=False,
    )


@router.post("/{chat_id}/messages/{message_id}/pin", status_code=status.HTTP_204_NO_CONTENT)
async def pin_message(
    chat_id: UUID,
    message_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> None:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        await _require_in_chat(u, chat_id, message_id)
        await u.pinned.pin(chat_id, message_id, ctx.user_id)
        await u.commit()
    await pubsub.publish(
        f"chat:{chat_id}",
        {
            "type": "message.pinned",
            "data": {"chat_id": str(chat_id), "message_id": str(message_id)},
        },
    )


@router.delete("/{chat_id}/messages/{message_id}/pin", status_code=status.HTTP_204_NO_CONTENT)
async def unpin_message(
    chat_id: UUID,
    message_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> None:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        await u.pinned.unpin(chat_id, message_id)
        await u.commit()
    await pubsub.publish(
        f"chat:{chat_id}",
        {
            "type": "message.unpinned",
            "data": {"chat_id": str(chat_id), "message_id": str(message_id)},
        },
    )


@router.get("/{chat_id}/messages/{message_id}/receipts")
async def get_message_receipts(
    chat_id: UUID,
    message_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> list[dict]:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        await _require_in_chat(u, chat_id, message_id)
        receipts = await u.receipts.list_for_message(message_id)
    return [
        {
            "user_id": str(r.user_id),
            "status": r.status.value if hasattr(r.status, "value") else r.status,
            "at": r.at.isoformat(),
        }
        for r in receipts
    ]


@router.post("/{chat_id}/messages/{message_id}/star", status_code=status.HTTP_204_NO_CONTENT)
async def star_message(
    chat_id: UUID,
    message_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> None:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        await _require_in_chat(u, chat_id, message_id)
        await u.starred.star(ctx.user_id, message_id)
        await u.commit()


@router.delete("/{chat_id}/messages/{message_id}/star", status_code=status.HTTP_204_NO_CONTENT)
async def unstar_message(
    chat_id: UUID,
    message_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> None:
    async with uow as u:
        await u.starred.unstar(ctx.user_id, message_id)
        await u.commit()


# ---------------------------------------------------------------------------
# Group management
# ---------------------------------------------------------------------------


class UpdateGroupRequest(BaseModel):
    title: str | None = None


@router.patch("/{chat_id}", response_model=ChatOut)
async def update_group(
    chat_id: UUID,
    body: UpdateGroupRequest,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
) -> ChatOut:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        chat_entity = await u.chats.get(chat_id)
        if chat_entity is None:
            raise HTTPException(status_code=404, detail="Chat not found")
        if chat_entity.type.value != "group":
            raise HTTPException(status_code=400, detail="Only group chats can be updated")
        if membership.role.value != "admin" and chat_entity.created_by != ctx.user_id:
            raise HTTPException(status_code=403, detail="Only admins can update group info")
        if body.title is not None:
            chat_entity.title = body.title
            await u.chats.update(chat_entity)
        await u.commit()
    await pubsub.publish(
        f"chat:{chat_id}",
        {"type": "chat.updated", "data": {"chat_id": str(chat_id)}},
    )
    chat_dto = await _chat_svc(uow, pubsub).get(chat_id, ctx.user_id)
    return _to_chat_out(chat_dto)


@router.post("/{chat_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
async def add_member(
    chat_id: UUID,
    body: AddMemberRequest,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> MemberOut:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        if membership.role.value != "admin":
            raise HTTPException(status_code=403, detail="Only admins can add members")
        import uuid as _uuid
        from datetime import UTC, datetime

        from app.domain.entities.entities import ChatMember
        from app.domain.value_objects.enums import MemberRole as MR

        existing = await u.members.get_membership(chat_id, body.user_id)
        if existing is not None:
            raise HTTPException(status_code=409, detail="User is already a member")
        new_member = ChatMember(
            id=_uuid.uuid4(),
            chat_id=chat_id,
            user_id=body.user_id,
            role=MR.MEMBER,
            last_read_message_id=None,
            muted_until=None,
            joined_at=datetime.now(UTC),
        )
        added = await u.members.add(new_member)
        await u.commit()
    await pubsub.publish(
        f"chat:{chat_id}",
        {"type": "member.added", "data": {"chat_id": str(chat_id), "user_id": str(body.user_id)}},
    )
    # Tell the new member's live socket(s) to start receiving this chat's fan-out
    # without needing a reconnect (see _fanout_loop's chat.subscribe handling).
    await pubsub.publish(
        f"user:{body.user_id}",
        {"type": "chat.subscribe", "data": {"chat_id": str(chat_id)}},
    )
    return MemberOut(
        id=added.id,
        user_id=added.user_id,
        chat_id=added.chat_id,
        role=added.role,
        joined_at=added.joined_at,
    )


@router.delete("/{chat_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    chat_id: UUID,
    user_id: UUID,
    ctx: AuthCtxDep,
    uow: UoWDep,
    pubsub: PubSubDep,
    queue: QueueDep,
) -> None:
    async with uow as u:
        membership = await u.members.get_membership(chat_id, ctx.user_id)
        if membership is None:
            raise HTTPException(status_code=403, detail="Not a member")
        if membership.role.value != "admin" and ctx.user_id != user_id:
            raise HTTPException(status_code=403, detail="Only admins can remove other members")
        target = await u.members.get_membership(chat_id, user_id)
        if target is None:
            raise HTTPException(status_code=404, detail="Member not found")
        await u.members.delete(target.id)
        await u.commit()
    await pubsub.publish(
        f"chat:{chat_id}",
        {"type": "member.removed", "data": {"chat_id": str(chat_id), "user_id": str(user_id)}},
    )
