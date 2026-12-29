# Real-Time Chat Application

A WhatsApp-style chat app: a FastAPI backend with WebSockets and a React + TypeScript client.

## Features

- Sign up and log in with JWT access tokens and rotating refresh tokens (Argon2id password hashing)
- Friend requests, direct messages and group chats with admin roles
- Real-time delivery over WebSockets, with typing indicators and delivery/read receipts
- Reply, edit, react, pin, star and search messages
- Delete for me, delete for everyone, and clear chat
- File and media uploads with range-based streaming

## Stack

| Layer | Tools |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy (async), Alembic, Pydantic |
| Frontend | React, TypeScript, Vite, Tailwind CSS, Zustand, TanStack Query |
| Data | SQLite, in-memory pub/sub, queue and presence, local file storage |
| Tooling | pytest, Ruff, Docker, GitHub Actions |

## Architecture

The backend is split into layers, with dependencies pointing inward:

```
presentation    HTTP routers and WebSocket handlers
infrastructure  database, pub/sub, queue, storage adapters
application     services and ports (interfaces)
domain          entities and rules, no framework imports
```

Services talk to interfaces (ports), so an in-memory adapter can be replaced without
changing business logic.

## Run it locally

Backend (Python 3.11+):

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows; use: source .venv/bin/activate on macOS/Linux
pip install -e ".[dev]"
copy .env.example .env          # cp on macOS/Linux, then set JWT_SECRET
uvicorn app.main:app --reload
```

Frontend (Node 20+):

```bash
cd frontend
npm install
npm run dev
```

The app runs at http://localhost:3000 and the API docs at http://localhost:8000/api/v1/docs.

## Tests

```bash
cd backend
pytest              # unit and API tests
ruff check app tests
python seed_demo.py       # demo users
python e2e_scenario.py    # end-to-end run against a running server
```

## Known limitations

- Runs as a single process. Redis adapters and multi-instance fan-out are not implemented.
- Uploaded files are served by unguessable URL without a login check.
- A user removed from a group keeps receiving its live events until they reconnect.
- There is no rate limiting on login or messaging.
