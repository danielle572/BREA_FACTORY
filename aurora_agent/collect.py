"""Aurora status, read-only: processes, listening ports, RAM, VRAM (nvidia-smi query), disks, per-lane git status,
Claude Code sessions (names, lanes and status only: never transcript contents, never .key files), Brea's avatar
memory, and the night shift's latest reports. Light parts every status tick; heavy parts at most once a minute."""
import json
import os
import re
import subprocess
import time
from pathlib import Path

import psutil

HEAVY_EVERY = 60.0
_cache = {"at": 0.0, "data": {}}


def _run(args, timeout=10) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                              env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def ram() -> dict:
    v = psutil.virtual_memory()
    return {"total_gb": round(v.total / 2**30, 1), "used_gb": round((v.total - v.available) / 2**30, 1),
            "used_pct": v.percent}


def vram() -> list[dict]:
    out = _run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits"])
    gpus = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 4:
            try:
                gpus.append({"name": parts[0], "used_mb": int(parts[1]), "total_mb": int(parts[2]),
                             "util_pct": int(parts[3])})
            except ValueError:
                pass
    return gpus


def disks() -> list[dict]:
    out = []
    for p in psutil.disk_partitions(all=False):
        if "cdrom" in p.opts:
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:
            continue
        out.append({"drive": p.mountpoint, "total_gb": round(u.total / 2**30, 1), "free_gb": round(u.free / 2**30, 1),
                    "used_pct": u.percent})
    return out


def processes(top=15) -> list[dict]:
    rows = []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        mi = p.info.get("memory_info")
        if mi:
            rows.append({"pid": p.info["pid"], "name": p.info["name"], "rss_mb": round(mi.rss / 2**20)})
    return sorted(rows, key=lambda r: -r["rss_mb"])[:top]


def ports() -> list[dict]:
    seen, out = set(), []
    try:
        conns = psutil.net_connections(kind="tcp")
    except psutil.Error:
        return out
    for c in conns:
        if c.status != psutil.CONN_LISTEN or not c.laddr:
            continue
        key = (c.laddr.ip, c.laddr.port)
        if key in seen:
            continue
        seen.add(key)
        try:
            name = psutil.Process(c.pid).name() if c.pid else ""
        except psutil.Error:
            name = ""
        out.append({"ip": c.laddr.ip, "port": c.laddr.port, "pid": c.pid, "name": name})
    return sorted(out, key=lambda r: r["port"])[:80]


def avatar_exe(cfg) -> str:
    ps1 = cfg.get("avatar_config_ps1")
    if ps1:
        try:
            m = re.search(r"^\$BreaExe\s*=\s*'([^']+)'", Path(ps1).read_text(encoding="utf-8", errors="replace"), re.M)
            if m:
                return Path(m.group(1)).name
        except OSError:
            pass
    return cfg.get("avatar_exe_fallback", "THE_BREA_PROJECT.exe")


def avatar(cfg) -> dict:
    exe = avatar_exe(cfg).lower()
    for p in psutil.process_iter(["pid", "name"]):
        if (p.info.get("name") or "").lower() == exe:
            try:
                mi = p.memory_info()
                private = getattr(mi, "private", mi.rss)
                return {"running": True, "pid": p.info["pid"], "private_gb": round(private / 2**30, 2),
                        "working_set_gb": round(mi.rss / 2**30, 2)}
            except psutil.Error:
                return {"running": True, "pid": p.info["pid"]}
    return {"running": False}


def git_status(path: Path) -> dict:
    out = _run(["git", "-C", str(path), "status", "--porcelain=v1", "-b"], timeout=20)
    if not out:
        return {"git": False}
    lines = out.splitlines()
    head = lines[0] if lines and lines[0].startswith("##") else ""
    m = re.search(r"\[(?:ahead (\d+))?(?:, )?(?:behind (\d+))?\]", head)
    branch = head[3:].split("...")[0].strip() if head else ""
    body = [l for l in lines if not l.startswith("##")]
    return {"git": True, "branch": branch, "ahead": int(m.group(1) or 0) if m else 0,
            "behind": int(m.group(2) or 0) if m else 0,
            "modified": sum(1 for l in body if not l.startswith("??")),
            "untracked": sum(1 for l in body if l.startswith("??"))}


def lane_list(cfg) -> list[dict]:
    import projects
    return projects.lane_folders(cfg)


def lanes_git(cfg) -> dict:
    desk = Path(cfg["desktop"])
    out = {}
    for entry in lane_list(cfg):
        if entry["git"]:
            out[entry["folder"]] = git_status(desk / entry["folder"])
    return out


def claude_sessions(cfg) -> dict:
    """Names, lanes and status only. Reads sessions/*.json (never *.key) and counts transcript files by folder."""
    home = Path(cfg.get("claude_home", Path.home() / ".claude"))
    desk = str(Path(cfg["desktop"])).lower()
    live = []
    for f in sorted((home / "sessions").glob("*.json"))[:50]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        cwd = str(d.get("cwd") or "")
        lane = ""
        if cwd.lower().startswith(desk):
            rest = cwd[len(desk):].strip("\\/")
            lane = rest.split("\\")[0].split("/")[0]
        live.append({"name": str(d.get("name") or "")[:80], "lane": lane, "status": d.get("status"),
                     "kind": d.get("kind"), "started_at": d.get("startedAt"), "entrypoint": d.get("entrypoint")})
    folders = []
    for d in sorted((home / "projects").glob("*"))[:100]:
        if d.is_dir():
            files = list(d.glob("*.jsonl"))
            folders.append({"folder": d.name, "sessions": len(files),
                            "newest": max((x.stat().st_mtime for x in files), default=None)})
    return {"live": live, "saved": folders}


def avatar_watch(cfg) -> dict:
    """Read-only: the levers' script fingerprints and the watchdog's restarts in the last 24 h (from watchdog.log)."""
    import avatar as av
    from datetime import datetime, timedelta
    out = {"scripts": av.fingerprints(cfg), "restarts_24h": 0, "last_restart": None}
    cut = datetime.now() - timedelta(hours=24)
    for line in av.watchdog_tail(cfg, n=4000, window=1_000_000):
        if "WATCHDOG: RESTART" in line:
            try:
                at = datetime.strptime(line[:19], "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
            if at >= cut:
                out["restarts_24h"] += 1
                out["last_restart"] = line[:19]
    return out


def night(cfg) -> dict:
    reports = Path(cfg.get("night_shift_dir", "")) / "reports"
    out = {}
    for key, name, cap in (("summary", "morning_summary_latest.md", 8000), ("cleanup", "cleanup_report_latest.md", 20000)):
        try:
            out[key] = (reports / name).read_text(encoding="utf-8", errors="replace")[:cap]
        except OSError:
            out[key] = None
    for key, name in (("watch", "watch_latest.json"), ("backup", "backup_report_latest.json")):
        try:
            out[key] = json.loads((reports / name).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            out[key] = None
    return out


def status(cfg, benches_running: list[int]) -> dict:
    now = time.monotonic()
    if now - _cache["at"] > HEAVY_EVERY or not _cache["data"]:
        _cache["data"] = {"vram": vram(), "disks": disks(), "git": lanes_git(cfg), "claude": claude_sessions(cfg),
                          "ports": ports(), "night": night(cfg), "avatar_watch": avatar_watch(cfg),
                          "lane_folders": lane_list(cfg), "file_roots": list(cfg.get("file_roots") or [])}
        _cache["at"] = now
    return {**_cache["data"], "ram": ram(), "processes": processes(), "avatar": avatar(cfg),
            "benches_running": benches_running, "at": time.time()}
