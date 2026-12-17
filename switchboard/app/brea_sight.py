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

from app import approvals, brea_explain, switches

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
    {"name": "explain_switch", "description": "Explain one Factory switch in plain English: what turning it on does, what "
     "it needs first, and whether it's safe to turn on now (checked against the real records).", "input_schema": {
         "type": "object", "required": ["name"], "properties": {"name": {"type": "string", "description": "e.g. ALERTS_TO_BREA"}}}},
    {"name": "read_overnight", "description": "What happened in the Factory since yesterday evening (or the last N hours): "
     "the daily summary lines and the activity log grouped into plain lines.", "input_schema": {
         "type": "object", "properties": {"hours": {"type": "integer", "minimum": 1, "maximum": 72}}}},
    {"name": "list_files", "description": "List one folder through the file room (read-only), to find a file to read_file. "
     "Lanes include EMPIRE_COMMAND (STATUS.md, EMPIRE_MAP.md, MASTER_CHAT_CATCHUP.md, decisions/, handoffs/, checklists/) "
     "and BREA_FACTORY (switchboard/BUILD_PROGRESS.md, switchboard/ENV_VARIABLES.md: names only).", "input_schema": {
         "type": "object", "required": ["lane"], "properties": {"lane": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "describe_design", "description": "A plain-text description of one design room picture (png/jpg/webp), made "
     "once and saved. Use the lane and path the design room lists.", "input_schema": {
         "type": "object", "required": ["lane", "path"], "properties": {"lane": {"type": "string"}, "path": {"type": "string"}}}},
    {"name": "note_gap", "description": "Use when you could NOT see something Danny asked about: say exactly what and why. "
     "It goes on Brea's gaps list for Danny. Never guess instead.", "input_schema": {
         "type": "object", "required": ["what", "why"],
         "properties": {"what": {"type": "string"}, "why": {"type": "string"}}}},
]
NAMES = {t["name"] for t in TOOLS}
RULES = ("You can READ what Danny sees in the Factory: the Review room (read_review_room, read_review_item), the status "
         "board (read_status_board), the calendar (read_calendar), the switches (read_switches, explain_switch), the "
         "marketing queue (read_marketing_queue), what happened overnight (read_overnight), the empire's and the Factory's "
         "own files (list_files, read_file with find= for one topic) and the design room pictures (describe_design). "
         "Start from WHAT YOU ALREADY KNOW, then look things up before answering. Explain in plain English: what a thing "
         "is, why it needs Danny, and what each choice changes. You can never approve, reject, change a switch or edit "
         "anything. If a tool says you can't see something, tell Danny exactly what you couldn't reach and why, in one "
         "plain line, and never fill the gap with a guess.")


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
    rows = conn.execute(f"SELECT id, status, subject_type, title, created_by, created_at, decided_at, changes_code"
                        f" FROM approvals WHERE {where} ORDER BY id DESC LIMIT %s",
                        (max(1, min(int(limit or 20), 50)),)).fetchall()
    if not rows:
        return f"No {which} items in the Review room."
    from app import brea_explain
    return "\n".join(f"#{r['id']} · {r['status']} · {r['subject_type']} · {r['title']} · from {r['created_by']} "
                     f"{_when(r['created_at'])}" + (f" · decided {_when(r['decided_at'])}" if r["decided_at"] else "")
                     + f"\n    why it needs Danny: {brea_explain.item(r)['why']}" for r in rows)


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
            f"\nTitle: {a['title']}\nBrea's summary: {a['summary']}\nRead-back: {a.get('readback') or ''}"
            f"\nIn plain English: {brea_explain.item_text(a)}")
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
        for m in (c.get("commits") or [])[:5]:
            out.append(f"  commit {m.get('sha')} {str(m.get('at'))[:16]}: {m.get('subject')}")
        for ch in (c.get("chats") or [])[:3]:
            out.append(f"  chat '{ch.get('name')}' ({ch.get('status')})")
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


