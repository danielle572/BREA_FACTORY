"""STATUS BOARD, COMMAND ROOM, TIMELINE + CALENDAR, NUDGES (Stage 2; design STATUS_BOARD_DESIGN.html). All free: no AI.
One switch, STATUS_BOARD (born OFF), covers all of it (DESIGN-SILENT CHOICE: no separate COMMAND_ROOM switch; the
Command room and the calendar only show what the board reads).

- The Aurora agent reads each lane every 15 minutes (or on Refresh) and sends one reading; it is cleaned again here
  (belt and braces) and kept, with the one before it.
- Cards: bars only from each lane's checklist (proven = Dee's click-through; "live, not checked" lighter), what's
  waiting on Dee (quoted, with the file), unconfirmed handoff notes ("waiting for <lane>"), commits, git, chats.
- Dated items (checklists, the map's key dates, go-live steps and lane date tables) feed the Command room (due today,
  coming up, late, waiting on Dee) and the calendar (on track / done / behind). "Behind" lets Dee pick a new date with
  one tap; every change is logged.
- Nudges: 2 days before, the morning of (Toronto), and once if late, for items owned by Dee and the Empire's own dates
  (key dates and go-live steps). DESIGN-SILENT CHOICE: lane-owned dates show on the wall but don't nudge Dee.
- For Brea 3: a short status summary (numbers, lane names, plain lines; never chat text) and the dates for her real
  calendar. Prepared now; sent through the existing signed outbox only when ALERTS_TO_BREA is on (and only when
  something changed, at most every 15 minutes)."""
import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from app import activity, alerts, approvals, switches

TORONTO = ZoneInfo("America/Toronto")
STALE_MIN = 30
SOON_DAYS = 14
MORNING_HOUR = 7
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


class BoardError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean(s) -> str:
    s = str(s if s is not None else "")
    for pat in SECRET_SHAPES:
        s = pat.sub("[hidden]", s)
    return s[:300]


def scrub(v):
    """Every string in the reading, cleaned again on arrival (paths and dates survive; key shapes don't)."""
    if isinstance(v, dict):
        return {str(k)[:60]: scrub(x) for k, x in v.items()}
    if isinstance(v, list):
        return [scrub(x) for x in v[:500]]
    if isinstance(v, str):
        return clean(v)
    return v


def store(conn, data: dict) -> None:
    data = scrub(data if isinstance(data, dict) else {})
    conn.execute("INSERT INTO board_readings (slot, at, data) SELECT 'before', at, data FROM board_readings"
                 " WHERE slot = 'now' ON CONFLICT (slot) DO UPDATE SET at = excluded.at, data = excluded.data")
    conn.execute("INSERT INTO board_readings (slot, at, data) VALUES ('now', now(), %s) ON CONFLICT (slot)"
                 " DO UPDATE SET at = excluded.at, data = excluded.data", (Jsonb(data),))
    activity.log(conn, "agent", "board.reading", "board", lanes=len(data.get("lanes") or []))


def _now_row(conn, slot="now"):
    return conn.execute("SELECT at, data FROM board_readings WHERE slot = %s", (slot,)).fetchone()


