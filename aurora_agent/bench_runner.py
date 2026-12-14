"""Benches on the Aurora: each job runs Claude Code headless with the Factory permission floor.

  claude -p --output-format stream-json --verbose --permission-mode acceptEdits --settings <floor> [--resume <id>]
  (the prompt goes in on stdin; never through a shell)

Live output is turned into short readable lines (assistant text, "[tool] Name", the result) and sent to the
switchboard. When the run ends, the artifact check from brea_factory.py (_resolve_artifact_path + the freshness check
at lines 349-373) is done here on disk and the facts are sent; the switchboard applies the same rule.
Pause = let the current step finish (the next tool result), then stop and keep the session for --resume.
Park = stop now and keep the session. Stop now = end it. Only processes this runner started are ever ended."""
import asyncio
import json
import os
import re
import subprocess
import time
from pathlib import Path

import psutil

import projects

MAX_BENCHES = 3
REFUSAL_MARKERS = ("pending your approval", "permission prompt", "needs to be granted")   # brea_factory.py:342
SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{8,100}$")


def resolve_artifact_path(path: str, cwd: Path) -> Path:
    """Ported from brea_factory.py _resolve_artifact_path: relative to the lane, tolerating a leading lane-name prefix."""
    norm = path.replace("\\", "/").strip()
    prefix = cwd.name + "/"
    if norm.lower().startswith(prefix.lower()):
        norm = norm[len(prefix):]
    return (cwd / norm).resolve()


def artifact_facts(expected: str, cwd: Path) -> dict:
    p = resolve_artifact_path(expected, cwd)
    try:
        inside = os.path.commonpath([str(p), str(cwd.resolve())]) == str(cwd.resolve())
    except ValueError:
        inside = False
    if not inside or not p.exists():
        return {"artifact_exists": False, "artifact_mtime": None}
    return {"artifact_exists": True, "artifact_mtime": p.stat().st_mtime}


