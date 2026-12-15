"""The Aurora agent's link. The agent DIALS OUT to wss://<switchboard>/agent with its own bearer key; the switchboard
checks only the key's SHA-256 (AGENT_KEY_SHA256; unset = every agent refused). One agent at a time: a newer one
replaces the older (4409). 15 s with no status = offline. Message contents and the key are never logged.

Agent -> switchboard: hello, status, bench (job events), files_reply, launch_result, media_chunk / media_done /
  media_refused (Stage B: whole pinned videos, see media_store.py), checklist_drafts (Stage C, checklist_review.py)
Switchboard -> agent: switches, bench_start, bench_control, files_list, file_get, launch, media_want"""
import asyncio
import json
import logging
import time
import uuid

from psycopg.types.json import Jsonb
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocket

from app import activity, alerts, areas, benches, checklist_review, denylist, launchers, media_store, signing, switches

log = logging.getLogger("switchboard.agent")
OFFLINE_AFTER = 15.0
REFUSED, REPLACED, TOO_BIG = 4401, 4409, 4413
MAX_FRAME = 4 * 1024 * 1024


class AgentLink:
    def __init__(self):
        self.ws: WebSocket | None = None
        self.last_status = 0.0
        self.hello: dict = {}
        self.waiting: dict[str, asyncio.Future] = {}
        self.lock = asyncio.Lock()
        self.ever_online = False            # for the URGENT "agent down" alert
        self.down_since = None
        self.down_alerted = False
        self.media = media_store.Intake()   # Stage B: one whole pinned video at a time

    def online(self) -> bool:
        return self.ws is not None and time.monotonic() - self.last_status < OFFLINE_AFTER

    async def attach(self, ws: WebSocket):
        old, self.ws, self.last_status = self.ws, ws, 0.0
        if old is not None:
            try:
                await old.close(code=REPLACED)
            except Exception:
                pass

    def detach(self, ws: WebSocket):
        if self.ws is ws:
            self.ws = None
            self.media._drop()             # a half-sent video is thrown away; asked again later
            for f in self.waiting.values():
                if not f.done():
                    f.set_exception(ConnectionError("agent offline"))
            self.waiting.clear()

    async def send(self, frame: dict) -> bool:
        ws = self.ws
        if ws is None:
            return False
        async with self.lock:
            try:
                await ws.send_text(json.dumps(frame, separators=(",", ":"), default=str))
                return True
            except Exception:
                return False

    async def request(self, frame: dict, timeout: float = 20.0) -> dict:
        if not self.online():
            raise ConnectionError("The Aurora agent is offline.")
        rid = uuid.uuid4().hex
        fut = asyncio.get_running_loop().create_future()
        self.waiting[rid] = fut
        try:
            if not await self.send({**frame, "req_id": rid}):
                raise ConnectionError("The Aurora agent is offline.")
            return await asyncio.wait_for(fut, timeout)
        finally:
            self.waiting.pop(rid, None)


async def pump(app) -> None:
    """Dispatch queued jobs to free benches and approved launchers to the agent."""
    link: AgentLink = app.state.agent
    db = app.state.db

    def work():
        with db.connection() as conn:
            starts = [benches.start_frame(conn, j) for j in benches.dispatch(conn, link.online())]
            launches = launchers.ready_to_send(conn) if link.online() else []
            if link.online():                               # approved archives: asked again until the Aurora answers
                launches = launches + areas.ready_to_archive(conn)
            return starts, launches

    starts, launches = await run_in_threadpool(work)
    for f in starts + launches:
        await link.send(f)


async def switch_frame(app) -> dict:
    def work():
        with app.state.db.connection() as conn:
            return {k: v["on"] for k, v in switches.all_states(conn).items()}
    return {"t": "switches", "switches": await run_in_threadpool(work)}


