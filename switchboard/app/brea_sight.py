"""BREA SEES WHAT DEE SEES (Dee, Dec 17). Switch BREA_SEES_ALL (born OFF), "Brea: can read the Review room, status board,
calendar and switches".

Rule: anything Dee can see on a Factory screen, Dee's Brea can READ. Read-only: nothing here approves, rejects,
changes a switch, a date or a post, or writes anything except Brea's own "gaps" list. Each reader follows the same
switch as the screen it mirrors (Review room = REVIEW, status board and calendar = STATUS_BOARD, marketing queue =
MARKETING); the switches list is always readable (names and on/off only).

Where things live (checked Dec 17):
- Review room items: online, in the approvals table, with their full content (e.g. item 2 holds the full text of the
  5 checklist drafts in details.drafts, sent by the Aurora agent).
- Status board + calendar: online, the Aurora agent's latest reading (board_readings) plus Dee's date changes. A
  lane's checklist TEXT stays on the Aurora: Brea reads it through the file room (read_file; FILE_ROOM on, deny list),
  the same safe way Dee's file room does. Never .env, keys or secrets.
- Switches and the marketing queue: online tables.

When Brea can't reach something she says exactly what and why (never a guess) and it goes on "Brea's gaps"
(brea_gaps), which Dee can open from Brea's panel. Long items come back as an outline first (headings, counts and the
questions for Dee) and one part at a time on request, so a big item never eats the monthly cap.

NEVER for customers: support_chat.py has its own tool list and persona; these tools are only ever offered by
brea.chat (Dee's own Brea, signed in as the owner)."""
import json
import re
from datetime import timedelta

from app import approvals, switches

SWITCH = "BREA_SEES_ALL"
FULL_CAP = 24_000          # characters: an item longer than this comes back as an outline first
PART_CAP = 30_000          # one part in full
DETAILS_CAP = 4_000

