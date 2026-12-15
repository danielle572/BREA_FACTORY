"""STATUS BOARD READER (Stage 2, design STATUS_BOARD_DESIGN.html). Read-only: it changes nothing anywhere.

Every 15 minutes (and on Refresh), while STATUS_BOARD is on, it reads each lane named in EMPIRE_MAP.md:
  - the lane's own checklist (the map's "**Checklist:**" line) and its bar: done = proven live (Dee's click-through);
    "live, not checked" is the lighter second part; no checklist = "no checklist yet";
  - lines the lane wrote as waiting on Dee, quoted word for word with the file name;
  - the newest handoff note, and notes addressed to it (NOTE_FOR_<LANE>_…, Dec 13 on) whose **Received:** line is empty;
  - commits in the last 24 hours, and git status (branch, ahead/behind, uncommitted, untracked);
  - each open Claude Code chat tied to it: its last 3 lines in Claude's own words, cut to 200 characters;
  - dated lines (checklists, the map's key dates, its go-live steps and lane date tables) for the Command room and
    the calendar.
Hard rule 1: nothing on the deny list is ever opened (denylist.py). Hard rule 2: every line is cleaned here before it
leaves the Aurora (clean()), and the switchboard cleans it again on arrival."""
import json
import os
import re
import subprocess
import time
from datetime import date, datetime
from pathlib import Path

import denylist

EVERY_S = 15 * 60
LINE_MAX = 200
FIRST_NOTE_DAY = date(2026, 12, 13)          # notes before Dec 13 have no Received line, so they don't count
MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                          "nov", "dec"))}
WAITING = re.compile(r"(waits? on Dee|waiting on Dee|waiting for Dee|Dee to |pending \(Dee\)|click-through pending|"
                     r"needs Dee|for Dee to)", re.I)

# Hard rule 2: key-shaped things are hidden before anything leaves the Aurora.
SECRET_SHAPES = [
    re.compile(r"\b(sk|rk|pk)[-_](live|test|ant|proj)?[-_]?[A-Za-z0-9_\-]{8,}"),
    re.compile(r"\bwhsec_[A-Za-z0-9]{8,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{10,}"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9\-]{8,}"),
    re.compile(r"\bAKIA[0-9A-Z]{12,}"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-~+/]{8,}=*", re.I),
    re.compile(r"\b[\w.\-]*(key|secret|token|password|passcode|passwd)[\w.\-]*\s*[:=]\s*\S+", re.I),
    # a long run that mixes lower case, upper case and digits (real keys do; file names like NOTE_FOR_…_2026 don't)
    re.compile(r"(?=[A-Za-z0-9+/_\-]{32,})(?=[A-Za-z0-9+/_\-]*[a-z])(?=[A-Za-z0-9+/_\-]*[A-Z])(?=[A-Za-z0-9+/_\-]*\d)"
               r"[A-Za-z0-9+/_\-]{32,}"),
]


def clean(text, limit: int = LINE_MAX) -> str:
    s = str(text or "").replace("\r", " ").replace("\n", " ").strip()
    for pat in SECRET_SHAPES:
        s = pat.sub("[hidden]", s)
    return s[:limit]


def _git(path: Path, *args, timeout=20) -> str:
    try:
        return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                              env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _read(path: Path, limit: int = 2_000_000) -> str:
    """A text file, unless any part of its path is on the deny list (never opened then)."""
    if any(denylist.denied_name(p) for p in path.parts[-4:]):
        return ""
    try:
        if not path.is_file() or path.stat().st_size > limit:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _resolve(desktop: Path, ref: str) -> Path | None:
    ref = ref.strip().replace("/", "\\")
    if re.match(r"^[A-Za-z]:\\", ref):
        return Path(ref)
    if ref.lower().startswith("desktop\\"):
        ref = ref[8:]
    return desktop / ref if ref else None


