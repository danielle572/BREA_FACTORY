"""WORK AREAS on the Aurora (Dee, 2026-12-01).

- lane_folders(): the real Desktop lane folders, read from disk each time (never a hard-coded list). A lane folder is
  named in capitals, like FACTORY_SCRAP, BREA3 or BOSS_CUSTOMER_LANE_demo. Names only; nothing inside is opened.
- create(): a fresh, empty folder Desktop\\FACTORY_PROJECTS\\<safe-name>. Refused if anything is already there.
- archive(): MOVES a project folder to FACTORY_PROJECTS\\_archive\\<safe-name>_<date>. Never deletes, never overwrites.
Every path is checked to be a real, direct child of FACTORY_PROJECTS (no links, no .., no drives)."""
import os
import re
from datetime import datetime
from pathlib import Path

import denylist

PROJECTS, ARCHIVE = "FACTORY_PROJECTS", "_archive"
LANE_NAME = re.compile(r"^[A-Z][A-Z0-9]+(?:_[A-Za-z0-9]+)*$")
SAFE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?$")


def desktop(cfg) -> Path:
    return Path(cfg["desktop"]).resolve()


def lane_folders(cfg) -> list[dict]:
    out, lanes = [], cfg.get("lanes") or {}
    try:
        children = sorted(desktop(cfg).iterdir(), key=lambda p: p.name)
    except OSError:
        return out
    for p in children:
        if not LANE_NAME.match(p.name) or p.name == PROJECTS or denylist.denied_name(p.name):
            continue
        if p.is_symlink() or not p.is_dir():
            continue
        entry = lanes.get(p.name) or {}
        out.append({"folder": p.name, "git": (p / ".git").exists(),
                    "unlocked": bool(entry.get("unlocked")) and entry.get("folder") == p.name})
    return out[:200]


def safe(name: str) -> bool:
    return bool(SAFE.match(name or "")) and not denylist.denied_name(name)


def root(cfg, make: bool = False) -> Path | None:
    """FACTORY_PROJECTS itself: a real folder on the Desktop, never a link."""
    base = desktop(cfg) / PROJECTS
    if make and not base.exists():
        base.mkdir()
    if base.is_symlink() or not base.is_dir() or base.resolve() != base:
        return None
    return base


def folder(cfg, name: str) -> Path | None:
    """An existing project folder, or None."""
    base = root(cfg)
    if base is None or not safe(name):
        return None
    p = base / name
    if p.is_symlink() or not p.is_dir() or p.resolve() != p:
        return None
    return p


def create(cfg, name: str) -> dict:
    if not safe(name):
        return {"error": "That name can't be used for a project folder."}
    try:
        base = root(cfg, make=True)
        if base is None:
            return {"error": "FACTORY_PROJECTS on the Desktop isn't a plain folder. Nothing was made."}
        (base / name).mkdir()                    # fails if anything is already there
    except FileExistsError:
        return {"error": "There's already a folder with that name. Nothing was changed."}
    except OSError as e:
        return {"error": f"Couldn't make the folder ({type(e).__name__})."}
    return {"made": f"{PROJECTS}/{name}"}


def archive(cfg, name: str, busy: bool, now: datetime | None = None) -> dict:
    """-> {ok, message, to}. A move inside FACTORY_PROJECTS. Nothing is deleted or overwritten."""
    if busy:
        return {"ok": False, "message": "A job is still working there.", "to": ""}
    src = folder(cfg, name)
    if src is None:
        return {"ok": False, "message": "That project folder isn't there.", "to": ""}
    try:
        box = src.parent / ARCHIVE
        if not box.exists():
            box.mkdir()
        if box.is_symlink() or not box.is_dir() or box.resolve() != box:
            return {"ok": False, "message": "_archive isn't a plain folder. Nothing was moved.", "to": ""}
        to = box / f"{name}_{(now or datetime.now()).strftime('%Y-%m-%d_%H%M%S')}"
        if to.exists():
            return {"ok": False, "message": "That archive name is taken. Nothing was moved.", "to": ""}
        os.rename(src, to)                       # same disk, same parent tree: a move
    except OSError as e:
        return {"ok": False, "message": f"Couldn't move it ({type(e).__name__}). Nothing was deleted.", "to": ""}
    return {"ok": True, "message": "Moved to the archive.", "to": f"{PROJECTS}/{ARCHIVE}/{to.name}"}
