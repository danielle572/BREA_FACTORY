"""WHAT BREA ALREADY KNOWS (Dee, Dec 17). A short plain-English picture of every lane, built by code (no AI, $0) and
loaded at the start of every chat with Dee's Brea while BREA_SEES_ALL is on. Kept small (MAX_CHARS) so it costs little
in every chat; Brea looks up details with her read tools.

Made from: the status board's latest reading (each lane's bars, what's waiting on Dee, unconfirmed notes, commits),
the Review room (what's waiting and why), the switches, and, through the file room (read-only, FILE_ROOM on), the
empire's own words: EMPIRE_MAP.md (what each lane is), MASTER_CHAT_CATCHUP.md (waiting on Dee, next prompts), the
newest decision-log entries and the Factory's FACTORY_CONTINUE_HERE.md (next). Files that can't be read are named in
the summary (never guessed).

Rebuilt: when there is none, when it is over 6 hours old, nightly after 3 AM Toronto, within an hour of a new status
board reading (a build or report changes the board), and a few minutes after a new Review room item; Dee can also
refresh it from Brea's panel."""
import re
from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from app import approvals, brea_explain, switches

MAX_CHARS = 9_000
FILES = {"map": ("EMPIRE_COMMAND", "EMPIRE_MAP.md"),
         "catchup": ("EMPIRE_COMMAND", "MASTER_CHAT_CATCHUP.md"),
         "decisions": ("EMPIRE_COMMAND", "decisions/DECISION_LOG.md"),
         "factory_next": ("EMPIRE_COMMAND", "handoffs/FACTORY_CONTINUE_HERE.md")}
STALE_H, BOARD_LAG_MIN, ITEM_LAG_MIN, NIGHT_HOUR = 6, 60, 5, 3


def _clip(s: str, n: int) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _section(text: str, heading: str, n: int = 1500) -> str:
    """The body of the first '## ...heading...' section (case-insensitive), trimmed."""
    m = re.search(rf"^##+ [^\n]*{heading}[^\n]*\n(.*?)(?=^##+ |\Z)", text or "", re.M | re.S | re.I)
    return (m.group(1).strip()[:n]) if m else ""


def lane_blurbs(map_text: str) -> dict:
    """lane name -> what it is (the map's '**What it is:**' line, else its first bullet)."""
    out = {}
    for m in re.finditer(r"^### ([^\n]+)\n(.*?)(?=^### |^## |\Z)", map_text or "", re.M | re.S):
        name, body = m.group(1).strip(), m.group(2)
        w = re.search(r"\*\*What it is:\*\*\s*(.+?)(?=\n- \*\*|\n\n|\Z)", body, re.S)
        first = re.search(r"^- (.+?)(?=\n- |\n\n|\Z)", body, re.M | re.S)
        text = (w.group(1) if w else (first.group(1) if first else ""))
        out[name] = _clip(re.sub(r"\*\*|`", "", text), 220)
    return out