# ── the map ─────────────────────────────────────────────────────────────────────────────────────────────────────
def map_lanes(map_text: str, desktop: Path) -> list[dict]:
    lanes, cur, in_lanes = [], None, False
    for line in map_text.splitlines():
        if line.startswith("## "):
            in_lanes = line.strip() == "## Lanes"
            cur = None
            continue
        if in_lanes and line.startswith("### "):
            cur = {"name": line[4:].strip(), "folder": None, "checklists": [], "section": []}
            lanes.append(cur)
            continue
        if cur is None:
            continue
        cur["section"].append(line)
        m = re.match(r"\s*-\s*\*\*Folder:\*\*\s*`([^`]+)`", line)
        if m and cur["folder"] is None:
            cur["folder"] = _resolve(desktop, m.group(1))
        m = re.match(r"\s*-\s*\*\*Checklist:\*\*\s*(.*)", line)
        if m:
            cur["checklists"] = [p for p in re.findall(r"`([^`]+\.md)`", m.group(1))]
    for l in lanes:
        f = l["folder"]
        l["key"] = (f.name.upper() if f else re.sub(r"[^A-Z0-9]+", "_", l["name"].upper()).strip("_"))
    return lanes


def _checklist_path(desktop: Path, lane_folder: Path | None, ref: str) -> Path | None:
    ref = ref.replace("/", "\\")
    first = ref.split("\\")[0]
    if (desktop / first).is_dir() or re.match(r"^[A-Za-z]:\\", ref):
        return _resolve(desktop, ref)
    return (lane_folder / ref) if lane_folder else None


def is_draft(ref: str) -> bool:
    """A checklist DRAFT (e.g. EMPIRE_COMMAND/checklists/<LANE>_CHECKLIST_DRAFT.md) is never counted, even if a map
    line names it: the status board counts only checklists Dee has approved (renamed without _DRAFT)."""
    return "DRAFT" in Path(ref.replace("\\", "/")).name.upper()


# ── bars: done = proven live (Dee's click-through) ──────────────────────────────────────────────────────────────
def count_gap_order(text: str) -> dict | None:
    """BOSS rebuild: GAP_BUILD_PROGRESS.md, table "The order". ✅ LIVE with no "pending" = proven; LIVE … pending =
    live, waiting on Dee's click-through."""
    m = re.search(r"^#+ .*The order.*$", text, re.M | re.I)
    if not m:
        return None
    rows = []
    for line in text[m.end():].splitlines():
        if line.startswith("#"):
            break
        if line.startswith("|") and not re.match(r"^\|\s*[-:| ]+\|?\s*$", line) and not re.search(r"\|\s*(#|Area|Step)\s*\|", line, re.I):
            rows.append(line)
    if not rows:
        return None
    proven = sum(1 for r in rows if "LIVE" in r and "pending" not in r.lower())
    live = sum(1 for r in rows if "LIVE" in r and "pending" in r.lower())
    return {"total": len(rows), "proven": proven, "live_waiting": live}


def count_checkboxes(text: str, x_means_proven: bool) -> dict | None:
    boxes = re.findall(r"^\s*(?:[-*]\s*)?\[([ xX\-])\]\s*(.*)$", text, re.M)
    boxes = [(b.lower(), rest) for b, rest in boxes if b != "-"]
    if not boxes:
        return None
    done = [rest for b, rest in boxes if b == "x"]
    if x_means_proven:
        return {"total": len(boxes), "proven": len(done), "live_waiting": 0}
    proven = sum(1 for r in done if re.search(r"\bproven\b", r, re.I) and not re.search(r"not proven|none proven", r, re.I))
    return {"total": len(boxes), "proven": proven, "live_waiting": len(done) - proven}


def bar_for(path: Path, text: str) -> dict | None:
    name = path.name.upper()
    if name == "GAP_BUILD_PROGRESS.MD":
        return count_gap_order(text)
    if name == "GAP_LIST.MD":
        sec = re.search(r"^#+ .*(§?18|Missing for Jan 18).*$", text, re.M)
        if not sec:
            return None
        body = text[sec.end():]
        nxt = re.search(r"^#+ ", body, re.M)
        body = body[:nxt.start()] if nxt else body
        items = re.findall(r"^\s*[-*|]?\s*\**J\d+\b.*$", body, re.M)
        return {"total": len(items), "proven": sum(1 for i in items if "✅" in i), "live_waiting": 0} if items else None
    return count_checkboxes(text, x_means_proven=name == "BREA3_REBUILD_CHECKLIST.MD")


