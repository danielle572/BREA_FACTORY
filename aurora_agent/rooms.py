"""File room (read-only) and launchers, on the Aurora.

File room: only allow-listed top folders under the Desktop (lanes + EMPIRE_COMMAND). Names first; a file is sent
only when Dee taps it (base64, at most 2 MB). The hard-deny list is checked on every part of every path, and a path
can never leave its root (no .., no links out).

Launchers: only names on the agent's own allow-list, inside BREA_LAUNCHER. Start_Factory.bat is permanently banned,
and any script that kills by image name or window title is refused (the script is re-read each time)."""
import base64
import os
import re
import subprocess
from pathlib import Path

import denylist

FILE_MAX = 2 * 1024 * 1024
# Kill-by-name is banned (Dee's rule). Killing by PID is fine.
KILL_BY_NAME = [
    (re.compile(r"taskkill[^\r\n]*?/(im|fi)\b", re.I), "uses taskkill by image name or window title."),
    (re.compile(r"\b(Stop-Process|spps)\b[^\r\n|;]*?\s-(Name|ProcessName)\b", re.I), "uses Stop-Process -Name."),
    (re.compile(r"\b(Get-Process|gps)\s+(?!-Id\b)(?!-InputObject\b)(-Name\s+|-ProcessName\s+)?['\"]?[A-Za-z*][\w.*-]*['\"]?"
                r"[^\r\n;]*\|\s*(Stop-Process|spps|kill)\b", re.I), "uses Get-Process <name> | Stop-Process."),
]


def kill_by_name(text: str) -> str | None:
    for rx, why in KILL_BY_NAME:
        if rx.search(text or ""):
            return why
    return None


def _root(cfg: dict, folder: str) -> Path | None:
    if folder not in (cfg.get("file_roots") or []):
        return None
    desk = Path(cfg["desktop"]).resolve()
    p = (desk / folder).resolve()
    return p if p.parent == desk and p.is_dir() else None


def _inside(root: Path, rel: str) -> Path | None:
    if denylist.denied_path(rel):
        return None
    p = (root / rel).resolve()
    try:
        if os.path.commonpath([str(p), str(root)]) != str(root):
            return None
    except ValueError:
        return None
    return p


def list_folder(cfg: dict, folder: str, rel: str) -> dict:
    root = _root(cfg, folder)
    if root is None:
        return {"error": "That folder isn't on the allow-list."}
    p = _inside(root, rel or "")
    if p is None or not p.is_dir():
        return {"error": "Not shown."}
    entries = []
    for child in sorted(p.iterdir(), key=lambda c: (not c.is_dir(), c.name.lower()))[:500]:
        if denylist.denied_name(child.name) or child.name.lower() in denylist.HIDDEN or child.is_symlink():
            continue
        try:
            st = child.stat()
        except OSError:
            continue
        entries.append({"name": child.name, "dir": child.is_dir(), "size": 0 if child.is_dir() else st.st_size,
                        "mtime": st.st_mtime})
    return {"entries": entries}


def get_file(cfg: dict, folder: str, rel: str) -> dict:
    root = _root(cfg, folder)
    if root is None:
        return {"error": "That folder isn't on the allow-list."}
    p = _inside(root, rel or "")
    if p is None or not p.is_file() or p.is_symlink():
        return {"error": "Not shown."}
    if p.stat().st_size > FILE_MAX:
        return {"error": "Too big to send (over 2 MB)."}
    return {"data": base64.b64encode(p.read_bytes()).decode()}


def launcher_banned(cfg: dict, name: str) -> str | None:
    n = name.replace("\\", "/").split("/")[-1].strip().lower()
    if "start_factory" in n:
        return "Start_Factory.bat is permanently banned."
    if n not in [x.lower() for x in cfg.get("launchers") or []]:
        return "Not on the Aurora's launcher allow-list."
    path = Path(cfg["launcher_dir"]) / n
    if not path.is_file():
        return "That launcher isn't there."
    text = path.read_text(encoding="utf-8", errors="replace")
    if "start_factory" in text.lower():
        return "It calls Start_Factory.bat, which is banned."
    why = kill_by_name(text)
    if why:
        return "It kills processes by name, which is banned: it " + why
    return None


def launch(cfg: dict, name: str) -> dict:
    why = launcher_banned(cfg, name)
    if why:
        return {"ok": False, "message": why}
    path = Path(cfg["launcher_dir"]) / name.lower()
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    p = subprocess.Popen(["cmd.exe", "/c", str(path)], cwd=str(path.parent), creationflags=flags,
                         stdin=subprocess.DEVNULL)
    return {"ok": True, "message": f"Started (PID {p.pid})."}