def overnight(conn, hours: int = 14) -> str:
    from app import activity, alerts
    hours = max(1, min(int(hours or 14), 72))
    lines = [f"Since {hours} hours ago:"] + ["- " + l for l in alerts.daily_summary(conn)["lines"]]
    rows = conn.execute("SELECT kind, count(*) AS n, max(at) AS last FROM activity_log WHERE at > now() - %s::interval"
                        " GROUP BY kind ORDER BY n DESC LIMIT 25", (f"{hours} hours",)).fetchall()
    if rows:
        lines.append("Activity, by kind (count, latest): " + "; ".join(f"{r['kind']} x{r['n']} ({_when(r['last'])})"
                                                                     for r in rows))
    else:
        lines.append("No activity logged in that time.")
    return "\n".join(lines)


def list_files(conn, args: dict, io: dict) -> str:
    lane, path = str(args.get("lane") or ""), str(args.get("path") or "")
    if not io.get("list"):
        return _cant(conn, f"the folder {lane}/{path}", "the file room isn't reachable from here")
    try:
        entries = io["list"](lane, path)
    except switches.SwitchOff as e:
        return _cant(conn, f"the folder {lane}/{path}", f"the {e.key} switch is off")
    except Exception as e:
        return _cant(conn, f"the folder {lane}/{path}", str(getattr(e, "detail", None) or type(e).__name__))
    return "\n".join(("[folder] " if e.get("dir") else "") + str(e.get("name")) for e in entries[:200]) or "Empty folder."


IMAGE = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def describe_design(conn, args: dict, io: dict) -> str:
    """A saved description of one design picture: made once per fingerprint with the everyday model (inside the cap)."""
    import base64
    import hashlib
    from pathlib import PurePosixPath
    lane, path = str(args.get("lane") or ""), str(args.get("path") or "")
    kind = IMAGE.get(PurePosixPath(path).suffix.lower())
    if not kind:
        return f"{path} isn't a picture (png, jpg or webp). If it's a page or a spec, read it with read_file."
    if not io.get("bytes"):
        return _cant(conn, f"the picture {lane}/{path}", "the file room isn't reachable from here")
    try:
        data = io["bytes"](lane, path)
    except switches.SwitchOff as e:
        return _cant(conn, f"the picture {lane}/{path}", f"the {e.key} switch is off")
    except Exception as e:
        return _cant(conn, f"the picture {lane}/{path}", str(getattr(e, "detail", None) or type(e).__name__))
    if len(data) > 5 * 1024 * 1024:
        return _cant(conn, f"the picture {lane}/{path}", "it's over 5 MB")
    sha = hashlib.sha256(data).hexdigest()
    row = conn.execute("SELECT text FROM design_notes WHERE lane = %s AND path = %s AND sha256 = %s",
                       (lane, path, sha)).fetchone()
    if row:
        return f"(saved description) {row['text']}"
    from app import architect, brea
    ok, why = architect.talk_allowed(conn)
    if not ok:
        return _cant(conn, f"a description of {lane}/{path}", why)
    cfg, call = io.get("cfg"), io.get("caller") or brea._call
    msgs = [{"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": kind, "data": base64.b64encode(data).decode()}},
        {"type": "text", "text": "Describe this design for someone who can't see it, in under 120 words: what page or "
                                 "screen it is, the layout top to bottom, colours, fonts, buttons and any words on it."}]}]
    resp = call(getattr(cfg, "anthropic_api_key", ""), "You describe website and app designs plainly and exactly.", msgs,
                model=brea.EVERYDAY)
    architect.record_cost(conn, resp, brea.EVERYDAY, "talk")
    text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text").strip()[:1500]
    if not text:
        return _cant(conn, f"a description of {lane}/{path}", "the model gave no words")
    conn.execute("INSERT INTO design_notes (lane, path, sha256, text) VALUES (%s, %s, %s, %s) ON CONFLICT (lane, path)"
                 " DO UPDATE SET sha256 = EXCLUDED.sha256, text = EXCLUDED.text, made_at = now()", (lane, path, sha, text))
    return text


