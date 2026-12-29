"""FastAPI application factory (Phase 1 composition root).

Creates the app, registers middleware, mounts all routers, adds health endpoints,
and wires the WebSocket endpoint. No business logic lives here.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.di import (
    get_engine,
    get_presence,
    get_pubsub,
    get_queue,
    get_uow,
)
from app.domain.exceptions import (
    ConflictError,
    DomainError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)
from app.infrastructure.db.base import Base
from app.presentation.http.routers import auth, chats, friends, media, users
from app.presentation.ws.connection_manager import get_connection_manager
from app.presentation.ws.handlers import websocket_endpoint

logger = logging.getLogger("chatting")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    settings.validate_for_runtime()

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("chatting backend started (env=%s)", settings.app_env)
    yield
    await engine.dispose()
    logger.info("chatting backend stopped")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Chatting API",
        version="0.1.0",
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
        openapi_url="/api/v1/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    status_codes = {
        PermissionDeniedError: 403,
        NotFoundError: 404,
        ConflictError: 409,
        ValidationError: 422,
    }

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=status_codes.get(type(exc), 400),
            content={"detail": {"code": exc.code, "message": str(exc)}},
        )

    prefix = "/api/v1"
    app.include_router(auth.router, prefix=prefix)
    # friends must be registered before users: it owns the literal `/users/search`
    # route, which would otherwise be shadowed by users' `/users/{user_id}` and
    # fail UUID parsing ("search" is not a UUID). Starlette matches routes in
    # registration order, so the literal path has to come first.
    app.include_router(friends.router, prefix=prefix)
    app.include_router(users.router, prefix=prefix)
    app.include_router(chats.router, prefix=prefix)
    app.include_router(media.router, prefix=prefix)

    @app.get("/healthz", tags=["ops"])
    async def healthz() -> dict:
        return {"status": "ok"}

    @app.get("/readyz", tags=["ops"])
    async def readyz() -> dict:
        checks: dict[str, str] = {}
        try:
            ok = await get_presence().ping()
            checks["presence"] = "ok" if ok else "fail"
        except Exception as exc:
            checks["presence"] = f"error: {exc}"
        return {
            "status": "ok" if all(v == "ok" for v in checks.values()) else "degraded",
            "checks": checks,
        }

    @app.websocket("/ws")
    async def ws_endpoint(
        websocket: WebSocket,
        token: str = Query(...),
    ) -> None:
        await websocket_endpoint(
            ws=websocket,
            token=token,
            uow_factory=get_uow,
            settings=get_settings(),
            pubsub=get_pubsub(),
            presence=get_presence(),
            queue=get_queue(),
            conn_mgr=get_connection_manager(),
        )

    return app


app = create_app()