TOOLS = [
    {"name": "read_review_room", "description": "List Review room items Danny can see: waiting ones, past ones (decided), "
     "or all. Read-only. Gives id, status, type, title, who made it and when.", "input_schema": {
         "type": "object", "properties": {"which": {"type": "string", "enum": ["waiting", "past", "all"]},
                                          "limit": {"type": "integer", "minimum": 1, "maximum": 50}}}},
    {"name": "read_review_item", "description": "Read ONE Review room item in full, exactly as Danny sees it: title, Brea's "
     "summary, status, the draft or drafts (attachments) and details. Long items come back as an outline first; ask "
     "again with part=N for one attachment in full. Read-only: you can never approve or reject.", "input_schema": {
         "type": "object", "required": ["id"], "properties": {"id": {"type": "integer"},
                                                              "part": {"type": "integer", "minimum": 1}}}},
    {"name": "read_status_board", "description": "The status board: each lane's checklist bars (proven, live waiting, "
     "total), what's waiting on Danny, unconfirmed handoff notes, and when the Aurora last read it. A checklist's own "
     "text: read_file with the lane and file it names.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "read_calendar", "description": "The calendar / timeline: dated items with their state (done, on track, "
     "behind) and owner.", "input_schema": {"type": "object", "properties": {
         "days_back": {"type": "integer", "minimum": 0, "maximum": 60},
         "days_ahead": {"type": "integer", "minimum": 0, "maximum": 120}}}},
    {"name": "read_switches", "description": "Every Factory switch: name and on/off only. Read-only (you can never "
     "change one).", "input_schema": {"type": "object", "properties": {}}},
    {"name": "read_marketing_queue", "description": "The marketing posts: planned time, theme, type, status, and the "
     "posting queue's state (in the Factory, posted, held, failed) with the reason.", "input_schema": {
         "type": "object", "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 40}}}},
    {"name": "note_gap", "description": "Use when you could NOT see something Danny asked about: say exactly what and why. "
     "It goes on Brea's gaps list for Danny. Never guess instead.", "input_schema": {
         "type": "object", "required": ["what", "why"],
         "properties": {"what": {"type": "string"}, "why": {"type": "string"}}}},
]
NAMES = {t["name"] for t in TOOLS}
RULES = ("You can READ what Danny sees in the Factory: the Review room (read_review_room, read_review_item), the status "
         "board (read_status_board), the calendar (read_calendar), the switches (read_switches) and the marketing queue "
         "(read_marketing_queue). Look things up before answering about them. You can never approve, reject, change a "
         "switch or edit anything. If a tool says you can't see something, tell Danny exactly what you couldn't reach "
         "and why, in one plain line, and never fill the gap with a guess.")


def on(conn) -> bool:
    return switches.is_on(conn, SWITCH)


def tools(conn) -> list[dict]:
    return TOOLS if on(conn) else []


# ── Brea's gaps ─────────────────────────────────────────────────────────────────────────────────────────────────────
def log_gap(conn, what: str, why: str) -> None:
    what, why = str(what or "").strip()[:300], str(why or "").strip()[:300]
    if not what:
        return
    if conn.execute("SELECT 1 FROM brea_gaps WHERE what = %s AND why = %s AND at > now() - interval '1 day'",
                    (what, why)).fetchone():
        return
    conn.execute("INSERT INTO brea_gaps (what, why) VALUES (%s, %s)", (what, why))


def gaps(conn, limit: int = 50) -> list[dict]:
    return conn.execute("SELECT id, at, what, why FROM brea_gaps ORDER BY at DESC LIMIT %s", (limit,)).fetchall()


def _cant(conn, what: str, why: str) -> str:
    log_gap(conn, what, why)
    return f"CAN'T SEE: {what}. Why: {why}. Tell Danny exactly that; don't guess."


# ── the readers ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _when(v) -> str:
    return str(v)[:16] if v else "-"


def review_room(conn, which: str = "waiting", limit: int = 20) -> str:
    if not switches.is_on(conn, "REVIEW"):
        return _cant(conn, "the Review room", "the REVIEW switch is off, so Danny can't see it either")
    where = {"waiting": "status IN ('pending', 'waiting_tap')", "past": "status IN ('approved', 'rejected')"}.get(which, "TRUE")
    rows = conn.execute(f"SELECT id, status, subject_type, title, created_by, created_at, decided_at FROM approvals"
                        f" WHERE {where} ORDER BY id DESC LIMIT %s", (max(1, min(int(limit or 20), 50)),)).fetchall()
    if not rows:
        return f"No {which} items in the Review room."
    return "\n".join(f"#{r['id']} · {r['status']} · {r['subject_type']} · {r['title']} · from {r['created_by']} "
                     f"{_when(r['created_at'])}" + (f" · decided {_when(r['decided_at'])}" if r["decided_at"] else "")
                     for r in rows)


def _parts(details: dict) -> list[dict]:
    """The item's attachments, in the order Danny sees them."""
    out = []
    if details.get("draft"):
        out.append({"name": "The draft", "text": str(details["draft"])})
    for d in details.get("drafts") or []:
        if isinstance(d, dict):
            out.append({"name": f"{d.get('lane') or d.get('name')} ({d.get('name')})", "text": str(d.get("text") or "")})
    return out


def _outline(text: str) -> str:
    """Headings, line counts by state, and any questions section in full: enough to explain it, cheap to read."""
    lines = text.splitlines()
    heads = [l.strip() for l in lines if l.startswith("#")]
    count = {w: len(re.findall(rf"^- \[[ x]\] \*\*{w}", text, re.M)) for w in ("specced", "built", "proven live")}
    q = re.search(r"^##+ *Questions?[^\n]*\n(.*?)(?=^##+ |\Z)", text, re.M | re.S)
    out = [f"  {len(lines)} lines · {count['specced']} specced, {count['built']} built, {count['proven live']} proven live"]
    out += ["  " + h for h in heads[:25]]
    if q:
        out.append("  Questions for Danny:\n" + "\n".join("    " + l for l in q.group(1).strip().splitlines()[:20]))
    return "\n".join(out)


def review_item(conn, item_id, part: int | None = None) -> str:
    if not switches.is_on(conn, "REVIEW"):
        return _cant(conn, f"Review room item {item_id}", "the REVIEW switch is off, so Danny can't see it either")
    try:
        a = approvals.get(conn, int(item_id))
    except (TypeError, ValueError):
        a = None
    if not a:
        return _cant(conn, f"Review room item {item_id}", "there's no item with that number")
    details = dict(a.get("details") or {})
    parts = _parts(details)
    if part:
        if not 1 <= int(part) <= len(parts):
            return f"Item {a['id']} has {len(parts)} part(s); there's no part {part}."
        p = parts[int(part) - 1]
        t = p["text"]
        return (f"Item {a['id']}, part {part} of {len(parts)}: {p['name']}\n\n{t[:PART_CAP]}"
                + ("\n…(cut here: the rest is in the file room)" if len(t) > PART_CAP else ""))
    head = (f"Review room item {a['id']} · {a['status']} · {a['subject_type']} · made by {a['created_by']} "
            f"{_when(a['created_at'])}" + (f" · decided {_when(a.get('decided_at'))} by {a.get('decided_by')}"
                                           if a.get("decided_at") else "") +
            f"\nTitle: {a['title']}\nBrea's summary: {a['summary']}\nRead-back: {a.get('readback') or ''}")
    rest = {k: v for k, v in details.items() if k not in ("draft", "drafts", "fingerprint")}
    extra = ("\nDetails: " + json.dumps(rest, default=str)[:DETAILS_CAP]) if rest else ""
    total = sum(len(p["text"]) for p in parts)
    if total <= FULL_CAP:
        body = "".join(f"\n\n=== Part {i} of {len(parts)}: {p['name']} ===\n{p['text']}" for i, p in enumerate(parts, 1))
        return head + extra + body
    body = "".join(f"\n\nPart {i} of {len(parts)}: {p['name']}\n{_outline(p['text'])}" for i, p in enumerate(parts, 1))
    return (head + extra + f"\n\n(It's long: {total:,} characters in {len(parts)} parts, so here is an outline of each. "
            "Ask with part=N for one in full.)" + body)


def status_board(conn) -> str:
    from app import board
    if not switches.is_on(conn, "STATUS_BOARD"):
        return _cant(conn, "the status board", "the STATUS_BOARD switch is off, so Danny can't see it either")
    b = board.board(conn)
    if not b["lanes"]:
        return _cant(conn, "the status board", "the Aurora agent hasn't sent a reading yet")
    out = [f"Read by the Aurora at {_when(b.get('agent_read_at'))}" + (" (STALE: older than it should be)" if b["stale"]
                                                                          else "") + f" · Review room waiting: {b['review_waiting']}"]
    for c in b["lanes"]:
        out.append(f"\n{c.get('name')} (lane key {c.get('key')}, folder {c.get('folder') or '-'})")
        for bar in c.get("bars") or []:
            out.append(f"  checklist {bar.get('file')}: {bar.get('proven')} of {bar.get('total')} proven, "
                       f"{bar.get('live_waiting') or 0} live waiting on Danny's click-through, updated {bar.get('updated')}"
                       + (" (stale)" if bar.get("stale") else ""))
        if not c.get("bars"):
            out.append("  no approved checklist yet")
        for w in (c.get("waiting_on_dee") or [])[:8]:
            out.append(f"  waiting on Danny: {w.get('line')} ({w.get('file')})")
        for n in (c.get("unconfirmed") or [])[:6]:
            out.append(f"  handoff note not confirmed yet: {n.get('title')}")
    return "\n".join(out)


def calendar(conn, days_back: int = 7, days_ahead: int = 45) -> str:
    from app import board
    if not switches.is_on(conn, "STATUS_BOARD"):
        return _cant(conn, "the calendar", "the STATUS_BOARD switch is off, so Danny can't see it either")
    today = board.today_toronto()
    lo = (today - timedelta(days=int(days_back if days_back is not None else 7))).isoformat()
    hi = (today + timedelta(days=int(days_ahead if days_ahead is not None else 45))).isoformat()
    its = [i for i in board.items(conn, today) if lo <= i["date"] <= hi or i["state"] == "behind"]
    if not its:
        return f"Nothing on the calendar between {lo} and {hi}."
    return f"Today (Toronto): {today}\n" + "\n".join(
        f"{i['date']} · {i['state'].replace('_', ' ')} · {i['lane'] or 'Empire'} · {i['what']}"
        + (f" · owner {i['owner']}" if i.get("owner") else "") + (f" · moved from {i['was']}" if i.get("was") else "")
        for i in its[:80])


def switch_list(conn) -> str:
    st = switches.all_states(conn)
    return "\n".join(f"{k}: {'ON' if v['on'] else 'off'}" for k, v in st.items())


def marketing_queue(conn, limit: int = 20) -> str:
    if not switches.is_on(conn, "MARKETING"):
        return _cant(conn, "the marketing queue", "the MARKETING switch is off, so Danny can't see it either")
    rows = conn.execute(
        "SELECT p.id, p.planned_at, p.theme, p.status, v.post_type, left(v.caption, 120) AS caption, q.state AS queue,"
        " q.last_error, q.tries FROM mkt_posts p LEFT JOIN mkt_versions v ON v.post_id = p.id AND v.number = p.current_version"
        " LEFT JOIN mkt_queue q ON q.post_id = p.id ORDER BY p.planned_at DESC LIMIT %s",
        (max(1, min(int(limit or 20), 40)),)).fetchall()
    if not rows:
        return "No marketing posts yet."
    return "\n".join(f"post {r['id']} · {_when(r['planned_at'])} · {r['theme']} · {r['post_type']} · {r['status']}"
                     + (f" · queue: {r['queue']} (tries {r['tries']})" if r["queue"] else " · not approved yet")
                     + (f" · reason: {r['last_error']}" if r["last_error"] else "") + f"\n    “{r['caption']}”"
                     for r in rows)


def run(conn, name: str, args: dict) -> str:
    """One read tool. Everything here is read-only except note_gap (Brea's own gaps list)."""
    if not on(conn):
        return _cant(conn, "that screen", "the BREA_SEES_ALL switch is off")
    args = args if isinstance(args, dict) else {}
    try:
        if name == "read_review_room":
            return review_room(conn, str(args.get("which") or "waiting"), args.get("limit") or 20)
        if name == "read_review_item":
            return review_item(conn, args.get("id"), args.get("part"))
        if name == "read_status_board":
            return status_board(conn)
        if name == "read_calendar":
            return calendar(conn, args.get("days_back", 7), args.get("days_ahead", 45))
        if name == "read_switches":
            return switch_list(conn)
        if name == "read_marketing_queue":
            return marketing_queue(conn, args.get("limit") or 20)
        if name == "note_gap":
            log_gap(conn, args.get("what"), args.get("why"))
            return "Noted on Brea's gaps list for Danny."
    except (TypeError, ValueError):
        return "That question didn't have the right shape (a number where a number goes)."
    return "No such tool."