# ── dates: "Dec 18", "Jan 8", "2026-12-29" ──────────────────────────────────────────────────────────────────────
def parse_date(s: str, today: date) -> date | None:
    m = re.search(r"\b(20\d\d)-(\d\d)-(\d\d)\b", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.search(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})(?:\s*[–-]\s*\d{1,2})?\b", s)
    if not m:
        return None
    mon, day = MONTHS[m.group(1)[:3].lower()], int(m.group(2))
    year = today.year
    try:
        d = date(year, mon, day)
    except ValueError:
        return None
    if (d - today).days < -180:                 # "Jan 8" written in December means next January
        d = date(year + 1, mon, day)
    return d


def dated_lines(text: str, source: str, today: date, open_only: bool = True, items_only: bool = False) -> list[dict]:
    """items_only (checklists): only open checklist lines and table rows that start with a date, never prose."""
    out = []
    for line in text.splitlines():
        box = re.match(r"^\s*(?:[-*]\s*)?\[([ xX\-])\]", line)
        if box and box.group(1).lower() in ("x", "-") and open_only:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else None
        if items_only and not box and not (cells and parse_date(cells[0], today)):
            continue
        d = parse_date(cells[0] if cells else line, today)
        if not d:
            continue
        what = (cells[1] if cells and len(cells) > 1 else re.sub(r"^\s*(?:[-*]\s*)?(\[[ xX]\]\s*)?", "", line))
        owner = cells[2] if cells and len(cells) > 2 else ""
        out.append({"date": d.isoformat(), "what": clean(re.sub(r"\*\*", "", what)), "owner": clean(owner, 60),
                    "source": source, "done": bool(box and box.group(1).lower() == "x")})
    return out


def map_dates(map_text: str, today: date) -> list[dict]:
    """The map's Key dates, its go-live steps table and each lane's date tables."""
    out, section, lane = [], "", ""
    for line in map_text.splitlines():
        if line.startswith("## "):
            section, lane = line[3:].strip(), ""
            continue
        if line.startswith("### "):
            lane = line[4:].strip()
            continue
        if section.startswith("Key dates") and line.startswith("- "):
            for d in dated_lines(line, "EMPIRE_MAP.md · Key dates", today):
                out.append({**d, "lane": "Empire", "kind": "key_date"})
        elif section.startswith("Factory go-live") and line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and cells[0].isdigit():
                d = parse_date(cells[2], today)
                if d:
                    out.append({"date": d.isoformat(), "what": clean(f"Factory Step {cells[0]}: {cells[1]}"),
                                "owner": "Factory", "source": "EMPIRE_MAP.md · go-live steps", "done": False,
                                "lane": "Factory", "kind": "go_live"})
        elif lane and re.match(r"^\s*\|\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)", line):
            for d in dated_lines(line.strip(), f"EMPIRE_MAP.md · {lane}", today):
                out.append({**d, "lane": lane, "kind": "lane_date"})
    return out


