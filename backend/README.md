# Chatting Backend

FastAPI backend for the WhatsApp-like real-time chat platform.
See [../docs](../docs) for the full architecture and phase plan.

## Status

**Phases 0–6 implemented:** project scaffold, typed settings, infrastructure ports +
Stage-1 adapters (SQLite / in-memory / local FS), domain entities, SQLAlchemy models,
generic repository + Unit of Work, DI container, FastAPI app factory with health
endpoints, Alembic-ready migrations, **Phase 4 auth (JWT + Argon2id, multi-device
refresh rotation)**, **Phase 5 core APIs (users, chats, messages, cursor pagination,
RBAC)**, **Phase 6 realtime engine (WebSocket + ConnectionManager + PubSub fan-out)**.

## Quick start (Stage 1 — laptop, zero external services)

```bash
cd backend

# Python 3.11+ required
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS/Linux

pip install -e ".[dev]"

copy .env.example .env            # Windows  (cp on Unix)
# Edit .env — at minimum set JWT_SECRET to something strong

uvicorn app.main:app --reload     # serve on http://127.0.0.1:8000
```

The app creates the SQLite schema on first boot via SQLAlchemy metadata.

Health checks:
- `GET /healthz` — liveness
- `GET /readyz` — dependency readiness

API docs: `GET /api/v1/docs`

## Key endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/auth/register` | Create account |
| POST | `/api/v1/auth/login` | Issue tokens |
| POST | `/api/v1/auth/refresh` | Rotate refresh token |
| POST | `/api/v1/auth/logout` | Revoke device token |
| GET  | `/api/v1/users/me` | Current user profile |
| GET  | `/api/v1/chats` | List chats (cursor) |
| POST | `/api/v1/chats/direct` | Get or create DM |
| POST | `/api/v1/chats/group` | Create group chat |
| GET  | `/api/v1/chats/{id}/messages` | Message history (cursor) |
| POST | `/api/v1/chats/{id}/messages` | Send message (REST fallback) |
| WS   | `/ws?token=<access>` | WebSocket realtime endpoint |

## Configuration

Everything is environment-driven (see `.env.example`). Stage-1 defaults need no
external services. Switch infrastructure by changing `*_BACKEND` variables — no code
change required.

## Quality tooling

```bash
ruff check app tests        # lint
black app tests             # format
mypy app                    # type-check
pytest                      # tests
```