async def handle(app, ws: WebSocket) -> None:
    await ws.accept()
    cfg, link, db = app.state.cfg, app.state.agent, app.state.db
    if not signing.agent_key_ok(signing.bearer(ws.headers.get("authorization")), cfg.agent_key_sha256):
        log.info("agent refused")
        await ws.close(code=REFUSED)
        return
    await link.attach(ws)
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            text = msg.get("text")
            if text is None:
                continue
            if len(text) > MAX_FRAME:
                await ws.close(code=TOO_BIG)
                break
            try:
                frame = json.loads(text)
            except ValueError:
                continue
            if not isinstance(frame, dict) or link.ws is not ws:
                continue
            t = frame.get("t")
            if t == "hello":
                link.hello = {k: str(frame.get(k, ""))[:60] for k in ("agent", "version")}
                await run_in_threadpool(_log, db, "agent.connected", link.hello)
                link.last_status = time.monotonic()
                await link.send(await switch_frame(app))
            elif t == "status":
                link.last_status = time.monotonic()
                link.ever_online, link.down_since, link.down_alerted = True, None, False
                await run_in_threadpool(_store_status, db, frame.get("data") or {})
                await link.send(await switch_frame(app))
                await pump(app)
                await ask_media(app)
            elif t == "bench":
                freed = await run_in_threadpool(_bench_event, db, frame)
                if freed:
                    await pump(app)
            elif t == "project_archived":
                await run_in_threadpool(_archived, db, frame)
            elif t == "files_reply":
                fut = link.waiting.get(str(frame.get("req_id")))
                if fut and not fut.done():
                    fut.set_result(frame)
            elif t == "launch_result":
                await run_in_threadpool(_launch_result, db, frame)
            elif t == "board":
                await run_in_threadpool(_store_board, db, frame.get("data") or {})
            elif t == "checklist_drafts":
                await run_in_threadpool(_drafts, db, frame.get("data") or {})
            elif t in ("media_chunk", "media_done", "media_refused"):
                await run_in_threadpool(_media, db, link.media, t, frame)
    except Exception:
        pass                                     # a dropped link is normal (Aurora asleep, redeploy)
    finally:
        link.detach(ws)
        if link.ws is None:
            await run_in_threadpool(_log, db, "agent.disconnected", {})


async def ask_media(app) -> None:
    """Ask the agent for the next pinned video a saved post needs (MARKETING on + a media volume; one at a time)."""
    link: AgentLink = app.state.agent
    if link.media.busy or not link.online():
        return

    def work():
        with app.state.db.connection() as conn:
            return media_store.next_ask(conn)
    frame = await run_in_threadpool(work)
    if frame:
        await link.send(frame)


def _media(db, intake, t, frame):
    with db.connection() as conn:
        return {"media_chunk": intake.chunk, "media_done": intake.done, "media_refused": intake.refused}[t](conn, frame)


def _drafts(db, data):
    with db.connection() as conn:
        return checklist_review.receive(conn, data)


def _log(db, kind, detail):
    with db.connection() as conn:
        activity.log(conn, "agent", kind, "agent", **detail)


def _store_status(db, data: dict):
    with db.connection() as conn:
        conn.execute("INSERT INTO aurora_status (id, at, data) VALUES (1, now(), %s)"
                     " ON CONFLICT (id) DO UPDATE SET at = excluded.at, data = excluded.data", (Jsonb(data),))
        areas.sync_lanes(conn, data.get("lane_folders"))  # work areas come from the real Desktop folders
        alerts.check_status_urgent(conn, data)          # a failed backup is URGENT (once per run)


def _store_board(db, data: dict):
    from app import board
    with db.connection() as conn:
        if switches.is_on(conn, "STATUS_BOARD"):        # switch off: a reading is dropped, never kept
            board.store(conn, data)


def _bench_event(db, frame) -> bool:
    with db.connection() as conn:
        return benches.on_agent_event(conn, frame)


def _archived(db, frame):
    with db.connection() as conn:
        areas.archive_done(conn, str(frame.get("area") or ""), bool(frame.get("ok")), str(frame.get("message") or ""),
                           str(frame.get("to") or ""))


def _launch_result(db, frame):
    with db.connection() as conn:
        launchers.on_result(conn, frame)


def clean_listing(entries: list) -> list:
    """The switchboard's second check on anything the agent lists."""
    out = []
    for e in entries or []:
        name = str(e.get("name", ""))
        if not name or denylist.denied_name(name) or name.lower() in denylist.HIDDEN:
            continue
        out.append({"name": name[:200], "dir": bool(e.get("dir")), "size": int(e.get("size") or 0),
                    "mtime": e.get("mtime")})
    return out
