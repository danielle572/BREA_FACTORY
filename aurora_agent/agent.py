"""Aurora agent: the Aurora's one link OUT to the Factory Switchboard. Pattern copied from
C:\\BREA_UNREAL\\BreaControl\\brea_host.py (read-only): hello frame first, a status loop, reconnect backoff with jitter
(4401 key refused -> long wait, 4409 replaced by a newer agent), a HOST_OFF stop file, never logging message
contents or the key. No inbound ports, no ngrok.

  Run:        .venv\\Scripts\\pythonw.exe -I agent.py            (Dee starts it; nothing registers it)
  One-time:   .venv\\Scripts\\python.exe  -I agent.py --make-key  (Dee runs it; prints ONLY the SHA-256)
  Stop:       make a file named HOST_OFF in the control folder"""
import argparse
import asyncio
import ctypes
import hashlib
import json
import logging
import os
import random
import secrets
import subprocess
import sys
import time
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))   # -I leaves this folder off sys.path

import avatar           # noqa: E402
import board            # noqa: E402
import checklist_drafts # noqa: E402
import collect          # noqa: E402
import media_upload     # noqa: E402
import projects         # noqa: E402
import rooms            # noqa: E402
from bench_runner import BenchRunner   # noqa: E402

VERSION = "1.0"
HERE = Path(__file__).resolve().parent
MAX_FRAME = 4 * 1024 * 1024
DEFAULTS = {
    "switchboard_url": "",                  # wss://<switchboard>/agent
    "key_file": "agent.key",
    "control_dir": str(HERE),
    "desktop": str(Path.home() / "Desktop"),
    "claude_cmd": str(Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd"),
    "claude_home": str(Path.home() / ".claude"),
    "permission_floor": "permission_floor/settings.json",
    "launcher_dir": str(Path.home() / "Desktop" / "BREA_LAUNCHER"),
    "launchers": ["restart_brea3.bat"],
    "night_shift_dir": str(HERE.parent / "night_shift"),
    "avatar_config_ps1": r"C:\BREA_UNREAL\BreaControl\brea_config.ps1",
    "avatar_control_dir": r"C:\BREA_UNREAL\BreaControl",
    "powershell": "powershell.exe",
    "status_every_s": 5,
    "retry_first_s": 2, "retry_max_s": 60, "refused_wait_s": 300, "replaced_wait_s": 60,
    "bench_timeout_s": 3600,
    "lanes": {"FACTORY_SCRAP": {"folder": "FACTORY_SCRAP", "unlocked": True}},
    "file_roots": ["FACTORY_SCRAP", "EMPIRE_COMMAND"],
    "media_roots": list(media_upload.DEFAULT_ROOTS),   # Stage B: the only folders whole pinned videos may leave from
}
log = logging.getLogger("aurora_agent")


def load_config(path) -> dict:
    p = Path(path)
    cfg = {**DEFAULTS, **(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})}
    return cfg


def control(cfg, name) -> Path:
    return Path(cfg["control_dir"]) / name


def check_url(cfg) -> str | None:
    u = urlsplit(cfg.get("switchboard_url") or "")
    if u.scheme == "wss" and u.hostname:
        return None
    if u.scheme == "ws" and u.hostname == "127.0.0.1":              # local tests only
        return None
    return "switchboard_url must be wss://<switchboard>/agent - staying off"


def read_key(cfg) -> str:
    try:
        k = control(cfg, cfg["key_file"]).read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return ""
    return k if len(k) >= 40 else ""


