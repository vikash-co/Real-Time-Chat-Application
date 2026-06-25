"""End-to-end scenario test driving the LIVE running server (HTTP + WebSocket).

Reproduces test_case.md:
  roles: boyfriend, girlfriend, and their parents (mom, dad)
  1. boy adds girl -> girl accepts -> they DM-chat -> "become boyfriend/girlfriend"
  2. create a group, add both parents, group chat
  3. a long (>=1h worth) conversation
  4. delete-for-me, delete-for-everyone, clear-chat

Run:  python e2e_scenario.py
Exits 0 if all checks pass, 1 otherwise. Prints a PASS/FAIL log.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
import uuid

import httpx
import websockets

# Windows consoles default to cp1252 and choke on emoji in our log lines.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = "http://127.0.0.1:8000/api/v1"
WS = "ws://127.0.0.1:8000/ws"

# ---- tiny test harness -----------------------------------------------------
PASS = 0
FAIL = 0
FAILURES: list[str] = []


def check(cond: bool, label: str, detail: str = "") -> bool:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {label}")
    else:
        FAIL += 1
        FAILURES.append(f"{label} :: {detail}")
        print(f"  [FAIL] {label}  -- {detail}")
    return cond


def section(t: str) -> None:
    print(f"\n=== {t} ===")


DEVICE = {"name": "e2e", "platform": "test"}


async def register(client: httpx.AsyncClient, who: str) -> dict:
    """Register a fresh user; returns dict with tokens + id."""
    suffix = uuid.uuid4().hex[:8]
    username = f"{who}_{suffix}"
    payload = {
        "username": username,
        "email": f"{username}@example.com",
        "password": "Password123!",
        "display_name": who.capitalize(),
        "device": DEVICE,
    }
    r = await client.post(f"{BASE}/auth/register", json=payload)
    r.raise_for_status()
    reg = r.json()
    # Register returns only {id, username, display_name}; log in for tokens.
    r2 = await client.post(f"{BASE}/auth/login", json={
        "username": username, "password": "Password123!", "device": DEVICE,
    })
    r2.raise_for_status()
    data = r2.json()
    return {
        "username": username,
        "access": data["access_token"],
        "refresh": data["refresh_token"],
        "id": reg["id"],
    }


def auth(u: dict) -> dict:
    return {"Authorization": f"Bearer {u['access']}"}


class WsClient:
    """Minimal WS client that collects inbound events into a list."""

    def __init__(self, token: str, name: str) -> None:
        self.token = token
        self.name = name
        self.events: list[dict] = []
        self._ws = None
        self._task = None

    async def __aenter__(self):
        self._ws = await websockets.connect(f"{WS}?token={self.token}", open_timeout=10)
        self._task = asyncio.create_task(self._reader())
        # wait for connection.ready
        await asyncio.sleep(0.3)
        return self

    async def __aexit__(self, *exc):
        if self._task:
            self._task.cancel()
        if self._ws:
            await self._ws.close()

    async def _reader(self):
        try:
            async for raw in self._ws:
                try:
                    self.events.append(json.loads(raw))
                except Exception:
                    pass
        except Exception:
            pass

    async def send(self, obj: dict):
        await self._ws.send(json.dumps(obj))

    def of_type(self, t: str) -> list[dict]:
        return [e for e in self.events if e.get("type") == t]

    def clear(self):
        self.events.clear()


async def main() -> int:
    async with httpx.AsyncClient(timeout=30) as client:
        section("Setup: register 4 roles (boy, girl, mom, dad)")
        boy = await register(client, "boy")
        girl = await register(client, "girl")
        mom = await register(client, "mom")
        dad = await register(client, "dad")
        check(all([boy, girl, mom, dad]), "registered 4 users")
        print(f"    boy={boy['username']} girl={girl['username']} mom={mom['username']} dad={dad['username']}")

        # ------------------------------------------------------------------
        section("Step 1: boy searches girl + sends friend request")
        r = await client.get(f"{BASE}/users/search", params={"username": girl["username"]}, headers=auth(boy))
        check(r.status_code == 200, "boy can search girl by username", f"{r.status_code} {r.text[:200]}")

        r = await client.post(f"{BASE}/friends/requests", json={"to_username": girl["username"]}, headers=auth(boy))
        check(r.status_code == 201, "boy sends friend request", f"{r.status_code} {r.text[:200]}")

        # girl sees incoming
        r = await client.get(f"{BASE}/friends/requests/incoming", headers=auth(girl))
        incoming = r.json() if r.status_code == 200 else []
        check(len(incoming) == 1, "girl has 1 incoming request", f"{r.status_code} {incoming}")
        req_id = incoming[0]["id"] if incoming else None

        section("Step 2: girl accepts -> they become friends")
        r = await client.post(f"{BASE}/friends/requests/{req_id}/accept", headers=auth(girl))
        check(r.status_code == 200, "girl accepts request", f"{r.status_code} {r.text[:200]}")

        r = await client.get(f"{BASE}/friends", headers=auth(boy))
        boy_friends = r.json() if r.status_code == 200 else []
        check(any(f["id"] == girl["id"] for f in boy_friends), "girl in boy's friends list", str(boy_friends))
        r = await client.get(f"{BASE}/friends", headers=auth(girl))
        girl_friends = r.json() if r.status_code == 200 else []
        check(any(f["id"] == boy["id"] for f in girl_friends), "boy in girl's friends list", str(girl_friends))

        # ------------------------------------------------------------------
        section("Step 3: open DM + long realtime conversation over WebSocket")
        r = await client.post(f"{BASE}/chats/direct", json={"target_user_id": girl["id"]}, headers=auth(boy))
        check(r.status_code == 200, "boy opens DM with girl", f"{r.status_code} {r.text[:200]}")
        dm = r.json()
        dm_id = dm["id"]

        # A ~1-hour conversation: 60 turns (one per "minute"), alternating sender.
        SCRIPT = [
            "hey :)", "hi! how are you", "good, thinking about you", "aww same here",
            "what are you doing this weekend", "nothing planned, you?",
            "wanna grab coffee?", "yes! i'd love that", "saturday 11am?",
            "perfect, the place near the park", "it's a date", "can't wait",
        ]
        async with WsClient(boy["access"], "boy") as boy_ws, WsClient(girl["access"], "girl") as girl_ws:
            check(len(boy_ws.of_type("connection.ready")) == 1, "boy WS connection.ready", str(boy_ws.events))
            check(len(girl_ws.of_type("connection.ready")) == 1, "girl WS connection.ready", str(girl_ws.events))
            boy_ws.clear(); girl_ws.clear()

            turns = 60
            last_msg_id = None
            for i in range(turns):
                sender_ws = boy_ws if i % 2 == 0 else girl_ws
                line = SCRIPT[i % len(SCRIPT)]
                cid = f"c{i}-{uuid.uuid4().hex[:6]}"
                await sender_ws.send({
                    "type": "message.send",
                    "data": {"chat_id": dm_id, "type": "text", "body": f"{line} ({i+1})", "client_id": cid},
                })
                await asyncio.sleep(0.05)

            await asyncio.sleep(1.0)  # let fan-out settle

            # Both sides should have received message.created fan-outs.
            boy_recv = boy_ws.of_type("message.created")
            girl_recv = girl_ws.of_type("message.created")
            check(len(girl_recv) >= turns // 2, "girl received boy's messages via WS",
                  f"got {len(girl_recv)} expected >= {turns // 2}")
            check(len(boy_recv) >= turns // 2, "boy received girl's messages via WS",
                  f"got {len(boy_recv)} expected >= {turns // 2}")
            check(len(boy_ws.of_type("message.ack")) >= turns // 2, "boy got message.ack for own sends",
                  f"{len(boy_ws.of_type('message.ack'))}")

            # Persisted history should hold all 60.
            r = await client.get(f"{BASE}/chats/{dm_id}/messages", params={"limit": 100}, headers=auth(boy))
            hist = r.json()["items"] if r.status_code == 200 else []
            check(len(hist) >= turns, "DM history persisted all messages",
                  f"got {len(hist)} expected >= {turns}")
            last_msg_id = hist[-1]["id"] if hist else None  # newest (list returns oldest..newest? verify)

            # Read receipt: girl marks read up to last message
            if hist:
                newest = hist[-1]["id"]
                await girl_ws.send({"type": "message.read",
                                    "data": {"chat_id": dm_id, "up_to_message_id": newest}})
                await asyncio.sleep(0.5)
                check(len(boy_ws.of_type("message.read")) >= 1, "boy notified of read receipt",
                      str(boy_ws.of_type("message.read")))

            # Typing indicator
            girl_ws.clear()
            await boy_ws.send({"type": "typing.start", "data": {"chat_id": dm_id}})
            await asyncio.sleep(0.4)
            check(len(girl_ws.of_type("typing")) >= 1, "girl sees boy typing", str(girl_ws.of_type("typing")))

            # Reply-to + reaction + edit (HTTP)
            r = await client.post(f"{BASE}/chats/{dm_id}/messages",
                                  json={"body": "marry me?", "client_id": f"rep-{uuid.uuid4().hex[:6]}",
                                        "reply_to_id": hist[0]["id"] if hist else None},
                                  headers=auth(boy))
            check(r.status_code == 201, "boy sends reply-to message", f"{r.status_code} {r.text[:200]}")
            reply_msg = r.json() if r.status_code == 201 else {}

            if reply_msg:
                rid = reply_msg["id"]
                r = await client.post(f"{BASE}/chats/{dm_id}/messages/{rid}/reactions",
                                      json={"emoji": "❤️"}, headers=auth(girl))
                check(r.status_code == 200, "girl reacts ❤️ to boy's message", f"{r.status_code} {r.text[:200]}")

                r = await client.patch(f"{BASE}/chats/{dm_id}/messages/{rid}",
                                       json={"body": "will you marry me? 💍"}, headers=auth(boy))
                check(r.status_code == 200, "boy edits his message", f"{r.status_code} {r.text[:200]}")

            # Search
            r = await client.get(f"{BASE}/chats/{dm_id}/search", params={"q": "coffee"}, headers=auth(boy))
            check(r.status_code == 200 and len(r.json()["items"]) >= 1, "search finds 'coffee'",
                  f"{r.status_code} {r.text[:200]}")

        # ------------------------------------------------------------------
        section("Step 4: create group + add both parents + group chat")
        r = await client.post(f"{BASE}/chats/group",
                              json={"title": "Family 👨‍👩‍👧‍👦", "member_ids": [girl["id"]]},
                              headers=auth(boy))
        check(r.status_code == 201, "boy creates group with girl", f"{r.status_code} {r.text[:200]}")
        grp = r.json()
        grp_id = grp["id"]

        # add mom and dad (boy is admin/creator)
        r = await client.post(f"{BASE}/chats/{grp_id}/members", json={"user_id": mom["id"]}, headers=auth(boy))
        check(r.status_code in (201, 204), "add mom to group", f"{r.status_code} {r.text[:200]}")
        r = await client.post(f"{BASE}/chats/{grp_id}/members", json={"user_id": dad["id"]}, headers=auth(boy))
        check(r.status_code in (201, 204), "add dad to group", f"{r.status_code} {r.text[:200]}")

        r = await client.get(f"{BASE}/chats/{grp_id}", headers=auth(mom))
        check(r.status_code == 200 and len(r.json()["members"]) == 4, "group has 4 members",
              f"{r.status_code} {r.text[:200]}")

        # group conversation over WS — all 4 connect; mom/dad joined AFTER group creation
        async with WsClient(boy["access"], "boy") as bws, \
                   WsClient(girl["access"], "girl") as gws, \
                   WsClient(mom["access"], "mom") as mws, \
                   WsClient(dad["access"], "dad") as dws:
            for ws in (bws, gws, mws, dws):
                ws.clear()
            group_lines = [
                (bws, "Mom, Dad — we have news 🎉"),
                (gws, "We're officially together! 💑"),
                (mws, "Oh how wonderful! congratulations ❤️"),
                (dws, "Proud of you both. Welcome to the family!"),
                (bws, "Thank you both so much 🙏"),
                (gws, "Love you all"),
            ]
            for ws, line in group_lines:
                await ws.send({"type": "message.send",
                               "data": {"chat_id": grp_id, "type": "text", "body": line,
                                        "client_id": uuid.uuid4().hex[:8]}})
                await asyncio.sleep(0.15)
            await asyncio.sleep(1.0)

            # CRITICAL: mom & dad were added AFTER group creation. Their WS chat_ids
            # were computed at connect time AND they connected after being added,
            # so they SHOULD receive. But if a member is added mid-session this fails.
            check(len(mws.of_type("message.created")) >= 4, "mom receives group messages via WS",
                  f"got {len(mws.of_type('message.created'))}")
            check(len(dws.of_type("message.created")) >= 4, "dad receives group messages via WS",
                  f"got {len(dws.of_type('message.created'))}")

            # Now test the mid-session add bug: create a 2nd group with just boy+girl,
            # connect a fresh member's socket, THEN add them, then send.
            r2 = await client.post(f"{BASE}/chats/group",
                                   json={"title": "Mid-session test", "member_ids": [girl["id"]]},
                                   headers=auth(boy))
            g2 = r2.json()["id"]
            async with WsClient(mom["access"], "mom2") as mid_ws:
                mid_ws.clear()
                # add mom to g2 AFTER her socket is already open
                await client.post(f"{BASE}/chats/{g2}/members", json={"user_id": mom["id"]}, headers=auth(boy))
                await asyncio.sleep(0.3)
                await bws.send({"type": "message.send",
                                "data": {"chat_id": g2, "type": "text", "body": "can you see this mom?",
                                         "client_id": uuid.uuid4().hex[:8]}})
                await asyncio.sleep(0.8)
                got = len(mid_ws.of_type("message.created"))
                check(got >= 1, "mom receives msg in group she was added to mid-session (KNOWN RISK)",
                      f"got {got} — if 0, mid-session members don't get fan-out until reconnect")

        # ------------------------------------------------------------------
        section("Step 5: delete-for-me, delete-for-everyone, clear-chat")
        # send a few messages from boy in DM to delete
        ids = []
        for i in range(3):
            r = await client.post(f"{BASE}/chats/{dm_id}/messages",
                                  json={"body": f"to-delete {i}", "client_id": uuid.uuid4().hex[:8]},
                                  headers=auth(boy))
            ids.append(r.json()["id"])

        # delete for me (boy)
        r = await client.delete(f"{BASE}/chats/{dm_id}/messages/{ids[0]}",
                                params={"for_everyone": "false"}, headers=auth(boy))
        check(r.status_code == 200, "delete-for-me returns 200", f"{r.status_code} {r.text[:200]}")
        # boy should NOT see it; girl SHOULD still see it
        r = await client.get(f"{BASE}/chats/{dm_id}/messages", params={"limit": 100}, headers=auth(boy))
        boy_view = {m["id"]: m for m in r.json()["items"]}
        check(boy_view.get(ids[0], {}).get("deleted_for_me") is True,
              "deleted-for-me flagged in boy's view", str(boy_view.get(ids[0])))
        r = await client.get(f"{BASE}/chats/{dm_id}/messages", params={"limit": 100}, headers=auth(girl))
        girl_view = {m["id"]: m for m in r.json()["items"]}
        check(girl_view.get(ids[0], {}).get("deleted_for_me") in (False, None) and girl_view.get(ids[0], {}).get("body") is not None,
              "girl still sees the delete-for-me message", str(girl_view.get(ids[0])))

        # delete for everyone (boy deletes his own)
        r = await client.delete(f"{BASE}/chats/{dm_id}/messages/{ids[1]}",
                                params={"for_everyone": "true"}, headers=auth(boy))
        check(r.status_code == 200, "delete-for-everyone returns 200", f"{r.status_code} {r.text[:200]}")
        r = await client.get(f"{BASE}/chats/{dm_id}/messages", params={"limit": 100}, headers=auth(girl))
        girl_view = {m["id"]: m for m in r.json()["items"]}
        check(girl_view.get(ids[1], {}).get("body") is None,
              "delete-for-everyone hides body for girl too", str(girl_view.get(ids[1])))

        # delete-for-everyone permission: girl tries to delete boy's message -> should 403
        r = await client.delete(f"{BASE}/chats/{dm_id}/messages/{ids[2]}",
                                params={"for_everyone": "true"}, headers=auth(girl))
        check(r.status_code == 403, "girl cannot delete-for-everyone boy's msg (403)", f"{r.status_code} {r.text[:200]}")

        # clear chat — boy clears his copy of the DM
        # count what girl sees BEFORE (should be unaffected after boy clears)
        r = await client.get(f"{BASE}/chats/{dm_id}/messages", params={"limit": 100}, headers=auth(girl))
        girl_before = [m for m in r.json()["items"] if not m.get("deleted_for_me")]
        r = await client.delete(f"{BASE}/chats/{dm_id}/messages", headers=auth(boy))
        check(r.status_code in (200, 204), "CLEAR CHAT endpoint works",
              f"got {r.status_code} {r.text[:150]}")
        # boy should now see zero non-cleared messages
        r = await client.get(f"{BASE}/chats/{dm_id}/messages", params={"limit": 100}, headers=auth(boy))
        boy_after = [m for m in r.json()["items"] if not m.get("deleted_for_me")]
        check(len(boy_after) == 0, "clear-chat: boy sees no messages after clearing",
              f"boy still sees {len(boy_after)}")
        # girl unaffected
        r = await client.get(f"{BASE}/chats/{dm_id}/messages", params={"limit": 100}, headers=auth(girl))
        girl_after = [m for m in r.json()["items"] if not m.get("deleted_for_me")]
        check(len(girl_after) == len(girl_before) and len(girl_after) > 0,
              "clear-chat is per-user: girl still sees her messages",
              f"girl before={len(girl_before)} after={len(girl_after)}")
        # clear-chat permission: a non-member cannot clear
        r = await client.delete(f"{BASE}/chats/{dm_id}/messages", headers=auth(mom))
        check(r.status_code == 403, "clear-chat: non-member gets 403", f"{r.status_code} {r.text[:120]}")

    # --------------------------------------------------------------------
    print("\n" + "=" * 60)
    print(f"RESULT: {PASS} passed, {FAIL} failed")
    if FAILURES:
        print("\nFailures:")
        for f in FAILURES:
            print(f"  - {f}")
    print("=" * 60)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
