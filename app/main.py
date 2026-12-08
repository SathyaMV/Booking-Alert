"""FastAPI app: polls District every POLL_SECONDS and alerts once per theatre."""
from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path

import httpx
from fastapi import FastAPI, Header, HTTPException

from .checker import check_all, load_config
from .notify import notify_all

POLL_SECONDS = int(os.getenv("POLL_SECONDS", "60"))
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
STATE_FILE = Path(os.getenv("STATE_FILE", "state.json"))
IST = timezone(timedelta(hours=5, minutes=30))

log = logging.getLogger("watcher")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

state = {"notified": {}, "last_check": None, "last_errors": [], "checks": 0, "last_found": {}}
if STATE_FILE.exists():
    try:
        state["notified"] = json.loads(STATE_FILE.read_text()).get("notified", {})
    except Exception:
        pass


def now() -> str:
    return datetime.now(IST).strftime("%d %b %Y, %I:%M:%S %p IST")


async def run_check(client: httpx.AsyncClient) -> dict:
    found, errors = await check_all(client)
    state.update(last_check=now(), last_errors=errors, last_found=found)
    state["checks"] += 1
    new = {tid: info for tid, info in found.items() if tid not in state["notified"]}
    if new:
        names = ", ".join(i["name"] for i in new.values())
        subject = f"🎬 Avengers: Doomsday booking OPEN at {names}"
        body = "\n".join(
            f"• {i['name']}  (listed as: {i['line']})\n  Book: {i['url']}" for i in new.values()
        ) + f"\n\nDetected {now()}. Also check BookMyShow / the theatre's own app."
        results = await notify_all(client, subject, body)
        log.info("ALERT %s -> %s", names, results)
        for tid in new:
            state["notified"][tid] = now()
        STATE_FILE.write_text(json.dumps({"notified": state["notified"]}))
    if errors:
        log.warning("errors: %s", errors)
    return {"found": found, "new": list(new), "errors": errors}


async def poll_loop(app: FastAPI):
    async with httpx.AsyncClient() as client:
        app.state.client = client
        while True:
            try:
                await run_check(client)
            except Exception:
                log.exception("check failed")
            await asyncio.sleep(POLL_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(poll_loop(app))
    yield
    task.cancel()


app = FastAPI(title="Avengers: Doomsday booking watcher", lifespan=lifespan)


def _auth(token: str | None):
    if ADMIN_TOKEN and token != ADMIN_TOKEN:
        raise HTTPException(401, "bad token")


@app.get("/")
def health():
    return {"ok": True, "last_check": state["last_check"], "checks": state["checks"]}


@app.get("/status")
def status():
    _, theatres = load_config()
    return {
        "poll_seconds": POLL_SECONDS,
        "last_check": state["last_check"],
        "checks": state["checks"],
        "errors": state["last_errors"],
        "theatres": {
            t.name: {"booking_open": t.id in state["last_found"],
                     "alerted_at": state["notified"].get(t.id)}
            for t in theatres
        },
    }


@app.post("/check")
async def check_now(x_token: str | None = Header(None)):
    _auth(x_token)
    async with httpx.AsyncClient() as client:
        return await run_check(client)


@app.post("/test-notify")
async def test_notify(x_token: str | None = Header(None)):
    _auth(x_token)
    async with httpx.AsyncClient() as client:
        return {"results": await notify_all(
            client, "✅ Doomsday watcher test", f"Your alerts are working. {now()}")}


@app.post("/reset")
def reset(x_token: str | None = Header(None)):
    """Forget which theatres were alerted so they alert again."""
    _auth(x_token)
    state["notified"] = {}
    STATE_FILE.write_text(json.dumps({"notified": {}}))
    return {"ok": True}