def make_key(cfg, replace=False) -> int:
    """One-time: makes the key file (only this Windows user and SYSTEM can open it) and prints ONLY its SHA-256."""
    path = control(cfg, cfg["key_file"])
    if path.exists() and not replace:
        print(f"A key already exists at {path}. Nothing changed.")
        return 1
    key = secrets.token_urlsafe(32)
    tmp = path.with_name(path.name + ".new")
    with open(tmp, "x", encoding="ascii") as f:
        f.write(key)
    if os.name == "nt":
        subprocess.run(["icacls", str(tmp), "/inheritance:r", "/grant:r", f"{os.environ['USERNAME']}:F", "*S-1-5-18:F"],
                       check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    os.replace(tmp, path)
    digest = hashlib.sha256(key.encode("ascii")).hexdigest()
    del key
    print(f"Key made at {path} (not shown).")
    print("Railway variable AGENT_KEY_SHA256 for the switchboard =")
    print(digest)
    return 0


class Agent:
    def __init__(self, cfg_loader):
        self.load = cfg_loader
        self.cfg = cfg_loader()
        self.ws = None
        self.stop = asyncio.Event()
        self.send_lock = asyncio.Lock()
        self.backlog: deque = deque(maxlen=2000)        # bench events kept while the link is down
        self.runner = BenchRunner(self.cfg, self.emit)
        self.switches: dict = {}
        self.board_due = 0.0                            # STATUS_BOARD: read the lanes every 15 min, or on Refresh
        self.media_task = None                          # Stage B: one whole pinned video upload at a time
        self.drafts_due = 0.0                           # Stage C: checklist drafts to the Review room (REVIEW on)

    async def emit(self, frame: dict) -> None:
        if not await self.send(frame) and frame.get("t") == "bench":
            self.backlog.append(frame)

    async def send(self, frame: dict) -> bool:
        ws = self.ws
        text = json.dumps(frame, separators=(",", ":"), default=str)
        if ws is None or len(text) > MAX_FRAME:
            return False
        async with self.send_lock:
            try:
                await ws.send(text)
                return True
            except Exception:
                return False

    def idle_reason(self) -> str | None:
        if control(self.cfg, "HOST_OFF").exists():
            return "HOST_OFF is there - staying off"
        why = check_url(self.cfg)
        if why:
            return why
        if not read_key(self.cfg):
            return "no key yet (run --make-key) - staying off"
        return None

    async def run(self) -> None:
        delay, last_note = None, None
        while not self.stop.is_set():
            self.cfg = self.load()
            self.runner.cfg = self.cfg
            why = self.idle_reason()
            if why:
                if why != last_note:
                    log.info(why)
                    last_note = why
                await asyncio.sleep(5)
                continue
            last_note = None
            try:
                code, up_s = await self.link()
            except Exception as e:
                log.info("link: unexpected error (%s)", type(e).__name__)
                code, up_s = None, 0
            c = self.cfg
            if code == 4401:
                wait = c["refused_wait_s"]
                log.info("switchboard refused the key (4401) - trying again in %d s", wait)
            elif code == 4409:
                wait = c["replaced_wait_s"]
                log.info("replaced by a newer agent (4409) - trying again in %d s", wait)
            else:
                delay = c["retry_first_s"] if delay is None or up_s > 60 else min(delay * 2, c["retry_max_s"])
                wait = delay * random.uniform(0.8, 1.2)
            await asyncio.sleep(wait)

    async def link(self):
        from websockets.asyncio.client import connect
        from websockets.exceptions import InvalidStatus
        headers = {"Authorization": "Bearer " + read_key(self.cfg), "X-Factory-Agent": "aurora"}
        try:
            ws = await asyncio.wait_for(connect(self.cfg["switchboard_url"], additional_headers=headers,
                                                ping_interval=20, max_size=MAX_FRAME, open_timeout=15), 20)
        except InvalidStatus as e:
            log.info("link: refused at connect (HTTP %s)", e.response.status_code)
            return (4401 if e.response.status_code in (401, 403) else None), 0
        except (OSError, asyncio.TimeoutError) as e:
            log.info("link: could not connect (%s)", type(e).__name__)
            return None, 0
        self.ws, t0 = ws, time.monotonic()
        self.drafts_due = 0.0                           # each new link sends the drafts once (REVIEW on)
        log.info("link: connected")
        ticker = None
        try:
            await self.send({"t": "hello", "v": 1, "agent": "aurora", "version": VERSION,
                             "benches_running": self.runner.running()})
            while self.backlog:
                if not await self.send(self.backlog[0]):
                    break
                self.backlog.popleft()
            ticker = asyncio.create_task(self.status_loop(ws))
            async for msg in ws:
                if isinstance(msg, str):
                    await self.on_frame(msg)
        except Exception:
            pass
        finally:
            if ticker:
                ticker.cancel()
            self.ws = None
            code = ws.close_code
            log.info("link: closed (code %s)", code)
        return code, time.monotonic() - t0

    async def status_loop(self, ws):
        while True:
            if control(self.cfg, "HOST_OFF").exists():
                log.info("HOST_OFF appeared - closing the link")
                await ws.close()
                return
            data = await asyncio.to_thread(collect.status, self.cfg, self.runner.running())
            await self.send({"t": "status", "v": 1, "data": data})
            await self.maybe_board()
            await self.maybe_drafts()
            await asyncio.sleep(self.cfg["status_every_s"])

    async def maybe_board(self) -> None:
        """Read-only lane reading for the status board. Switch STATUS_BOARD off = nothing is read at all."""
        if not self.switches.get("STATUS_BOARD") or time.monotonic() < self.board_due:
            return
        self.board_due = time.monotonic() + board.EVERY_S
        try:
            data = await asyncio.to_thread(board.read, self.cfg)
        except Exception as e:                          # a bad file never stops the agent
            log.info("board: reading failed (%s)", type(e).__name__)
            return
        await self.send({"t": "board", "v": 1, "data": data})

    async def maybe_drafts(self) -> None:
        """Read-only: the checklist drafts' text for ONE Review room item. REVIEW off = nothing is read."""
        if not self.switches.get("REVIEW") or time.monotonic() < self.drafts_due:
            return
        self.drafts_due = time.monotonic() + checklist_drafts.EVERY_S
        try:
            data = await asyncio.to_thread(checklist_drafts.read, self.cfg)
        except Exception as e:
            log.info("drafts: reading failed (%s)", type(e).__name__)
            return
        if data["files"]:
            await self.send({"t": "checklist_drafts", "v": 1, "data": data})

    async def on_frame(self, text: str) -> None:
        try:
            f = json.loads(text)
        except ValueError:
            return
        if not isinstance(f, dict):
            return
        t = f.get("t")
        if t == "switches":
            self.switches = {k: bool(v) for k, v in (f.get("switches") or {}).items()}
            self.save_switches(f.get("switches") or {})
        elif t == "media_want":                   # Stage B: a whole pinned video, only if its fingerprint still matches
            if self.media_task is None or self.media_task.done():
                self.media_task = asyncio.create_task(media_upload.send(self, f))
        elif t == "board_refresh":
            self.board_due = 0.0
        elif t == "bench_start":
            await self.runner.start(f)
        elif t == "bench_control":
            await self.runner.control(f)
        elif t == "files_list":
            out = await asyncio.to_thread(rooms.list_folder, self.cfg, str(f.get("folder")), str(f.get("path") or ""))
            await self.send({"t": "files_reply", "req_id": f.get("req_id"), **out})
        elif t == "file_get":
            out = await asyncio.to_thread(rooms.get_file, self.cfg, str(f.get("folder")), str(f.get("path") or ""))
            await self.send({"t": "files_reply", "req_id": f.get("req_id"), **out})
        elif t == "project_create":              # a fresh, empty FACTORY_PROJECTS\<safe-name>
            out = await asyncio.to_thread(projects.create, self.cfg, str(f.get("name") or ""))
            await self.send({"t": "files_reply", "req_id": f.get("req_id"), **out})
        elif t == "project_archive":             # approved: MOVE to FACTORY_PROJECTS\_archive (never deletes)
            name = str(f.get("name") or "")
            out = await asyncio.to_thread(projects.archive, self.cfg, name, self.runner.busy_in(name))
            await self.send({"t": "project_archived", "area": f.get("area"), **out})
        elif t == "avatar":                     # Start / Stop / Restart Brea (pinned fingerprints, fixed commands)
            out = await asyncio.to_thread(avatar.run, self.cfg, str(f.get("action") or ""), f.get("pins") or {})
            await self.send({"t": "launch_result", "run_id": f.get("run_id"), **out})
        elif t == "launch":
            out = await asyncio.to_thread(rooms.launch, self.cfg, str(f.get("file") or ""))
            await self.send({"t": "launch_result", "run_id": f.get("run_id"), **out})

    def save_switches(self, sw: dict) -> None:
        """The night-shift scripts read this file: NIGHT_BACKUP / NIGHT_CLEANUP off = they do nothing."""
        try:
            path = control(self.cfg, "switches_seen.json")
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"at": time.time(), "switches": {k: bool(v) for k, v in sw.items()}}),
                           encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            pass


def setup_logging(path):
    h = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.handlers[:] = [h]
    log.setLevel(logging.INFO)
    log.propagate = False


def single_instance():
    if os.name != "nt":
        return True
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k32.CreateMutexW(None, False, "Local\\FactoryAuroraAgent")
    return h if h and ctypes.get_last_error() != 183 else None


def main():
    ap = argparse.ArgumentParser(description="Factory Aurora agent")
    ap.add_argument("--config", default=str(HERE / "agent_config.json"))
    ap.add_argument("--make-key", action="store_true")
    ap.add_argument("--replace-key", action="store_true")
    a = ap.parse_args()
    load = lambda: load_config(a.config)
    if a.make_key or a.replace_key:
        return make_key(load(), replace=a.replace_key)
    (HERE / "logs").mkdir(exist_ok=True)
    setup_logging(HERE / "logs" / "agent.log")
    if not single_instance():
        log.info("another agent is already running - PID %d exiting", os.getpid())
        return 0
    log.info("agent on (PID %d, version %s)", os.getpid(), VERSION)
    try:
        asyncio.run(Agent(load).run())
    except Exception:
        log.exception("agent stopped by an unexpected error")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
