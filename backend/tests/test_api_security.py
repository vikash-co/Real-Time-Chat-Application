"""Authorization, upload and config checks against the real app."""

import pytest
from app.core import di
from app.core.config import Settings, get_settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/t.db")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "files"))
    monkeypatch.setenv("JWT_SECRET", "t" * 40)
    cached = [f for f in vars(di).values() if hasattr(f, "cache_clear")]
    for f in [get_settings, *cached]:
        f.cache_clear()
    with TestClient(create_app()) as c:
        yield c


def _user(c, name):
    device = {"name": "d", "platform": "web"}
    body = {"username": name, "password": "Passw0rd!23", "device": device}
    created = c.post(
        "/api/v1/auth/register",
        json={**body, "email": f"{name}@example.com", "display_name": name},
    )
    token = c.post("/api/v1/auth/login", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, created.json()["id"]


def test_outsider_cannot_touch_a_chat(client):
    alice, _ = _user(client, "alice")
    bob, bob_id = _user(client, "bobby")
    eve, _ = _user(client, "eve")
    chat = client.post(
        "/api/v1/chats/direct", json={"target_user_id": bob_id}, headers=alice
    ).json()["id"]
    base = f"/api/v1/chats/{chat}/messages"
    message = client.post(base, json={"type": "text", "body": "hi"}, headers=alice).json()["id"]

    assert client.get(base, headers=bob).status_code == 200
    assert client.get(base, headers=eve).status_code == 403
    assert client.post(base, json={"type": "text", "body": "x"}, headers=eve).status_code == 403
    assert client.get(f"{base}/{message}/reactions", headers=eve).status_code == 403
    reaction = client.post(f"{base}/{message}/reactions", json={"emoji": "x"}, headers=eve)
    assert reaction.status_code == 403


def test_upload_cannot_be_served_as_html(client):
    user, _ = _user(client, "alice")
    files = {"file": ("x.html", b"<script>1</script>", "image/png")}
    key = client.post("/api/v1/media", files=files, headers=user).json()["storage_key"]
    served = client.get(f"/api/v1/media/{key}")
    assert key.endswith(".png")
    assert served.headers["content-type"] == "image/png"
    assert served.headers["x-content-type-options"] == "nosniff"


def test_cors_origins_accept_csv_and_json(monkeypatch):
    for raw in ("http://a.test,http://b.test", '["http://a.test","http://b.test"]'):
        monkeypatch.setenv("CORS_ALLOW_ORIGINS", raw)
        assert Settings().cors_allow_origins == ["http://a.test", "http://b.test"]