def recent_decisions(log_text: str, n_entries: int = 2, n: int = 1600) -> str:
    out = []
    for m in list(re.finditer(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", log_text or "", re.M | re.S))[:n_entries]:
        heads = re.findall(r"^\s*(?:\d+\.|-)\s+\*\*([^*]{3,120})\*\*", m.group(2), re.M)[:8]
        out.append(f"{m.group(1).strip()}: " + "; ".join(h.strip(" .:") for h in heads))
    return _clip(" | ".join(out), n)


def build(conn, files: dict, missing: list[str]) -> str:
    from app import board
    now = datetime.now(timezone.utc)
    lines = [f"WHAT YOU ALREADY KNOW (built {now:%Y-%m-%d %H:%M} UTC from the Factory's records; look things up for "
             "detail, and say when something here may be out of date)."]
    on = [k for k, v in switches.all_states(conn).items() if v["on"]]
    lines.append("Switches ON: " + (", ".join(on) or "none") + ". Every other switch is off.")
    waiting = approvals.pending(conn)
    if waiting:
        lines.append(f"Review room, waiting on Danny ({len(waiting)}):")
        for a in waiting[:8]:
            lines.append(f"- #{a['id']} {_clip(a['title'], 90)}: {brea_explain.item(a)['why']}")
    else:
        lines.append("Review room: nothing waiting.")
    blurbs = lane_blurbs(files.get("map", ""))
    b = board.board(conn) if switches.is_on(conn, "STATUS_BOARD") else {"lanes": [], "stale": True}
    if b["lanes"]:
        lines.append("Lanes (from the status board" + (", which is STALE" if b.get("stale") else "") + "):")
        for c in b["lanes"]:
            bar = (c.get("bars") or [None])[0]
            s = f"- {c.get('name')}"
            if blurbs.get(c.get("name")):
                s += f": {blurbs[c.get('name')]}"
            s += (f" Checklist {bar.get('proven')}/{bar.get('total')} proven, {bar.get('live_waiting') or 0} live waiting."
                  if bar else " No approved checklist yet.")
            w = [x.get("line") for x in (c.get("waiting_on_dee") or [])[:2]]
            if w:
                s += " Waiting on Danny: " + "; ".join(_clip(x, 110) for x in w) + "."
            if c.get("unconfirmed"):
                s += f" {len(c['unconfirmed'])} handoff note(s) not confirmed."
            if c.get("commits"):
                s += f" {len(c['commits'])} commit(s) in the last day."
            lines.append(s)
    else:
        lines.append("Lanes: no status board reading (STATUS_BOARD off or the Aurora hasn't reported). What each lane "
                     "is: " + "; ".join(f"{k}: {v}" for k, v in list(blurbs.items())[:12]))
    dec = recent_decisions(files.get("decisions", ""))
    if dec:
        lines.append("Recent decisions: " + dec)
    for label, key, head in (("Waiting on Danny (Master Chat)", "catchup", "waiting"),
                             ("Next, in order (Master Chat)", "catchup", "next"),
                             ("Factory next", "factory_next", "next")):
        body = _section(files.get(key, ""), head, 900)
        if body:
            lines.append(f"{label}: " + _clip(body, 900))
    if missing:
        lines.append("Couldn't read just now (so not included): " + ", ".join(missing) + ".")
    text = "\n".join(lines)
    return text[:MAX_CHARS] + ("\n…(cut to keep it small)" if len(text) > MAX_CHARS else "")


def save(conn, text: str, reason: str, sources: list[str]) -> None:
    conn.execute("INSERT INTO brea_knowledge (id, built_at, text, reason, sources) VALUES (1, now(), %s, %s, %s)"
                 " ON CONFLICT (id) DO UPDATE SET built_at = now(), text = EXCLUDED.text, reason = EXCLUDED.reason,"
                 " sources = EXCLUDED.sources", (text, reason[:60], Jsonb(sources)))


def current(conn) -> dict | None:
    return conn.execute("SELECT built_at, text, reason, sources FROM brea_knowledge WHERE id = 1").fetchone()


def due(conn, now: datetime | None = None) -> str | None:
    """Why a rebuild is due now, or None. BREA_SEES_ALL off = never."""
    if not switches.is_on(conn, "BREA_SEES_ALL"):
        return None
    from app import board
    now = now or datetime.now(timezone.utc)
    k = current(conn)
    if not k:
        return "first"
    built = k["built_at"]
    if now - built > timedelta(hours=STALE_H):
        return "stale"
    local = now.astimezone(board.TORONTO)
    night = local.replace(hour=NIGHT_HOUR, minute=0, second=0, microsecond=0)
    if local >= night and built.astimezone(local.tzinfo) < night:
        return "nightly"
    reading = conn.execute("SELECT at FROM board_readings WHERE slot = 'now'").fetchone()
    if reading and reading["at"] > built and now - built > timedelta(minutes=BOARD_LAG_MIN):
        return "new board reading"
    newest = conn.execute("SELECT max(created_at) AS at FROM approvals").fetchone()
    if newest and newest["at"] and newest["at"] > built and now - built > timedelta(minutes=ITEM_LAG_MIN):
        return "new Review room item"
    return None