def changed_files(cwd: Path) -> list[str]:
    if not (cwd / ".git").exists():
        return []
    try:
        out = subprocess.run(["git", "-C", str(cwd), "status", "--porcelain=v1"], capture_output=True, text=True,
                             timeout=20, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
                             stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [l[3:].strip() for l in out.splitlines() if l.strip()][:200]


def tagged(text: str, tag: str) -> list[str]:
    return [m.strip() for m in re.findall(rf"^\s*{tag}:\s*(.+)$", text or "", re.M | re.I)][:20]


def readable(event: dict) -> list[str]:
    """One stream-json event -> short lines for the live view. Never the raw JSON."""
    t = event.get("type")
    out = []
    if t == "assistant":
        for block in (event.get("message") or {}).get("content") or []:
            if block.get("type") == "text" and block.get("text", "").strip():
                out.append(block["text"].strip()[:2000])
            elif block.get("type") == "tool_use":
                inp = block.get("input") or {}
                hint = inp.get("file_path") or inp.get("pattern") or inp.get("command") or ""
                out.append(f"[tool] {block.get('name')} {str(hint)[:160]}".rstrip())
    elif t == "result":
        out.append(("[result] " + str(event.get("result") or ""))[:4000])
    return out


class Bench:
    def __init__(self, frame: dict, cwd: Path):
        self.job_id = int(frame["job_id"])
        self.frame = frame
        self.cwd = cwd
        self.proc: asyncio.subprocess.Process | None = None
        self.session_id = frame.get("resume_session") or ""
        self.want = None              # None | "pause" | "park" | "stop"
        self.started_epoch = 0.0
        self.result_text = ""
        self.saw_result = False


class BenchRunner:
    def __init__(self, cfg: dict, emit):
        self.cfg = cfg
        self.emit = emit              # async fn(frame)
        self.benches: dict[int, Bench] = {}

    def lane_folder(self, lane: str, folder: str) -> Path | None:
        if folder.startswith(projects.PROJECTS + "/"):          # a New project: its own fresh folder, nothing else there
            return projects.folder(self.cfg, folder[len(projects.PROJECTS) + 1:]) if lane.startswith("P_") else None
        lanes = self.cfg.get("lanes") or {}
        entry = lanes.get(lane)
        if not entry or not entry.get("unlocked") or entry.get("folder") != folder:
            return None
        root = Path(self.cfg["desktop"]).resolve()
        p = (root / folder).resolve()
        if p.parent != root or not p.is_dir():
            return None
        return p

    async def start(self, frame: dict) -> None:
        job_id = int(frame.get("job_id") or 0)

        async def fail(msg):
            await self.emit({"t": "bench", "job_id": job_id, "kind": "error", "message": msg})

        if len(self.benches) >= MAX_BENCHES:
            return await fail("All 3 benches are busy on the Aurora.")
        cwd = self.lane_folder(str(frame.get("lane")), str(frame.get("folder")))
        if cwd is None:
            return await fail("That lane is locked on the Aurora (or its folder is missing).")
        resume = frame.get("resume_session") or ""
        if resume and not SESSION_ID.match(resume):
            return await fail("That saved session id doesn't look right.")
        floor = (Path(__file__).resolve().parent / self.cfg.get("permission_floor", "permission_floor/settings.json"))
        if not floor.exists():
            return await fail("The Factory permission floor file is missing. Nothing ran.")
        bench = Bench(frame, cwd)
        self.benches[job_id] = bench
        asyncio.create_task(self._run(bench, floor, resume))

    def _cmd(self, floor: Path, resume: str) -> list[str]:
        base = self.cfg["claude_cmd"]
        cmd = (list(base) if isinstance(base, list) else [base]) + ["-p", "--output-format", "stream-json", "--verbose",
               "--permission-mode", "acceptEdits", "--settings", str(floor)]
        if resume:
            cmd += ["--resume", resume]
        return cmd

    async def _run(self, bench: Bench, floor: Path, resume: str) -> None:
        jid = bench.job_id
        try:
            bench.started_epoch = time.time()
            bench.proc = await asyncio.create_subprocess_exec(
                *self._cmd(floor, resume), cwd=str(bench.cwd), stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=8 * 1024 * 1024,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            bench.proc.stdin.write(bench.frame["prompt"].encode("utf-8"))
            await bench.proc.stdin.drain()
            bench.proc.stdin.close()
            await self.emit({"t": "bench", "job_id": jid, "kind": "line", "text": f"[bench {bench.frame.get('bench')}] started"})
            timeout = float(self.cfg.get("bench_timeout_s", 3600))
            await asyncio.wait_for(self._read(bench), timeout)
            code = await bench.proc.wait()
        except asyncio.TimeoutError:
            self._end(bench)
            await self.emit({"t": "bench", "job_id": jid, "kind": "error", "message": "Timed out on the bench."})
            self.benches.pop(jid, None)
            return
        except Exception as e:
            self.benches.pop(jid, None)
            await self.emit({"t": "bench", "job_id": jid, "kind": "error", "message": f"Couldn't run: {type(e).__name__}"})
            return
        self.benches.pop(jid, None)
        if bench.want in ("pause", "park", "stop"):
            kind = {"pause": "paused", "park": "parked", "stop": "stopped"}[bench.want]
            await self.emit({"t": "bench", "job_id": jid, "kind": kind, "session_id": bench.session_id,
                             "report": bench.result_text})
            return
        low = bench.result_text.lower()
        await self.emit({"t": "bench", "job_id": jid, "kind": "finished", "exit_code": code,
                         "refusal": any(m in low for m in REFUSAL_MARKERS), "session_id": bench.session_id,
                         "report": bench.result_text, "started_epoch": bench.started_epoch,
                         **artifact_facts(bench.frame.get("expected_artifact", ""), bench.cwd),
                         "changed_files": await asyncio.to_thread(changed_files, bench.cwd),
                         "previews": tagged(bench.result_text, "PREVIEW"),
                         "screenshots": tagged(bench.result_text, "SCREENSHOT")})

    async def _read(self, bench: Bench) -> None:
        async for raw in bench.proc.stdout:
            try:
                ev = json.loads(raw)
            except ValueError:
                continue
            sid = ev.get("session_id")
            if sid and sid != bench.session_id and SESSION_ID.match(str(sid)):
                bench.session_id = sid
                await self.emit({"t": "bench", "job_id": bench.job_id, "kind": "session", "session_id": sid})
            if ev.get("type") == "result":
                bench.result_text = str(ev.get("result") or "")
                bench.saw_result = True
            for line in readable(ev):
                await self.emit({"t": "bench", "job_id": bench.job_id, "kind": "line", "text": line})
            # Pause: a step is finished when its tool result comes back. Then stop and keep the session.
            if bench.want == "pause" and ev.get("type") == "user":
                self._end(bench)

    def _end(self, bench: Bench) -> None:
        """End ONLY the process tree this runner started (by its PID)."""
        proc = bench.proc
        if proc is None or proc.returncode is not None:
            return
        try:
            root = psutil.Process(proc.pid)
            kids = root.children(recursive=True)
            for p in kids + [root]:
                try:
                    p.terminate()
                except psutil.Error:
                    pass
            psutil.wait_procs(kids + [root], timeout=5)
        except psutil.Error:
            pass

    async def control(self, frame: dict) -> None:
        bench = self.benches.get(int(frame.get("job_id") or 0))
        if not bench:
            return
        action = frame.get("action")
        if action not in ("pause", "park", "stop"):
            return
        bench.want = action
        if action in ("park", "stop"):
            self._end(bench)
        await self.emit({"t": "bench", "job_id": bench.job_id, "kind": "line",
                         "text": {"pause": "[pause] will stop after the current step",
                                  "park": "[park] stopping now; session saved",
                                  "stop": "[stop] stopped now"}[action]})

    def busy_in(self, name: str) -> bool:
        """Is a bench working in this project right now?"""
        want = projects.folder(self.cfg, name)
        return want is not None and any(b.cwd == want for b in self.benches.values())

    def running(self) -> list[int]:
        return list(self.benches)