SCREENS = {"review": ("Review room", lambda c: review_room(c, "waiting", 10)),
           "marketing": ("Marketing wing", lambda c: marketing_queue(c, 8)),
           "floor": ("Main floor", None), "entrance": ("Entrance", None), "dock": ("Loading dock", None),
           "bay": ("Service bay", None), "bench": ("Workshop", None), "launcher": ("Launcher room", None),
           "office": ("Dee's office", lambda c: status_board(c)), "storage": ("File room", None),
           "vault": ("The Vault", None), "night": ("Night shift", None), "projects": ("Projects", None),
           "architect": ("Architect desk", None), "design": ("Design room", None)}


def screen_context(conn, screen: dict) -> str:
    """'Danny has <screen> open (and the <panel> panel)', plus that screen's own reading when it's cheap."""
    key = str((screen or {}).get("room") or "")
    name, reader = SCREENS.get(key, (str((screen or {}).get("name") or key or "an unknown screen")[:60], None))
    panel = " ".join(str((screen or {}).get("panel") or "").split())[:120]
    out = f"**Danny has the {name} screen open" + (f", with the panel '{panel}' showing" if panel else "") + \
          ".** When she says 'this' or 'here', she means that."
    if reader:
        try:
            out += f"\nWhat that screen shows right now:\n{reader(conn)[:4000]}"
        except Exception:
            out += "\n(Its contents couldn't be read just now.)"
    return out


def item_for_brea3(conn, cfg, signature: str | None, body: bytes) -> dict:
    """Brea 3 asks for ONE Review room item (Dee-only: Brea 3's Factory plug-in is on for Dee only). Signed with
    BREA3_TO_FACTORY_SECRET; read-only; ALERTS_TO_BREA and BREA_SEES_ALL must both be on."""
    import json as _json
    from app import signing
    switches.require(conn, "ALERTS_TO_BREA")
    switches.require(conn, SWITCH)
    signing.check(signature, body, cfg.brea3_to_factory_secret)
    try:
        ask = _json.loads(body)
        raw = str(ask.get("item") if isinstance(ask, dict) else "").strip().lower().lstrip("#").removeprefix("a")
        item_id = int(raw)
    except (ValueError, TypeError, AttributeError):
        raise approvals.Refused(400, "item must be a Review room item number, e.g. 12 or a12")
    a = approvals.get(conn, item_id)
    if not a:
        raise approvals.Refused(404, "no such item")
    from app import activity
    activity.log(conn, "brea3", "brea3.read_item", f"approval:{item_id}")
    e = brea_explain.item(a)
    return {"id": a["id"], "title": a["title"], "status": a["status"], "kind": a["subject_type"],
            "made_by": a["created_by"], "made_at": str(a["created_at"])[:16], "summary": a["summary"],
            "explain": e, "link": f"/r/a{a['id']}", "content": review_item(conn, item_id)[:12_000]}


def run(conn, name: str, args: dict, io: dict | None = None) -> str:
    """One read tool. Everything here is read-only except note_gap (Brea's own gaps list) and the saved design notes."""
    io = io or {}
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
        if name == "explain_switch":
            from app import brea_explain
            return brea_explain.switch(conn, args.get("name"))
        if name == "read_overnight":
            return overnight(conn, args.get("hours") or 14)
        if name == "list_files":
            return list_files(conn, args, io)
        if name == "describe_design":
            return describe_design(conn, args, io)
        if name == "note_gap":
            log_gap(conn, args.get("what"), args.get("why"))
            return "Noted on Brea's gaps list for Danny."
    except (TypeError, ValueError):
        return "That question didn't have the right shape (a number where a number goes)."
    return "No such tool."