# ── handoffs ────────────────────────────────────────────────────────────────────────────────────────────────────
def _title(text: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return clean(m.group(1) if m else fallback)


def handoffs_for(handoff_dir: Path, key: str) -> dict:
    files = [f for f in handoff_dir.glob("*.md") if key in f.name.upper()] if handoff_dir.is_dir() else []
    newest = max(files, key=lambda f: f.stat().st_mtime, default=None)
    unconfirmed = []
    for f in files:
        if not f.name.upper().startswith(f"NOTE_FOR_{key}_"):
            continue
        m = re.search(r"(20\d\d-\d\d-\d\d)", f.name)
        try:
            day = date.fromisoformat(m.group(1)) if m else None
        except ValueError:
            day = None
        if not day or day < FIRST_NOTE_DAY:
            continue
        text = _read(f)
        got = re.search(r"^\*\*Received:\*\*\s*(.*)$", text, re.M)
        filled = got and got.group(1).strip() and not got.group(1).strip().startswith("(")
        if not filled:
            unconfirmed.append({"title": _title(text, f.stem), "file": f.name, "date": day.isoformat()})
    out = {"unconfirmed": sorted(unconfirmed, key=lambda n: n["date"])}
    if newest:
        out["newest"] = {"title": _title(_read(newest), newest.stem), "file": newest.name,
                         "at": datetime.fromtimestamp(newest.stat().st_mtime).isoformat(timespec="minutes")}
    return out


# ── chats ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _slug(cwd: str) -> str:
    return re.sub(r"[:\\/ ._]", "-", cwd)


def last_words(transcript: Path, n: int = 3) -> list[str]:
    """Claude's own words only (assistant text blocks; never tool output, never pasted text), last n lines."""
    try:
        size = transcript.stat().st_size
        with transcript.open("rb") as fh:
            fh.seek(max(0, size - 400_000))
            tail = fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for raw in reversed(tail):
        try:
            d = json.loads(raw)
        except ValueError:
            continue
        msg = d.get("message") if isinstance(d, dict) else None
        if d.get("type") != "assistant" or not isinstance(msg, dict):
            continue
        texts = [b.get("text", "") for b in (msg.get("content") or []) if isinstance(b, dict) and b.get("type") == "text"]
        lines = [l.strip() for l in "\n".join(texts).splitlines() if l.strip()]
        if lines:
            return [clean(l) for l in lines[-n:]]
    return []


def chats(claude_home: Path, lanes: list[dict]) -> dict:
    """Open Claude Code chats, tied to a lane by the chat's name (or its folder), with their last 3 lines."""
    out: dict = {"_untied": 0}
    for f in sorted((claude_home / "sessions").glob("*.json"))[:50]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        name, cwd = str(d.get("name") or ""), str(d.get("cwd") or "")
        hay = (name + " " + cwd).lower().replace("_", " ")
        lane = None
        for l in lanes:
            kw = l["key"].lower().split("_")
            words = [" ".join(kw), re.sub(r"\(.*?\)", "", l["name"]).strip().lower(),
                     " ".join(kw[1:]) if len(kw) > 2 else ""]
            if any(w and w in hay for w in words):
                lane = l["key"]
                break
        if not lane:
            out["_untied"] += 1
            continue
        sid = str(d.get("sessionId") or "")
        tr = claude_home / "projects" / _slug(cwd) / f"{sid}.jsonl" if sid and cwd else None
        out.setdefault(lane, []).append({"name": clean(name, 80), "status": d.get("status"),
                                         "last": last_words(tr) if tr else []})
    return out


# ── one reading ─────────────────────────────────────────────────────────────────────────────────────────────────
def read(cfg: dict, today: date | None = None) -> dict:
    today = today or date.today()
    desktop = Path(cfg["desktop"])
    empire = desktop / "EMPIRE_COMMAND"
    map_text = _read(empire / "EMPIRE_MAP.md")
    lanes = map_lanes(map_text, desktop)
    talk = chats(Path(cfg.get("claude_home", Path.home() / ".claude")), lanes)
    cards, dates = [], map_dates(map_text, today)
    for l in lanes:
        folder = l["folder"]
        card = {"key": l["key"], "name": clean(l["name"], 80), "folder": str(folder) if folder else None,
                "bars": [], "waiting_on_dee": [], "commits": [], "git": None, "chats": talk.get(l["key"], [])}
        for ref in l["checklists"]:
            if is_draft(ref):                           # Dec 15: drafts never count until Dee approves them
                continue
            p = _checklist_path(desktop, folder, ref)
            text = _read(p) if p else ""
            if not text:
                continue
            bar = bar_for(p, text)
            age = int((time.time() - p.stat().st_mtime) // 86400)
            if bar:
                card["bars"].append({**bar, "file": p.name,
                                     "updated": datetime.fromtimestamp(p.stat().st_mtime).date().isoformat(),
                                     "stale": age > 14})
            for line in text.splitlines():
                if WAITING.search(line) and len(card["waiting_on_dee"]) < 12:
                    card["waiting_on_dee"].append({"line": clean(re.sub(r"^\s*[-*|]\s*", "", line)), "file": p.name})
            dates += [{**d, "lane": l["name"], "kind": "checklist"} for d in dated_lines(text, p.name, today, items_only=True)]
        card["no_checklist"] = not card["bars"]
        card.update(handoffs_for(empire / "handoffs", l["key"]))
        if folder and (folder / ".git").exists():
            from collect import git_status
            card["git"] = git_status(folder)
            log = _git(folder, "log", "--since=24.hours", "--pretty=%h\x1f%s\x1f%cI", "-n", "20")
            card["commits"] = [{"sha": p[0], "subject": clean(p[1]), "at": p[2]}
                               for p in (x.split("\x1f") for x in log.splitlines()) if len(p) == 3]
        cards.append(card)
    return {"at": datetime.now().isoformat(timespec="seconds"), "lanes": cards, "dates": dates,
            "chats_not_tied": talk.get("_untied", 0)}
