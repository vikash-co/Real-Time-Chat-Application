"""Seed 4 fixed demo accounts + a real conversation so you can log in and view chats.

Accounts (all password: Password123!):
  boy / girl / mom / dad

Creates:
  - friendship boy<->girl, and boy<->mom, boy<->dad, girl<->mom, girl<->dad (so DMs work)
  - a DM between boy & girl with a romantic conversation
  - a "Family" group with all 4, with a group conversation

Idempotent-ish: if a username already exists it just logs in and reuses it, but it
will append more messages each run. Safe to run once.

Run:  python seed_demo.py
"""
from __future__ import annotations

import asyncio
import sys
import uuid

import httpx

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = "http://127.0.0.1:8000/api/v1"
PASSWORD = "Password123!"
DEVICE = {"name": "seed", "platform": "web"}


async def ensure_user(c: httpx.AsyncClient, username: str, display_name: str) -> dict:
    """Register if needed, then log in. Returns {username, id, access}."""
    await c.post(f"{BASE}/auth/register", json={
        "username": username,
        "email": f"{username}@example.com",
        "password": PASSWORD,
        "display_name": display_name,
        "device": DEVICE,
    })  # 201 first time, 409 after — ignore either way
    r = await c.post(f"{BASE}/auth/login", json={
        "username": username, "password": PASSWORD, "device": DEVICE,
    })
    r.raise_for_status()
    data = r.json()
    me = await c.get(f"{BASE}/users/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    return {"username": username, "id": me.json()["id"], "access": data["access_token"]}


def H(u: dict) -> dict:
    return {"Authorization": f"Bearer {u['access']}"}


async def befriend(c: httpx.AsyncClient, a: dict, b: dict) -> None:
    """Make a and b friends (a sends, b accepts). No-op if already friends."""
    r = await c.post(f"{BASE}/friends/requests",
                     json={"to_username": b["username"]}, headers=H(a))
    if r.status_code not in (201,):
        return  # already friends / already pending
    # b accepts
    inc = await c.get(f"{BASE}/friends/requests/incoming", headers=H(b))
    for req in inc.json():
        if req["from_user_id"] == a["id"]:
            await c.post(f"{BASE}/friends/requests/{req['id']}/accept", headers=H(b))
            return


async def send(c: httpx.AsyncClient, sender: dict, chat_id: str, body: str) -> None:
    await c.post(f"{BASE}/chats/{chat_id}/messages",
                 json={"body": body, "client_id": uuid.uuid4().hex[:10]},
                 headers=H(sender))
    await asyncio.sleep(0.05)


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as c:
        print("Creating accounts...")
        boy = await ensure_user(c, "boy", "Rahul (Boy)")
        girl = await ensure_user(c, "girl", "Priya (Girl)")
        mom = await ensure_user(c, "mom", "Mom")
        dad = await ensure_user(c, "dad", "Dad")

        print("Making friendships...")
        for a, b in [(boy, girl), (boy, mom), (boy, dad), (girl, mom), (girl, dad), (mom, dad)]:
            await befriend(c, a, b)

        # ---- DM: boy <-> girl ----
        print("Seeding boy<->girl DM...")
        dm = (await c.post(f"{BASE}/chats/direct",
                           json={"target_user_id": girl["id"]}, headers=H(boy))).json()
        dm_id = dm["id"]
        dm_script = [
            (boy, "hey Priya :)"),
            (girl, "hii Rahul! how are you"),
            (boy, "good now that you texted 😊 what are you up to?"),
            (girl, "just got home. long day at work"),
            (boy, "wanna grab coffee this weekend?"),
            (girl, "yes! i'd love that"),
            (boy, "saturday 11am, the place near the park?"),
            (girl, "perfect. it's a date 💕"),
            (boy, "can't wait. i really like you Priya"),
            (girl, "i like you too Rahul ❤️ so... are we official now?"),
            (boy, "boyfriend and girlfriend? yes please 🥰"),
            (girl, "yayy! 💑 should we tell our parents?"),
            (boy, "let's make a family group and tell them together"),
            (girl, "great idea, do it!"),
        ]
        for sender, line in dm_script:
            await send(c, sender, dm_id, line)

        # ---- Group: Family (boy, girl, mom, dad) ----
        print("Seeding Family group...")
        grp = (await c.post(f"{BASE}/chats/group",
                            json={"title": "Family 👨‍👩‍👧‍👦", "member_ids": [girl["id"]]},
                            headers=H(boy))).json()
        grp_id = grp["id"]
        # boy is admin/creator -> add both parents
        await c.post(f"{BASE}/chats/{grp_id}/members", json={"user_id": mom["id"]}, headers=H(boy))
        await c.post(f"{BASE}/chats/{grp_id}/members", json={"user_id": dad["id"]}, headers=H(boy))
        grp_script = [
            (boy, "Mom, Dad — we have some news 🎉"),
            (girl, "Hello aunty, uncle! 🙏"),
            (boy, "Priya and I are officially together 💑"),
            (mom, "Oh how wonderful! Congratulations you two ❤️"),
            (dad, "Proud of you both. Welcome to the family, Priya!"),
            (girl, "Thank you so much, that means a lot 🥹"),
            (mom, "We should all have dinner this Sunday to celebrate"),
            (dad, "Sunday it is. I'll book the restaurant 🍽️"),
            (boy, "Sounds perfect. Love you all ❤️"),
            (girl, "Can't wait! 💕"),
        ]
        for sender, line in grp_script:
            await send(c, sender, grp_id, line)

        print("\n" + "=" * 56)
        print("DONE. Log in at http://127.0.0.1:5173 with:")
        print("=" * 56)
        for u, who in [(boy, "Boyfriend"), (girl, "Girlfriend"), (mom, "Mom"), (dad, "Dad")]:
            print(f"  {who:11s}  username: {u['username']:6s}  password: {PASSWORD}")
        print("=" * 56)
        print("You'll see: a 'boy<->girl' DM and a 'Family' group, both with messages.")


if __name__ == "__main__":
    asyncio.run(main())
