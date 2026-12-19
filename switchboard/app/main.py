"""Factory Switchboard: FastAPI app. Owner-only (Dee) except the two signed doors (/intake/v1/events from BOSS HQ and
askbrea HQ, /brea/v1/decisions from Brea 3) and the agent's link (/agent, bearer key checked by SHA-256).
Every state-changing /api call needs the X-Switchboard header (a cross-site page can't send it) and Dee's session."""
import asyncio
import base64
import contextlib
import json
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from app import (activity, agent_link, alerts, approvals, architect, areas, auth, benches, board, brea, brea_sight, buffer, keys_room, denylist,
                 design_room, notify, support_chat, watchdog,
                 doors, ideas, inbox, intake, launchers, marketing, marketing_brea, signing, support, switches, vault, voice)
from app.config import Config, from_env
from app.db import Database, migrate

log = logging.getLogger("switchboard")
STATIC = Path(__file__).resolve().parent.parent / "static"
FILE_MAX = 2 * 1024 * 1024
TRIES = auth.Tries()


def create_app(cfg: Config | None = None, db: Database | None = None) -> FastAPI:
    cfg = cfg or from_env()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        if app.state.db is None:
            migrate(cfg.database_url)
            app.state.db = Database(cfg.database_url)
            app.state.db.open()
            app.state.own_db = True
        tasks = []
        if cfg.background:
            tasks.append(asyncio.create_task(_alert_loop(app)))
            tasks.append(asyncio.create_task(_pump_loop(app)))
        try:
            yield
        finally:
            for t in tasks:
                t.cancel()
            if app.state.own_db:
                app.state.db.close()

    app = FastAPI(title="Factory Switchboard", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.cfg, app.state.db, app.state.own_db = cfg, db, False
    app.state.agent = agent_link.AgentLink()
    app.state.voice_connector = voice.deepgram_connector          # tests swap in a fake Deepgram

    # ── errors: every refusal is a plain sentence ─────────────────────────────────────────────────────────────
    @app.exception_handler(keys_room.KeysError)
    async def _keys_refused(request, exc):
        return JSONResponse({"ok": False, "message": exc.message}, status_code=exc.status)

    @app.exception_handler(switches.SwitchOff)
    async def _switch_off(request, exc):
        return JSONResponse({"ok": False, "switch": "off", "key": exc.key, "message": "Switch off"}, status_code=409)

    for cls in (approvals.Refused, areas.AreaError, intake.IntakeError, benches.BenchError, support.CaseError, launchers.LaunchError,
                vault.VaultError, architect.ArchitectError, signing.BadSignature, ideas.IdeaError, doors.DoorError,
                board.BoardError, support_chat.SupportError, watchdog.WatchError,
                voice.VoiceError):
        @app.exception_handler(cls)
        async def _refused(request, exc):
            return JSONResponse({"ok": False, "message": exc.message}, status_code=exc.code)

    def conn():
        return app.state.db.connection()

    def owner(request: Request) -> str:
        who = auth.require_owner(request)
        if request.method not in ("GET", "HEAD") and request.headers.get("x-switchboard") != "1":
            raise HTTPException(403, "Missing the switchboard header.")
        return who

    # ── pages ─────────────────────────────────────────────────────────────────────────────────────────────────
    @app.get("/")
    def index():
        return RedirectResponse("/static/index.html", status_code=302)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "font-src 'self'; connect-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["X-Frame-Options"] = "DENY"
        if request.url.path.startswith("/static/") and request.url.path.endswith((".html", ".js", ".css")):
            resp.headers["Cache-Control"] = "no-cache"
        return resp

    if STATIC.exists():
        app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/health")
    def health():
        return {"ok": True}

    # ── sign-in ───────────────────────────────────────────────────────────────────────────────────────────────
    @app.post("/api/login")
    async def login(request: Request):
        who = request.client.host if request.client else "?"
        if not TRIES.allowed(who):
            raise HTTPException(429, "Too many tries. Wait 15 minutes.")
        body = await request.json()
        if not cfg.owner_password_hash or not cfg.session_secret:
            raise HTTPException(503, "Sign-in isn't set up yet (OWNER_PASSWORD_HASH / SESSION_SECRET).")
        if not await run_in_threadpool(auth.password_ok, str(body.get("password", "")), cfg.owner_password_hash):
            TRIES.failed(who)
            raise HTTPException(401, "That's not it.")
        resp = JSONResponse({"ok": True})
        resp.set_cookie(auth.COOKIE, auth.session_cookie(cfg.session_secret), max_age=auth.MAX_AGE, httponly=True,
                        secure=cfg.secure_cookies, samesite="strict", path="/")
        with conn() as c:
            activity.log(c, "dee", "signed_in", "owner")
        return resp

    @app.post("/api/logout")
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(auth.COOKIE, path="/")
        return resp

    @app.get("/api/me")
    def me(request: Request):
        return {"signed_in": auth.owner_of(request) is not None}

    # ── overview, switches, activity ──────────────────────────────────────────────────────────────────────────
    @app.get("/api/state")
    def state(who: str = Depends(owner)):
        with conn() as c:
            aur = c.execute("SELECT at, data FROM aurora_status WHERE id = 1").fetchone()
            return {"switches": switches.all_states(c), "agent_online": app.state.agent.online(),
                    "agent": app.state.agent.hello, "aurora": aur,
                    "approvals_waiting": len(approvals.pending(c)),
                    "review_waiting": len(inbox.items(c)) if switches.is_on(c, "REVIEW") else 0,
                    "lanes": areas.listing(c)}

    @app.post("/api/switches/{key}")
    async def set_switch(key: str, request: Request, who: str = Depends(owner)):
        on = bool((await request.json()).get("on"))
        with conn() as c:
            switches.set_switch(c, key.upper(), on, who)
        await app.state.agent.send(await agent_link.switch_frame(app))
        return {"ok": True}

    @app.get("/api/activity")
    def get_activity(limit: int = 100, who: str = Depends(owner)):
        with conn() as c:
            return activity.recent(c, limit)

    # ── INTAKE ────────────────────────────────────────────────────────────────────────────────────────────────
    @app.post("/intake/v1/events")
    async def intake_events(request: Request):
        body = await request.body()
        with conn() as c:
            switches.require(c, "INTAKE")
            return intake.receive(c, cfg.intake_secrets, request.headers.get("factory-source"),
                                  request.headers.get("factory-signature"), body)

    @app.get("/api/leads")
    def leads(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "INTAKE")
            return intake.board(c)

    @app.post("/api/leads/{lead_id}/stage")
    async def lead_stage(lead_id: int, request: Request, who: str = Depends(owner)):
        body = await request.json()
        with conn() as c:
            switches.require(c, "INTAKE")
            intake.move(c, lead_id, str(body.get("stage", "")), who, str(body.get("note", ""))[:500])
        return {"ok": True}

    # ── APPROVALS + Brea 3 ────────────────────────────────────────────────────────────────────────────────────
    @app.get("/api/approvals")
    def get_approvals(who: str = Depends(owner)):
        with conn() as c:
            return {"pending": approvals.pending(c),
                    "recent": c.execute("SELECT * FROM approvals WHERE status IN ('approved', 'rejected')"
                                        " ORDER BY decided_at DESC LIMIT 30").fetchall()}

    @app.post("/api/approvals/{approval_id}/decide")
    async def decide(approval_id: int, request: Request, who: str = Depends(owner)):
        body = await request.json()
        with conn() as c:
            row = approvals.decide(c, approval_id, str(body.get("decision", "")), "screen", who,
                                   note=body.get("note"), confirmation_text=body.get("confirmation_text"))
        await agent_link.pump(app)
        return {"ok": True, "status": row["status"]}

    @app.post("/brea/v1/decisions")
    async def brea_decision(request: Request):
        body = await request.body()
        with conn() as c:
            out = alerts.decision_from_brea(c, cfg, request.headers.get("factory-door-signature"), body)
        await agent_link.pump(app)
        return out

    @app.post("/brea/v1/item")
    async def brea_item(request: Request):
        """Brea 3 (Dee's own Brea) asks for ONE Review room item in full: signed with BREA3_TO_FACTORY_SECRET,
        read-only, only while ALERTS_TO_BREA and BREA_SEES_ALL are on (Dee, Dec 17)."""
        body = await request.body()
        with conn() as c:
            return brea_sight.item_for_brea3(c, cfg, request.headers.get("factory-door-signature"), body)

    # ── SUPPORT ───────────────────────────────────────────────────────────────────────────────────────────────
    @app.get("/api/support/businesses")
    def support_businesses(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "SUPPORT")
            return support.businesses(c)

    @app.get("/api/support/cases")
    def support_cases(business: str, who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "SUPPORT")
            return support.cases(c, business)

    @app.get("/api/support/playbook")
    def support_playbook(who: str = Depends(owner)):
        return support.playbook()

    @app.post("/api/support/cases")
    async def support_open(request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            return support.open_case(c, str(b.get("business", "")), str(b.get("platform", "")),
                                     str(b.get("reporter", "")), str(b.get("title", "")), who)

    @app.post("/api/support/cases/{case_id}/steps")
    async def support_step(case_id: int, request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            return support.add_step(c, case_id, str(b.get("business", "")), int(b.get("step") or 0),
                                    str(b.get("stage", "")), str(b.get("action", "")), str(b.get("result", "")), who)

    @app.post("/api/support/cases/{case_id}/close")
    async def support_close(case_id: int, request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            support.close(c, case_id, str(b.get("business", "")), str(b.get("proof", "")), who)
        return {"ok": True}

    # ── BENCHES + REVIEW ──────────────────────────────────────────────────────────────────────────────────────
    @app.get("/api/benches")
    def get_benches(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "BENCHES")
            return benches.board(c)

    @app.post("/api/jobs")
    async def new_job(request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            job = benches.create_job(c, str(b.get("lane", "")), str(b.get("title", "")), str(b.get("prompt", "")),
                                     str(b.get("expected_artifact", "")), "dee", who)
            warning = areas.busy_warning(c, job["lane"], job["id"])
        await agent_link.pump(app)
        return {"ok": True, "job": job["id"], "status": job["status"], "title": job["title"], "warning": warning}

    # ── WORK AREAS: lanes from the real folders, New project, Archive this project ────────────────────────────
    @app.get("/api/areas")
    def get_areas(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "BENCHES")
            return areas.listing(c)

    @app.post("/api/areas/new")
    async def new_project(request: Request, who: str = Depends(owner)):
        name = str((await request.json()).get("name", ""))
        with conn() as c:
            key, clean, safe = areas.check_new(c, name)
        try:
            reply = await app.state.agent.request({"t": "project_create", "name": safe})
        except (ConnectionError, asyncio.TimeoutError):
            raise HTTPException(503, "The Aurora agent is offline, so the folder can't be made right now.")
        if reply.get("error"):
            raise HTTPException(409, str(reply["error"])[:200])
        with conn() as c:
            return areas.add_project(c, key, clean, safe, who)

    @app.post("/api/areas/{key}/archive")
    def archive_project(key: str, who: str = Depends(owner)):
        with conn() as c:
            return areas.request_archive(c, key, who)

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: int, who: str = Depends(owner)):
        with conn() as c:
            job = c.execute("SELECT * FROM jobs WHERE id = %s", (job_id,)).fetchone()
            if not job:
                raise HTTPException(404, "No such job")
            job["changes"] = c.execute("SELECT at, text, actor FROM job_changes WHERE job_id = %s ORDER BY id",
                                       (job_id,)).fetchall()
            return job

    @app.get("/api/jobs/{job_id}/output")
    def job_output(job_id: int, after: int = 0, who: str = Depends(owner)):
        with conn() as c:
            return benches.output(c, job_id, after)

    @app.post("/api/jobs/{job_id}/control")
    async def job_control(job_id: int, request: Request, who: str = Depends(owner)):
        action = str((await request.json()).get("action", ""))
        with conn() as c:
            frame = benches.control(c, job_id, action, who)
        if frame:
            await app.state.agent.send(frame)
        await agent_link.pump(app)
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/changes")
    async def job_change(job_id: int, request: Request, who: str = Depends(owner)):
        text = str((await request.json()).get("text", ""))
        with conn() as c:
            switches.require(c, "BENCHES")
            return benches.add_change(c, job_id, text, who)

    @app.post("/api/jobs/{job_id}/review")
    async def job_review(job_id: int, request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            out = benches.review(c, job_id, str(b.get("decision", "")), str(b.get("note", "")), who)
        await agent_link.pump(app)
        return out

    # ── ARCHITECT ─────────────────────────────────────────────────────────────────────────────────────────────
    @app.get("/api/architect")
    def architect_state(who: str = Depends(owner)):
        with conn() as c:
            return {"on": switches.is_on(c, "ARCHITECT"), "cap_usd": architect.cap_usd(c),
                    "spent_usd": architect.spent_usd(c), "model": architect.MODEL}

    @app.post("/api/architect/cap")
    async def architect_cap(request: Request, who: str = Depends(owner)):
        usd = (await request.json()).get("usd", 0)
        with conn() as c:
            architect.set_cap(c, usd, who)
        return {"ok": True}

    @app.post("/api/architect/plan")
    async def architect_plan(request: Request, who: str = Depends(owner)):
        spec = str((await request.json()).get("spec", ""))

        def work():
            with conn() as c:
                return architect.plan(c, cfg, spec, who)
        return await run_in_threadpool(work)

    # ── BREA'S BUBBLE: a chat with the architect, as Brea (ARCHITECT off = a polite no, nothing stored) ─────────
    async def read_lane_file(root: str, path: str) -> str:
        """Brea's read-only lookup: one named text file through the file room (FILE_ROOM on, deny list, agent online)."""
        with conn() as c:
            switches.require(c, "FILE_ROOM")
            folder = _root(c, root)
        if not path or denylist.denied_path(path):
            raise HTTPException(403, "That one is never shown.")
        try:
            reply = await app.state.agent.request({"t": "file_get", "folder": folder, "path": path})
        except (ConnectionError, asyncio.TimeoutError):
            raise HTTPException(503, "The Aurora agent is offline.")
        if reply.get("error"):
            raise HTTPException(400, str(reply["error"])[:200])
        with conn() as c:
            activity.log(c, "brea", "file.read_by_brea", f"file:{root}/{path[:200]}")
        return base64.b64decode(reply.get("data") or b"").decode("utf-8", errors="replace")

    async def lane_raw(root: str, path: str, t: str) -> dict:
        """One file-room request for Brea (FILE_ROOM on, deny list, agent online), read-only."""
        with conn() as c:
            switches.require(c, "FILE_ROOM")
            folder = _root(c, root)
        if path and denylist.denied_path(path):
            raise HTTPException(403, "That one is never shown.")
        try:
            reply = await app.state.agent.request({"t": t, "folder": folder, "path": path})
        except (ConnectionError, asyncio.TimeoutError):
            raise HTTPException(503, "The Aurora agent is offline.")
        if reply.get("error"):
            raise HTTPException(400, str(reply["error"])[:200])
        return reply

    async def lane_list(root: str, path: str) -> list:
        return agent_link.clean_listing((await lane_raw(root, path, "files_list")).get("entries"))

    async def lane_bytes(root: str, path: str) -> bytes:
        data = base64.b64decode((await lane_raw(root, path, "file_get")).get("data") or b"")
        with conn() as c:
            activity.log(c, "brea", "file.read_by_brea", f"file:{root}/{path[:200]}")
        return data

    async def rebuild_knowledge(reason: str) -> bool:
        """What Brea already knows: the empire's own files through the file room, then built by code ($0)."""
        from app import brea_knows
        with conn() as c:
            if not switches.is_on(c, "BREA_SEES_ALL"):
                return False
        files, missing = {}, []
        for key, (root, path) in brea_knows.FILES.items():
            try:
                files[key] = await read_lane_file(root, path)
            except Exception:
                missing.append(f"{root}/{path}")

        def work():
            with conn() as c:
                brea_knows.save(c, brea_knows.build(c, files, missing), reason, sorted(files))
                activity.log(c, "factory", "brea.knowledge_rebuilt", "brea", reason=reason, missing=len(missing))
        await run_in_threadpool(work)
        return True
    app.state.rebuild_knowledge = rebuild_knowledge

    @app.get("/api/switches/{key}/explain")
    def switch_explain(key: str, who: str = Depends(owner)):
        """Plain English for one switch: what turning it on does, what it needs, safe now? (BREA_SEES_ALL)."""
        from app import brea_explain
        with conn() as c:
            if not switches.is_on(c, "BREA_SEES_ALL"):
                return {"on": False, "text": ""}
            return {"on": True, "text": brea_explain.switch(c, key)}

    @app.get("/api/brea/knows")
    def brea_knows_view(who: str = Depends(owner)):
        from app import brea_knows
        with conn() as c:
            return {"on": switches.is_on(c, "BREA_SEES_ALL"), "knows": brea_knows.current(c)}

    @app.post("/api/brea/knows/refresh")
    async def brea_knows_refresh(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "BREA_SEES_ALL")
        await rebuild_knowledge("Dee asked")
        return {"ok": True}

    @app.post("/api/brea/chat")
    async def brea_chat(request: Request, who: str = Depends(owner)):
        b = await request.json()
        loop = asyncio.get_running_loop()

        def read_file(root, path):
            return asyncio.run_coroutine_threadsafe(read_lane_file(root, path), loop).result(30)

        def list_dir(root, path):
            return asyncio.run_coroutine_threadsafe(lane_list(root, path), loop).result(30)

        def raw(root, path):
            return asyncio.run_coroutine_threadsafe(lane_bytes(root, path), loop).result(60)

        def work():
            with conn() as c:
                item, screen = b.get("item"), b.get("screen")
                return brea.chat(c, cfg, str(b.get("message", "")), b.get("history") or [], who,
                                 deep=bool(b.get("deep")), read_file=read_file, voice=bool(b.get("voice")),
                                 item=int(item) if str(item or "").isdigit() else None,
                                 screen=screen if isinstance(screen, dict) else None,
                                 io={"list": list_dir, "bytes": raw})
        return await run_in_threadpool(work)

    @app.get("/api/brea/gaps")
    def brea_gaps(who: str = Depends(owner)):
        """Brea's gaps: what she was asked about but couldn't reach, and why (BREA_SEES_ALL). Dee only."""
        from app import brea_sight
        with conn() as c:
            return {"on": brea_sight.on(c), "gaps": brea_sight.gaps(c)}

    @app.get("/api/brea/spend")
    def brea_spend(who: str = Depends(owner)):
        with conn() as c:
            return {"brain_on": switches.is_on(c, "ARCHITECT"), "voice_on": switches.is_on(c, "BREA_VOICE"),
                    "cap_usd": architect.cap_usd(c), "support_reserve_usd": architect.reserve_usd(c),
                    "talk_limit_usd": architect.talk_limit_usd(c), "spent_usd": round(architect.spent_usd(c), 4),
                    "by_kind": architect.by_kind(c), "everyday_model": brea.EVERYDAY, "deep_model": brea.DEEP}

    @app.post("/api/brea/speak")
    async def brea_speak(request: Request, who: str = Depends(owner)):
        text = str((await request.json()).get("text", ""))

        def work():
            with conn() as c:
                return voice.speak(c, text)
        audio = await run_in_threadpool(work)
        return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})

    @app.websocket("/api/brea/listen")
    async def brea_listen(ws: WebSocket):
        """Push-to-talk. Owner session cookie + same-origin page only; BREA_VOICE + ARCHITECT on; under the cap."""
        origin, host = ws.headers.get("origin", ""), ws.headers.get("host", "")
        if auth.owner_of(ws) is None or not origin or origin.split("://", 1)[-1] != host:
            await ws.close(code=4401)
            return
        await ws.accept()
        try:
            with conn() as c:
                voice.gate(c)
            key = voice.keys()["deepgram"]
            if not key:
                raise voice.VoiceError(503, "not_set_up")
        except voice.VoiceError as e:
            await ws.send_json({"type": "error", "kind": e.kind, "message": e.message})
            await ws.close()
            return
        out = await voice.listen(ws, app.state.voice_connector(key))
        with conn() as c:
            voice.record_listen(c, out["seconds"], out["outcome"])
        with contextlib.suppress(Exception):
            await ws.close()

    # ── THE IDEA PAD (free, no AI; behind STATUS_BOARD with the board and the free pings) ─────────────────────
    @app.get("/api/ideas")
    def get_ideas(q: str = "", who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
            return ideas.search(c, q)

    @app.post("/api/ideas")
    async def add_idea(request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
            return ideas.add(c, str(b.get("text", "")), str(b.get("source", "typed")), who)

    @app.post("/api/ideas/{idea_id}/handed")
    def idea_handed(idea_id: int, who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
            return ideas.handed(c, idea_id, who)

    # ── STATUS BOARD, COMMAND ROOM, CALENDAR (free, no AI; switch STATUS_BOARD) ─────────────────────────────────
    @app.get("/api/board")
    def get_board(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
            return {**board.board(c), "agent_online": app.state.agent.online(), "summary": board.summary(c, cfg.public_url)}

    @app.post("/api/board/refresh")
    async def board_refresh(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
        if not await app.state.agent.send({"t": "board_refresh"}):
            raise HTTPException(503, "The Aurora agent is offline, so the board can't be read right now.")
        return {"ok": True, "message": "Asked the Aurora to read every lane now. It takes a few seconds."}

    @app.get("/api/command")
    def get_command(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
            return {**board.command(c), "nudges": board.recent_nudges(c)}

    @app.get("/api/calendar")
    def get_calendar(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
            return {"today": board.today_toronto().isoformat(), "items": board.items(c)}

    @app.post("/api/calendar/{iid}")
    async def calendar_change(iid: str, request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            switches.require(c, "STATUS_BOARD")
            return board.change(c, iid, who, new_date=b.get("date"), done=bool(b.get("done")))

    # ── SUPPORT FROM ANYWHERE (customers; never Dee's session) ─────────────────────────────────────────────────
    def support_who(request: Request, write: bool = False) -> dict:
        s = support_chat.who(cfg, request.cookies.get(support_chat.COOKIE))
        if not s:
            raise HTTPException(401, "Please sign in to support.")
        if write and request.headers.get("x-support") != "1":
            raise HTTPException(403, "Missing the support header.")
        return s

    def support_cookie(resp, business, name, app_):
        resp.set_cookie(support_chat.COOKIE, support_chat.session_cookie(cfg, business, name, app_),
                        max_age=support_chat.MAX_AGE, httponly=True, secure=cfg.secure_cookies, samesite="lax", path="/support")
        return resp

    @app.get("/support/")
    def support_page():
        return FileResponse(STATIC / "support.html", headers={"Cache-Control": "no-cache"})

    @app.get("/support/start")
    def support_start(request: Request, business: str = "", name: str = "", t: str = "", sig: str = ""):
        app_ = request.query_params.get("app", "")
        with conn() as c:
            switches.require(c, "SUPPORT_CHAT")
            support_chat.link_check(cfg, app_, business, name, t, sig)
            activity.log(c, "support", "support.signed_in", f"business:{business[:120]}", way="app button")
        return support_cookie(RedirectResponse("/support/", status_code=302), business[:120], name, app_)

    @app.post("/support/api/code")
    async def support_code(request: Request):
        who_ = request.client.host if request.client else "?"
        if not TRIES.allowed("support:" + who_):
            raise HTTPException(429, "Too many tries. Wait 15 minutes.")
        contact = str((await request.json()).get("contact", ""))
        TRIES.failed("support:" + who_)                 # every code asked for counts towards the limit
        with conn() as c:
            return support_chat.send_code(c, contact)

    @app.post("/support/api/verify")
    async def support_verify(request: Request):
        b = await request.json()
        with conn() as c:
            row = support_chat.check_code(c, str(b.get("contact", "")), str(b.get("code", "")))
        return support_cookie(JSONResponse({"ok": True, "business": row["business"]}), row["business"],
                              row["owner_name"], row["app"])

    @app.get("/support/api/me")
    def support_me(request: Request):
        s = support_who(request)
        with conn() as c:
            return {"business": s["b"], "name": s["n"], "messages": support_chat.history(c, s["b"])}

    @app.post("/support/api/chat")
    async def support_talk(request: Request):
        s = support_who(request, write=True)
        msg = str((await request.json()).get("message", ""))

        def work():
            with conn() as c:
                return support_chat.chat(c, cfg, s, msg)
        return await run_in_threadpool(work)

    @app.post("/support/v1/watchdog")
    async def watchdog_in(request: Request):
        body = await request.body()
        with conn() as c:
            return watchdog.receive(c, cfg.support_secrets, request.headers.get("factory-support-signature"), body)

    @app.post("/support/v1/email")
    async def support_email_in(request: Request):
        body = await request.body()
        with conn() as c:
            return support_chat.email_in(c, cfg, request.headers.get("factory-support-signature"), body)

    # Dee's side (Service bay): contacts on file, the help library, problems
    @app.get("/api/support/contacts")
    def support_contacts(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "SUPPORT")
            return c.execute("SELECT * FROM support_contacts ORDER BY business").fetchall()

    @app.post("/api/support/contacts")
    async def support_contact_save(request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            switches.require(c, "SUPPORT")
            if str(b.get("app")) not in watchdog.APPS or not str(b.get("business", "")).strip():
                raise HTTPException(400, "Business and app are needed.")
            c.execute("INSERT INTO support_contacts (business, app, owner_name, email, phone) VALUES (%s,%s,%s,%s,%s)"
                      " ON CONFLICT (business) DO UPDATE SET app = excluded.app, owner_name = excluded.owner_name,"
                      " email = excluded.email, phone = excluded.phone",
                      tuple(str(b.get(k, "")).strip()[:200] for k in ("business", "app", "owner_name", "email", "phone")))
            activity.log(c, who, "support.contact_saved", f"business:{str(b.get('business'))[:120]}")
        return {"ok": True}

    @app.post("/api/help")
    async def help_save(request: Request, who: str = Depends(owner)):
        b = await request.json()
        with conn() as c:
            switches.require(c, "SUPPORT")
            return support_chat.add_article(c, str(b.get("app", "")), str(b.get("title", "")), str(b.get("body", "")),
                                            str(b.get("source", "")), who)

    @app.get("/api/problems")
    def problems_list(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "SUPPORT")
            rows = c.execute("SELECT * FROM problems ORDER BY status, last_seen DESC LIMIT 100").fetchall()
            for r in rows:
                r["businesses"] = watchdog.businesses_hit(c, r["id"])
            return rows

    @app.post("/api/problems/{pid}/fixed")
    async def problem_fixed(pid: int, request: Request, who: str = Depends(owner)):
        v = str((await request.json()).get("version", "")).strip()
        if not v:
            raise HTTPException(400, "Which version has the fix?")
        with conn() as c:
            return watchdog.mark_fixed(c, pid, v, who)

    @app.get("/api/support/messages")
    def support_messages(business: str, who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "SUPPORT")
            return support_chat.history(c, business, 200)

    # ── THE DESIGN ROOM (shows only; DESIGN_ROOM + FILE_ROOM) ─────────────────────────────────────────────────
    @app.get("/api/design")
    async def design_shelf(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "DESIGN_ROOM")
            if not switches.is_on(c, "FILE_ROOM"):
                return {"specs": [], "designs": [], "note": "The file room's switch (FILE_ROOM) is off, so nothing can be "
                                                            "read yet. Turn it on to fill the table and the screens."}
            lanes = [l for l in areas.listing(c) if l.get("present", True)]
        specs, designs = [], []
        for l in lanes:
            got = {}
            for path in ("", "specs"):
                try:
                    reply = await app.state.agent.request({"t": "files_list", "folder": l["folder"], "path": path}, 8.0)
                except (ConnectionError, asyncio.TimeoutError):
                    return {"specs": specs, "designs": designs, "note": "The Aurora agent is offline."}
                got[path] = agent_link.clean_listing(reply.get("entries")) if not reply.get("error") else []
            s_, d_ = design_room.pick(l, got[""], got["specs"])
            specs += s_
            designs += d_
        return {"specs": specs, "designs": designs, "note": ""}

    # ── ONE REVIEW ROOM INBOX + links to one exact item ───────────────────────────────────────────────────────
    @app.get("/api/review")
    def review_inbox(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "REVIEW")
            return {"items": inbox.items(c), "recent": inbox.recent(c)}

    @app.get("/r/{ref}")
    def review_link(ref: str):
        if not (len(ref) > 1 and ref[0] in "aj" and ref[1:].isdigit()):
            raise HTTPException(404, "No such item.")
        return RedirectResponse(f"/static/index.html#review/{ref}", status_code=302)

    # ── SIGNED LANE DOORS (each born OFF) ─────────────────────────────────────────────────────────────────────
    @app.post("/doors/v1/{lane}/items")
    async def door_in(lane: str, request: Request):
        body = await request.body()
        with conn() as c:
            return doors.receive(c, cfg, lane, request.headers.get("factory-door-signature"), body)

    # ── FILE ROOM (read-only, through the agent) ──────────────────────────────────────────────────────────────
    def _root(c, root: str) -> str:
        if root == "EMPIRE_COMMAND":
            return "EMPIRE_COMMAND"
        ln = c.execute("SELECT folder FROM lanes WHERE key = %s AND kind = 'lane'", (root,)).fetchone()
        if not ln:
            raise HTTPException(404, "That folder isn't on the allow-list.")
        return ln["folder"]

    @app.get("/api/files")
    async def files_list(root: str, path: str = "", who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "FILE_ROOM")
            folder = _root(c, root)
        if path and denylist.denied_path(path):
            raise HTTPException(403, "That one is never shown.")
        try:
            reply = await app.state.agent.request({"t": "files_list", "folder": folder, "path": path})
        except (ConnectionError, asyncio.TimeoutError):
            raise HTTPException(503, "The Aurora agent is offline.")
        if reply.get("error"):
            raise HTTPException(400, str(reply["error"])[:200])
        return {"root": root, "path": path, "entries": agent_link.clean_listing(reply.get("entries"))}

    @app.get("/api/files/get")
    async def files_get(root: str, path: str, who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "FILE_ROOM")
            folder = _root(c, root)
        if not path or denylist.denied_path(path):
            raise HTTPException(403, "That one is never shown.")
        try:
            reply = await app.state.agent.request({"t": "file_get", "folder": folder, "path": path})
        except (ConnectionError, asyncio.TimeoutError):
            raise HTTPException(503, "The Aurora agent is offline.")
        if reply.get("error"):
            raise HTTPException(400, str(reply["error"])[:200])
        data = str(reply.get("data") or "")
        if len(data) > FILE_MAX * 4 // 3 + 8:
            raise HTTPException(413, "Too big to send.")
        with conn() as c:
            activity.log(c, who, "file.opened", f"file:{root}/{path[:200]}")
        return {"name": path.split("/")[-1], "data": data, "size": len(base64.b64decode(data or b""))}

    # ── LAUNCHERS ─────────────────────────────────────────────────────────────────────────────────────────────
    @app.get("/api/launchers")
    def get_launchers(who: str = Depends(owner)):
        with conn() as c:
            runs = c.execute("SELECT * FROM launcher_runs ORDER BY id DESC LIMIT 30").fetchall()
            return {"on": switches.is_on(c, "LAUNCHERS"), "launchers": launchers.listing(), "runs": runs,
                    "fingerprints": launchers.pin_status(c)}

    @app.post("/api/launchers/pins")
    def approve_pins(who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "LAUNCHERS")
            return launchers.request_new_pins(c, who)

    @app.get("/api/briefing")
    def briefing(who: str = Depends(owner)):
        with conn() as c:
            return {"on": switches.is_on(c, "ALERTS_TO_BREA"), "summary": alerts.daily_summary(c),
                    "utc_hour": alerts.summary_hour(c)}

    @app.post("/api/launchers/run")
    async def run_launcher(request: Request, who: str = Depends(owner)):
        file = str((await request.json()).get("file", ""))
        with conn() as c:
            return launchers.request_run(c, file, who)

    # ── VAULT (ciphertext only) ───────────────────────────────────────────────────────────────────────────────
    # ── KEYS AND CONNECTIONS (KEYS_ROOM): paste once, sealed, then only "connected"; changes need Dee's PIN ──
    @app.get("/api/keys")
    def keys_list(who: str = Depends(owner)):
        with conn() as c:
            return keys_room.status(c)

    @app.post("/api/keys/pin")
    async def keys_pin(request: Request, who: str = Depends(owner)):
        pin = str((await request.json()).get("pin") or "")
        with conn() as c:
            keys_room.set_pin(c, pin)
        return {"ok": True}

    async def _keys_change(request, fn):
        b = await request.json()
        try:
            with conn() as c:
                fn(c, b)
        except keys_room.KeysError as e:
            if e.wrong_pin:
                with conn() as c:
                    keys_room.note_wrong_pin(c)
            raise
        return {"ok": True}

    @app.post("/api/keys/{name}")
    async def keys_put(name: str, request: Request, who: str = Depends(owner)):
        return await _keys_change(request, lambda c, b: keys_room.put(c, name, b.get("value"), str(b.get("pin") or ""), who))

    @app.post("/api/keys/{name}/remove")
    async def keys_remove(name: str, request: Request, who: str = Depends(owner)):
        return await _keys_change(request, lambda c, b: keys_room.remove(c, name, str(b.get("pin") or "")))

    @app.get("/api/vault")
    def get_vault(who: str = Depends(owner)):
        with conn() as c:
            return vault.items(c)

    @app.post("/api/vault")
    async def add_vault(request: Request, who: str = Depends(owner)):
        env = (await request.json()).get("envelope")
        with conn() as c:
            return {"id": vault.save(c, env, who)}

    @app.put("/api/vault/{item_id}")
    async def put_vault(item_id: int, request: Request, who: str = Depends(owner)):
        env = (await request.json()).get("envelope")
        with conn() as c:
            return {"id": vault.save(c, env, who, item_id)}

    @app.delete("/api/vault/{item_id}")
    def del_vault(item_id: int, who: str = Depends(owner)):
        with conn() as c:
            vault.delete(c, item_id, who)
        return {"ok": True}

    # ── AURORA STATUS, NIGHT SHIFT, PROJECTS, MARKETING ───────────────────────────────────────────────────────
    @app.get("/api/aurora")
    def aurora(who: str = Depends(owner)):
        with conn() as c:
            row = c.execute("SELECT at, data FROM aurora_status WHERE id = 1").fetchone()
        return {"online": app.state.agent.online(), "status": row}

    @app.get("/api/night")
    def night(who: str = Depends(owner)):
        with conn() as c:
            row = c.execute("SELECT at, data FROM aurora_status WHERE id = 1").fetchone()
            sw = switches.all_states(c)
        n = ((row or {}).get("data") or {}).get("night") or {}
        return {"backup_on": sw["NIGHT_BACKUP"]["on"], "cleanup_on": sw["NIGHT_CLEANUP"]["on"],
                "backup_report": n.get("backup") if sw["NIGHT_BACKUP"]["on"] else None,   # the avatar lane's backup
                "summary": n.get("summary"), "cleanup_report": n.get("cleanup") if sw["NIGHT_CLEANUP"]["on"] else None,
                "watch": n.get("watch")}

    @app.get("/api/projects")
    def projects(who: str = Depends(owner)):
        with conn() as c:
            return c.execute("SELECT key, name, kind, state, goal, progress_live, progress_built, unlocked FROM lanes"
                             " WHERE state <> 'archived' AND (present OR key = 'FACTORY_SCRAP') ORDER BY progress_built DESC, name"
                             ).fetchall()

    @app.post("/api/projects/{key}")
    async def set_project(key: str, request: Request, who: str = Depends(owner)):
        b = await request.json()
        live = max(0, min(100, int(b.get("progress_live", 0))))
        built = max(live, min(100, int(b.get("progress_built", 0))))
        with conn() as c:
            n = c.execute("UPDATE lanes SET goal = %s, progress_live = %s, progress_built = %s WHERE key = %s",
                          (str(b.get("goal", ""))[:300], live, built, key)).rowcount
            if not n:
                raise HTTPException(404, "No such lane")
            activity.log(c, who, "project.updated", "lane:" + key, live=live, built=built)
        return {"ok": True}

    # ── MARKETING WING (Dee, 2026-12-05): MARKETING off = nothing; MARKETING_BUFFER off = nothing leaves ─────────
    def mkt_refusal_logged(who, about, fn):
        """A refusal rolls its transaction back, so it is written to the log in its own transaction."""
        try:
            with conn() as c:
                return fn(c)
        except approvals.Refused as e:
            with conn() as c:
                activity.log(c, who, "marketing.refused", about, why=e.message[:300])
            raise

    @app.get("/api/marketing")
    def marketing_overview(who: str = Depends(owner)):
        with conn() as c:
            return marketing.overview(c)

    @app.post("/api/marketing/week")
    def marketing_draft(who: str = Depends(owner)):
        """With ARCHITECT on, Brea writes the week (Stage 3); with it off, the fixed week (no AI, $0)."""
        with conn() as c:
            brain = switches.is_on(c, "ARCHITECT")
        if brain:
            return mkt_refusal_logged(who, "marketing:week", lambda c: marketing_brea.write_week(c, cfg, who))
        with conn() as c:
            return marketing.draft_week(c, cfg, who)

    @app.get("/m/{sha}")
    def public_media(sha: str, e: str = "", s: str = ""):
        """Short-lived signed link to ONE approved file, for Buffer to fetch. Nothing else is ever served here."""
        if not buffer.link_ok(cfg, sha, e, s):
            raise HTTPException(404, "Not found.")
        with conn() as c:
            path = marketing.media_path(c, sha)
        if not path:
            raise HTTPException(404, "Not found.")
        return FileResponse(path, headers={"Cache-Control": "private, max-age=600"})

    @app.post("/api/marketing/live/{key}")
    async def marketing_tick(key: str, request: Request, who: str = Depends(owner)):
        on = bool((await request.json()).get("ticked"))
        with conn() as c:
            marketing.tick(c, key, on, who)
        return {"ok": True}

    @app.post("/api/marketing/posts/{post_id}/shown")
    async def marketing_shown(post_id: int, request: Request, who: str = Depends(owner)):
        v = int((await request.json()).get("version") or 0)
        with conn() as c:
            return marketing.mark_shown(c, post_id, v)

    @app.post("/api/marketing/posts/{post_id}/decide")
    async def marketing_decide(post_id: int, request: Request, who: str = Depends(owner)):
        b = await request.json()
        out = mkt_refusal_logged(who, f"post:{post_id}", lambda c: marketing.decide(
            c, post_id, int(b.get("version") or 0), str(b.get("fingerprint") or ""), str(b.get("decision") or ""),
            who, "screen", str(b.get("note") or "")))
        if out.get("status") == "changes_asked":          # Brea's own posts: she rewrites from Dee's note
            with conn() as c:
                ours = c.execute("SELECT b.written_by FROM mkt_posts p JOIN mkt_batches b ON b.id = p.batch_id"
                                 " WHERE p.id = %s", (post_id,)).fetchone()
                brain = switches.is_on(c, "ARCHITECT")
            if ours and ours["written_by"] == "brea" and brain:
                try:
                    out.update(mkt_refusal_logged("brea", f"post:{post_id}", lambda c: marketing_brea.rewrite(
                        c, cfg, post_id, str(b.get("note") or ""), who)), status="ready")
                except approvals.Refused as e:
                    out["rewrite_problem"] = e.message
        return out

    @app.post("/api/marketing/batches/{batch_id}/approve-all")
    async def marketing_approve_all(batch_id: int, request: Request, who: str = Depends(owner)):
        items = (await request.json()).get("items") or []
        return mkt_refusal_logged(who, f"batch:{batch_id}", lambda c: marketing.approve_all(c, batch_id, items, who))

    @app.get("/api/marketing/media/{sha}")
    def marketing_media(sha: str, who: str = Depends(owner)):
        with conn() as c:
            switches.require(c, "MARKETING")
            path = marketing.media_path(c, sha)
        if not path:
            raise HTTPException(404, "Not found, or the file changed.")
        return FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})

    @app.post("/brea/v1/marketing/decisions")
    async def brea_marketing_decision(request: Request):
        """Brea passes on Dee's Skip or Send changes. Approve from Brea is always refused (Dee taps in the preview)."""
        body = await request.body()
        with conn() as c:
            switches.require(c, "ALERTS_TO_BREA")
            switches.require(c, "MARKETING")
        signing.check(request.headers.get("factory-door-signature"), body, cfg.brea3_to_factory_secret)
        try:
            ev = json.loads(body)
            assert isinstance(ev, dict) and str(ev.get("id") or "").strip()
        except (ValueError, AssertionError):
            raise HTTPException(400, "id is required")

        def go(c):
            fresh = c.execute("INSERT INTO seen_events (source, event_id) VALUES ('brea3-marketing', %s)"
                              " ON CONFLICT DO NOTHING RETURNING event_id", (str(ev["id"])[:120],)).fetchone()
            if not fresh:
                return {"saved": True, "duplicate": True}
            out = marketing.decide(c, int(ev.get("post_id") or 0), int(ev.get("post_version") or 0),
                                   str(ev.get("fingerprint") or ""), str(ev.get("decision") or ""), "brea3", "brea",
                                   str(ev.get("note") or ""))
            return {"saved": True, **out}
        return mkt_refusal_logged("brea3", f"post:{ev.get('post_id')}", go)

    # ── the agent's link ──────────────────────────────────────────────────────────────────────────────────────
    @app.websocket("/agent")
    async def agent_ws(ws: WebSocket):
        await agent_link.handle(app, ws)

    return app


def _daily(app):
    with app.state.db.connection() as conn:
        alerts.maybe_send_daily(conn)
    with app.state.db.connection() as conn:
        due = marketing_brea.due_this_week(conn)
    if due:                                             # Tuesdays: Brea writes next week (MARKETING + ARCHITECT on)
        try:
            with app.state.db.connection() as conn:
                marketing_brea.write_week(conn, app.state.cfg, "brea")
        except approvals.Refused as e:
            with app.state.db.connection() as conn:
                activity.log(conn, "brea", "marketing.week_not_written", "marketing", why=e.message[:300])
    buffer.send_due(app.state.db, app.state.cfg)        # MARKETING_BUFFER off = nothing
    with app.state.db.connection() as conn:
        board.make_nudges(conn)                         # free: STATUS_BOARD off = nothing
        board.maybe_send(conn, app.state.cfg.public_url)   # needs STATUS_BOARD + ALERTS_TO_BREA
    with app.state.db.connection() as conn:
        notify.fallback(conn, app.state.cfg.public_url)     # FALLBACK_ALERTS off = nothing


async def maybe_rebuild_knowledge(app) -> str | None:
    from app import brea_knows
    with app.state.db.connection() as conn:
        why = brea_knows.due(conn)
    if why and getattr(app.state, "rebuild_knowledge", None):
        await app.state.rebuild_knowledge(why)
    return why


def check_agent_down(app, now: float | None = None) -> bool:
    """URGENT once per outage: the agent was online, then nothing for AGENT_DOWN_MIN minutes."""
    import time
    from datetime import datetime, timezone
    link, now = app.state.agent, now or time.monotonic()
    if link.online() or not link.ever_online:
        link.down_since, link.down_alerted = None, False
        return False
    if link.down_since is None:
        link.down_since = (now, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M"))
        return False
    mins = (now - link.down_since[0]) / 60
    if mins >= alerts.AGENT_DOWN_MIN and not link.down_alerted:
        with app.state.db.connection() as conn:
            alerts.agent_down(conn, link.down_since[1], int(mins))
        link.down_alerted = True
        return True
    return False


async def _alert_loop(app):
    n = 0
    while True:
        await asyncio.sleep(10)
        n += 1
        try:
            await run_in_threadpool(_daily, app)
            await run_in_threadpool(check_agent_down, app)
        except Exception as e:
            log.warning("briefing/urgent check: %s", type(e).__name__)
        if n % 6 == 0:                                  # once a minute: is "what Brea already knows" due? (BREA_SEES_ALL)
            try:
                await maybe_rebuild_knowledge(app)
            except Exception as e:
                log.warning("brea knowledge: %s", type(e).__name__)
        await run_in_threadpool(alerts.send_pending, app.state.db, app.state.cfg)


async def _pump_loop(app):
    while True:
        await asyncio.sleep(3)
        try:
            await agent_link.pump(app)
        except Exception as e:
            log.warning("pump: %s", type(e).__name__)
        await run_in_threadpool(doors.send_pending, app.state.db, app.state.cfg)