def today_toronto(now: datetime | None = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(TORONTO).date()


def item_id(d: dict) -> str:
    return hashlib.sha1(f"{d.get('lane')}|{d.get('what')}|{d.get('source')}".encode()).hexdigest()[:12]


def dee_owned(d: dict) -> bool:
    return bool(re.search(r"\bDee\b", d.get("owner") or "")) or d.get("kind") in ("key_date", "go_live")


def items(conn, today: date | None = None) -> list[dict]:
    """Every dated item with Dee's changes applied, and its state: done, behind, or on track."""
    today = today or today_toronto()
    row = _now_row(conn)
    raw = ((row or {}).get("data") or {}).get("dates") or []
    changes = {r["item_id"]: r for r in conn.execute("SELECT * FROM date_changes").fetchall()}
    out, seen = [], set()
    for d in raw:
        iid = item_id(d)
        if iid in seen:
            continue
        seen.add(iid)
        ch = changes.get(iid)
        try:
            when = ch["new_date"] if ch and ch["new_date"] else date.fromisoformat(str(d.get("date"))[:10])
        except ValueError:
            continue
        done = bool(d.get("done")) or bool(ch and ch["done"])
        state = "done" if done else ("behind" if when < today else "on_track")
        out.append({"id": iid, "date": when.isoformat(), "was": d.get("date") if ch and ch["new_date"] else None,
                    "what": d.get("what"), "lane": d.get("lane"), "owner": d.get("owner"), "source": d.get("source"),
                    "kind": d.get("kind"), "state": state, "dee": dee_owned(d)})
    return sorted(out, key=lambda x: (x["date"], x["lane"] or ""))


def _review_count(conn) -> int:
    return len(approvals.pending(conn))


def board(conn, now: datetime | None = None) -> dict:
    row = _now_row(conn)
    if not row:
        return {"at": None, "stale": True, "lanes": [], "review_waiting": _review_count(conn), "chats_not_tied": 0}
    now = now or datetime.now(timezone.utc)
    data, before = row["data"], ((_now_row(conn, "before") or {}).get("data") or {})
    prev = {c.get("key"): c for c in before.get("lanes") or []}
    lanes = []
    for c in data.get("lanes") or []:
        p = prev.get(c.get("key")) or {}
        was = sum((b.get("proven") or 0) for b in p.get("bars") or [])
        is_ = sum((b.get("proven") or 0) for b in c.get("bars") or [])
        lanes.append({**c, "flipped_since_last": max(0, is_ - was) if p else 0})
    return {"at": row["at"], "stale": (now - row["at"]).total_seconds() > STALE_MIN * 60, "lanes": lanes,
            "agent_read_at": data.get("at"), "review_waiting": _review_count(conn),
            "chats_not_tied": data.get("chats_not_tied", 0)}


def command(conn, today: date | None = None) -> dict:
    """One wall, a column per lane: due today, coming up (next 14 days), late, waiting on Dee."""
    today = today or today_toronto()
    its = items(conn, today)
    b = board(conn)
    cols = {}
    for c in b["lanes"]:
        cols[c.get("name")] = {"lane": c.get("name"), "key": c.get("key"), "due_today": [], "coming_up": [], "late": [],
                               "waiting_on_dee": [w.get("line") for w in c.get("waiting_on_dee") or []][:8]
                               + [f"Waiting for {c.get('name')}: {n.get('title')}" for n in c.get("unconfirmed") or []]}
    for it in its:
        col = cols.setdefault(it["lane"] or "Empire", {"lane": it["lane"] or "Empire", "key": None, "due_today": [],
                                                       "coming_up": [], "late": [], "waiting_on_dee": []})
        d = date.fromisoformat(it["date"])
        if it["state"] == "done":
            continue
        if d == today:
            col["due_today"].append(it)
        elif d < today:
            col["late"].append(it)
        elif d <= today + timedelta(days=SOON_DAYS):
            col["coming_up"].append(it)
    return {"today": today.isoformat(), "columns": list(cols.values()), "review_waiting": b["review_waiting"],
            "at": b["at"], "stale": b["stale"]}


def change(conn, iid: str, actor: str, new_date: str | None = None, done: bool = False) -> dict:
    if not re.fullmatch(r"[0-9a-f]{12}", iid or ""):
        raise BoardError(404, "No such item.")
    known = {i["id"]: i for i in items(conn)}
    if iid not in known:
        raise BoardError(404, "No such item.")
    nd = None
    if new_date:
        try:
            nd = date.fromisoformat(new_date[:10])
        except ValueError:
            raise BoardError(400, "Pick a date.")
    conn.execute("INSERT INTO date_changes (item_id, new_date, done, changed_by) VALUES (%s, %s, %s, %s)"
                 " ON CONFLICT (item_id) DO UPDATE SET new_date = coalesce(excluded.new_date, date_changes.new_date),"
                 " done = excluded.done, changed_at = now(), changed_by = excluded.changed_by", (iid, nd, done, actor))
    activity.log(conn, actor, "date.done" if done else "date.moved", f"date:{iid}", what=known[iid]["what"][:120],
                 was=known[iid]["date"], to=nd.isoformat() if nd else None)
    return {i["id"]: i for i in items(conn)}[iid]


def make_nudges(conn, now: datetime | None = None) -> list[dict]:
    """2 days before, the morning of (from 7 AM Toronto), and once if late. Each made once; queued for Brea 3 through
    the outbox (alerts.emit does nothing while ALERTS_TO_BREA is off) and listed in the Command room either way."""
    if not switches.is_on(conn, "STATUS_BOARD"):
        return []
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(TORONTO)
    today = local.date()
    made = []
    for it in items(conn, today):
        if it["state"] == "done" or not it["dee"]:
            continue
        d = date.fromisoformat(it["date"])
        kind = ("two_days" if d - today == timedelta(days=2) else
                "morning" if d == today and local.hour >= MORNING_HOUR else
                "late" if d < today else None)
        if not kind:
            continue
        row = conn.execute("INSERT INTO nudges (item_id, kind, for_date, what, lane) VALUES (%s, %s, %s, %s, %s)"
                           " ON CONFLICT (item_id, kind, for_date) DO NOTHING RETURNING *",
                           (it["id"], kind, d, it["what"] or "", it["lane"] or "")).fetchone()
        if not row:
            continue
        line = {"two_days": f"In 2 days ({d:%b} {d.day}): {it['what']}",
                "morning": f"Today: {it['what']}",
                "late": f"Late since {d:%b} {d.day}: {it['what']}. Pick a new date with one tap in the Factory."}[kind]
        alerts.emit(conn, f"fsb-nudge-{it['id']}-{kind}-{d.isoformat()}", "factory.nudge",
                    "needs_you" if kind != "two_days" else "fyi", line,
                    {"lane": it["lane"], "date": d.isoformat(), "link": f"/#calendar/{it['id']}"})
        made.append({**dict(row), "line": line})
    return made


def recent_nudges(conn, limit: int = 30) -> list[dict]:
    return conn.execute("SELECT * FROM nudges ORDER BY made_at DESC LIMIT %s", (limit,)).fetchall()


def summary(conn, public_url: str = "") -> dict:
    """The short summary: for Brea's own talk (SUMMARY_SOURCES) and for Brea 3. Numbers and plain lines only."""
    b = board(conn)
    lanes, lines = [], []
    for c in b["lanes"]:
        bars = c.get("bars") or []
        first = bars[0] if bars else None
        waiting = len(c.get("waiting_on_dee") or [])
        lanes.append({"lane": c.get("name"), "no_checklist": not bars, "waiting_on_dee": waiting,
                      "bar": {"done": first.get("proven"), "total": first.get("total"),
                              "live_waiting": first.get("live_waiting")} if first else None,
                      "checked_at": b["at"].isoformat() if b["at"] else None, "stale": b["stale"]})
        if first:
            s = f"{c.get('name')}: {first.get('proven')} of {first.get('total')} proven"
            if first.get("live_waiting"):
                s += f", {first.get('live_waiting')} live waiting on your click-through"
            if first.get("stale"):
                s += f" (checklist last updated {first.get('updated')})"
            lines.append(s + ".")
        else:
            lines.append(f"{c.get('name')}: no checklist yet.")
        if c.get("unconfirmed"):
            lines.append(f"{c.get('name')}: {len(c['unconfirmed'])} handoff note(s) not confirmed yet.")
    if b["review_waiting"]:
        lines.append(f"Review room: {b['review_waiting']} waiting on you.")
    if not b["lanes"]:
        lines.append("The status board has no reading yet (STATUS_BOARD off, or the Aurora hasn't reported).")
    base = (public_url or "").rstrip("/")
    return {"lanes": lanes, "briefing_lines": lines, "board_link": f"{base}/#status", "factory_link": f"{base}/"}


def brea_lines(conn) -> list[str]:
    """For Factory Brea's own short summary (brea.SUMMARY_SOURCES). Only while STATUS_BOARD is on."""
    if not switches.is_on(conn, "STATUS_BOARD"):
        return []
    s = summary(conn)
    due = [i for i in items(conn) if i["state"] != "done" and i["date"] <= (today_toronto() + timedelta(days=7)).isoformat()]
    return ["Status board: " + l for l in s["briefing_lines"]] + \
           [f"Date {i['date']} ({i['lane']}, {i['state'].replace('_', ' ')}): {i['what']}" for i in due[:15]]


def _fp(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def maybe_send(conn, public_url: str = "", now: datetime | None = None) -> list[str]:
    """Status summary + calendar dates to Brea 3: only with STATUS_BOARD and ALERTS_TO_BREA on, only when changed,
    at most every 15 minutes. Returns the kinds queued."""
    if not (switches.is_on(conn, "STATUS_BOARD") and switches.is_on(conn, "ALERTS_TO_BREA")):
        return []
    now = now or datetime.now(timezone.utc)
    sent = []
    s = summary(conn, public_url)
    cal = [{"date": i["date"], "what": i["what"], "lane": i["lane"], "state": i["state"]} for i in items(conn)
           if i["state"] != "done" and i["dee"]]
    for kind, payload in (("status.summary", s), ("calendar.dates", {"dates": cal})):
        fp = _fp(payload if kind == "calendar.dates" else {**payload, "lanes": [{**l, "checked_at": None} for l in payload["lanes"]]})
        last = conn.execute("SELECT fingerprint, at FROM board_sent WHERE kind = %s", (kind,)).fetchone()
        if last and (last["fingerprint"] == fp or (now - last["at"]).total_seconds() < 15 * 60):
            continue
        stamp = now.strftime("%Y-%m-%dT%H:%M")
        if alerts.emit(conn, f"fsb-{kind.split('.')[0]}-{stamp}", kind, "fyi",
                       "Where every lane stands." if kind == "status.summary" else "Dates for Dee's calendar.",
                       payload, extra=payload):
            conn.execute("INSERT INTO board_sent (kind, fingerprint, at) VALUES (%s, %s, %s) ON CONFLICT (kind)"
                         " DO UPDATE SET fingerprint = excluded.fingerprint, at = excluded.at", (kind, fp, now))
            sent.append(kind)
    return sent
