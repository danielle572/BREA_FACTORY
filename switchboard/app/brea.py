"""BREA'S BRAIN IN THE FACTORY (Stage 1, Dee Dec 13; design BREA_BRAIN_AND_SUPPORT_DESIGN.html Part A).

- ARCHITECT off (the default): she says so politely and offers the Review room or today's summary. No model is called,
  nothing is stored.
- ARCHITECT on: her brain wakes only when Dee talks to her (bubble, Dee's office, typed or by voice).
  Sonnet 5.5 for everyday talk. Opus 5.5 only when Dee asks for deeper talk ("think it through properly"); she says
  when she switches, and goes back when Dee says "back to normal".
- She reads the short summary + her persona every time, and looks more up only when needed, read-only: the activity
  log, one named file through the file room (deny list), the idea pad; with BREA_SEES_ALL on (Dec 17) also the Review
  room in full, status board, calendar, switches and marketing queue (brea_sight.py). Her only "write" tool is
  send_to_review_room.
- One monthly cap (architect_monthly_cap_usd, $40 by Dee's choice): Dee's talk stops at the cap less the $10 support
  reserve; one heads-up at 80%. The chat itself is not saved; the activity log gets the cost, never the words.
- With Dee: brea_persona.md (the same Brea as Brea 3, swearing included). Customers: brea_support_persona.md only
  (support_persona()); nothing here ever hands a customer Dee's persona."""
import re
from pathlib import Path

from app import activity, alerts, approvals, architect, hardrule, switches

PERSONA_FILE = Path(__file__).with_name("brea_persona.md")
SUPPORT_PERSONA_FILE = Path(__file__).with_name("brea_support_persona.md")
MAX_MESSAGE, MAX_TURNS, MAX_ROUNDS = 4000, 12, 5
EVERYDAY, DEEP = architect.SONNET, architect.MODEL
FILE_CHARS = 30_000
OFF_REPLY = ("My brain switch is off right now, Danny, so I can't think things through with you here yet. "
             "I can take you to the Review room, or show you today's summary.")

DEEP_ON = re.compile(r"\b(think (it|this|that) through|think (it |this )?(deeper|harder)|deeper talk|go deep(er)?|"
                     r"use opus|properly think)\b", re.I)
DEEP_OFF = re.compile(r"\b(back to (normal|everyday|sonnet|usual)|enough deep|stop thinking deep|quick answers? again)\b",
                      re.I)

# Extra lines for "the short summary": the status board adds its lane lines and the week's dates (Stage 2).
SUMMARY_SOURCES: list = []


def _board_lines(conn) -> list[str]:
    from app import board
    return board.brea_lines(conn)


SUMMARY_SOURCES.append(_board_lines)


def _switch_lines(conn) -> list[str]:
    from app import switch_talk
    return switch_talk.summary_lines(conn)


SUMMARY_SOURCES.insert(0, _switch_lines)               # Stage A (Dec 15): every switch, and what isn't connected yet

TOOLS = [
    {"name": "read_activity", "description": "Read the Factory's most recent activity log lines (who did what, when). "
     "Read-only.", "input_schema": {"type": "object", "properties": {"limit": {"type": "integer", "minimum": 1,
                                                                                "maximum": 60}}}},
    {"name": "read_file", "description": "Read ONE named text file (a spec, the decision log, a handoff, a checklist) "
     "from a lane folder, read-only, through the file room. Never .env, keys or secrets (refused). Use lane "
     "'EMPIRE_COMMAND' for the empire's shared files, 'BREA_FACTORY' for the Factory's own build notes. Add find= "
     "to get only the parts about one topic (cheaper for big files like STATUS.md).", "input_schema": {
         "type": "object", "required": ["lane", "path"],
         "properties": {"lane": {"type": "string"}, "path": {"type": "string", "description": "e.g. decisions/DECISION_LOG.md"},
                        "find": {"type": "string", "description": "only the parts mentioning this word, e.g. Buffer"}}}},
    {"name": "search_ideas", "description": "Search Danny's idea pad (newest first). Read-only.",
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}}},
    {"name": "send_to_review_room", "description": "Your ONLY way to make something: put a draft or proposal in the "
     "Review room, where it waits for Danny's tap. It does nothing else.", "input_schema": {
         "type": "object", "required": ["title", "summary"],
         "properties": {"title": {"type": "string"}, "summary": {"type": "string"},
                        "draft": {"type": "string", "description": "the full draft text, if any"}}}},
]


def _read(path: Path) -> str:
    return re.sub(r"<!--.*?-->", "", path.read_text(encoding="utf-8"), flags=re.S).strip()


def persona() -> str:
    return _read(PERSONA_FILE)


def support_persona() -> str:
    return _read(SUPPORT_PERSONA_FILE)


def _call(api_key: str, system, messages: list[dict], model: str = EVERYDAY, tools=None, deep: bool = False):
    import anthropic                                        # loaded only when the switch is on and a call is allowed
    client = anthropic.Anthropic(api_key=api_key)
    kw = dict(model=model, max_tokens=8000 if deep else 2000, system=system, messages=messages)
    if tools:
        kw["tools"] = tools
    extras = dict(betas=["server-side-fallback-2026-07-01"], extra_body={"fallbacks": "default"},
                  output_config={"effort": "medium" if deep else "low"})
    if deep:
        extras["thinking"] = {"type": "adaptive"}
    try:
        return client.beta.messages.create(**kw, **extras)
    except anthropic.BadRequestError:                       # an extra this model doesn't take: once more, plain
        return client.beta.messages.create(**kw)


def turns(history, message: str) -> list[dict]:
    """Only plain user / assistant text, strictly alternating, starting with Danny, ending with the new message."""
    out: list[dict] = []
    for h in (history or [])[-MAX_TURNS:]:
        role = h.get("role") if isinstance(h, dict) else None
        text = str(h.get("text") or "").strip()[:MAX_MESSAGE] if role in ("user", "assistant") else ""
        if text and (out or role == "user"):
            if out and out[-1]["role"] == role:
                out[-1]["content"] += "\n" + text
            else:
                out.append({"role": role, "content": text})
    if out and out[-1]["role"] == "user":
        out.pop()
    return out + [{"role": "user", "content": message}]


def short_summary(conn) -> list[str]:
    lines = list(alerts.daily_summary(conn)["lines"])
    for fn in SUMMARY_SOURCES:
        try:
            lines += fn(conn)
        except Exception:                                   # a summary source never stops her talking
            lines.append("(One part of the summary couldn't be read just now.)")
    return lines


def _block(b) -> dict:
    if hasattr(b, "model_dump"):
        return b.model_dump(exclude_none=True)
    if getattr(b, "type", "") == "tool_use":
        return {"type": "tool_use", "id": b.id, "name": b.name, "input": b.input}
    return {"type": "text", "text": getattr(b, "text", "")}


def _find(text: str, word: str, around: int = 6, cap: int = 12_000) -> str:
    """Only the parts of a file that mention a word (with a few lines around each), in order."""
    lines, keep = text.splitlines(), set()
    for i, l in enumerate(lines):
        if word.lower() in l.lower():
            keep.update(range(max(0, i - around), min(len(lines), i + around + 1)))
    if not keep:
        return f"Nothing in this file mentions '{word}'."
    out, last = [], -2
    for i in sorted(keep):
        if i != last + 1:
            out.append("…")
        out.append(lines[i])
        last = i
    return "\n".join(out)[:cap]


def _gap(conn, what: str, why: str) -> str:
    """Couldn't read it: plain words for her, and (BREA_SEES_ALL on) a line on Brea's gaps list for Dee."""
    from app import brea_sight
    if brea_sight.on(conn):
        brea_sight.log_gap(conn, what, why)
    return f"CAN'T SEE: {what}. Why: {why}. Tell Danny exactly that; don't guess."


def run_tool(conn, name: str, args: dict, actor: str, read_file=None, io: dict | None = None) -> tuple[str, int | None]:
    """(result text for her, review item id if one was made). Everything except send_to_review_room is read-only."""
    args = args if isinstance(args, dict) else {}
    if hardrule.is_forbidden(args)[0]:
        return "Refused: that names a key, password, credential or .env file. Never touched.", None
    from app import brea_sight
    if name in brea_sight.NAMES:                            # Dec 17: read what Dee sees (BREA_SEES_ALL), read-only
        return brea_sight.run(conn, name, args, io), None
    if name == "read_activity":
        try:
            n = max(1, min(int(args.get("limit") or 20), 60))
        except (TypeError, ValueError):
            n = 20
        rows = activity.recent(conn, n)
        return "\n".join(f"{str(r.get('at'))[:16]} · {r.get('actor')} · {r.get('kind')} · {r.get('subject') or ''}" for r in rows) \
            or "The activity log is empty.", None
    if name == "search_ideas":
        from app import ideas
        found = ideas.search(conn, str(args.get("query") or ""), limit=20)
        return "\n".join(f"#{i['id']} ({str(i['created_at'])[:16]}): {i['text']}" for i in found) or "No ideas match.", None
    if name == "read_file":
        where = f"{args.get('lane') or '?'}/{args.get('path') or '?'}"
        if read_file is None:
            return _gap(conn, f"the file {where}", "the file room isn't reachable from here"), None
        try:
            text = read_file(str(args.get("lane") or ""), str(args.get("path") or ""))
        except switches.SwitchOff as e:
            return _gap(conn, f"the file {where}", f"the {e.key} switch is off"), None
        except Exception as e:
            why = str(getattr(e, "detail", None) or getattr(e, "message", None) or type(e).__name__)
            return _gap(conn, f"the file {where}", why), None
        find = str(args.get("find") or "").strip()
        if find:                                            # one topic only: keeps a big file (e.g. STATUS.md) cheap
            text = _find(text, find)
        return text[:FILE_CHARS] + ("\n…(cut here)" if len(text) > FILE_CHARS else ""), None
    if name == "send_to_review_room":
        title = str(args.get("title") or "").strip()[:200] or "A draft from Brea"
        summary = str(args.get("summary") or "").strip()[:2000] or title
        draft = str(args.get("draft") or "")[:20000]
        aid = approvals.create(conn, "approve", "brea_draft", None, title, summary, {"draft": draft} if draft else {},
                               changes_code=False, created_by="brea")
        return f"Put in the Review room as item {aid}. It waits for Danny's tap.", aid
    return "No such tool.", None


def chat(conn, cfg, message: str, history, actor: str, caller=None, deep: bool = False, read_file=None,
         voice: bool = False, item: int | None = None, screen: dict | None = None, io: dict | None = None) -> dict:
    if not switches.is_on(conn, "ARCHITECT"):
        return {"off": True, "reply": OFF_REPLY, "offers": ["approvals", "summary"]}
    message = (message or "").strip()
    if not message:
        raise architect.ArchitectError(400, "Type something first.")
    if len(message) > MAX_MESSAGE:
        raise architect.ArchitectError(413, "That's long for a chat. Put it in the idea pad or hand it over as a spec.")
    msgs = turns(history, message)
    if hardrule.is_forbidden([m["content"] for m in msgs if m["role"] == "user"])[0]:
        return {"off": False, "offers": [], "deep": deep, "reply": "That mentions a key, a password or a .env file, "
                "Danny. I don't touch those and I didn't send it anywhere. Say it without that part."}
    ok, why = architect.talk_allowed(conn)
    if not ok:
        return {"off": False, "offers": ["approvals", "summary"], "deep": deep, "capped": True, "reply": why}
    if not cfg.anthropic_api_key and caller is None:
        raise architect.ArchitectError(503, "ANTHROPIC_API_KEY isn't set on the switchboard.")

    was = bool(deep)
    if DEEP_OFF.search(message):
        deep = False
    elif DEEP_ON.search(message):
        deep = True
    model = DEEP if deep else EVERYDAY
    switched = ("Switching to Opus for this, Danny. I'll think it through properly. " if deep and not was else
                "Back to everyday me (Sonnet). " if was and not deep else "")
    rules = persona() + ("\n\nShe is talking to you by VOICE: answer in a few short spoken sentences, no lists, no "
                         "markdown." if voice else "")
    facts = "\n".join("- " + l for l in short_summary(conn))
    from app import brea_sight
    sees = brea_sight.on(conn)
    if sees:
        from app import brea_knows
        k = brea_knows.current(conn)
        rules += "\n\n" + brea_sight.RULES + "\n\n" + (k["text"] if k else
                                                         "WHAT YOU ALREADY KNOW: not built yet; look things up.")
    system = [{"type": "text", "text": rules, "cache_control": {"type": "ephemeral"}},
              {"type": "text", "text": "**The short summary (the Factory's records right now; facts you may use)**\n" + facts}]
    if sees and item:                                       # "Ask Brea about this" on a Review room item
        system.append({"type": "text", "text": "**Danny opened you from this Review room item (read_review_item with "
                       "part=N for one part in full):**\n" + brea_sight.review_item(conn, item)})
    if sees and screen:                                     # which screen (and panel) Danny has open right now
        system.append({"type": "text", "text": brea_sight.screen_context(conn, screen)})
    io = {**(io or {}), "cfg": cfg, "caller": caller}
    tools = TOOLS + brea_sight.tools(conn)
    call = caller or _call
    cost, made, resp = 0.0, [], None
    for _ in range(MAX_ROUNDS):
        resp = call(cfg.anthropic_api_key, system, msgs, model=model, tools=tools, deep=deep)
        cost += architect.record_cost(conn, resp, model, "deep" if deep else "talk")
        if getattr(resp, "stop_reason", None) != "tool_use":
            break
        msgs = msgs + [{"role": "assistant", "content": [_block(b) for b in resp.content]}]
        results = []
        for b in resp.content:
            if getattr(b, "type", "") != "tool_use":
                continue
            out, aid = run_tool(conn, b.name, b.input, actor, read_file, io)
            if aid:
                made.append(aid)
            activity.log(conn, "brea", "brea.sent_to_review" if aid else "brea.looked", "brea", tool=b.name)
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
        msgs.append({"role": "user", "content": results})
        if not architect.talk_allowed(conn)[0]:
            break
    text = "".join(getattr(b, "text", "") for b in (resp.content if resp else []) if getattr(b, "type", "") == "text").strip()
    if getattr(resp, "stop_reason", None) == "refusal" or not text:
        text = "I've put it in the Review room, Danny." if made else "I can't help with that one, Danny."
    from app import switch_talk
    text = switch_talk.guard(conn, message, text)          # off / not connected is said plainly, first
    warn = architect.warning_once(conn)
    activity.log(conn, actor, "brea.chat", "brea", usd=round(cost, 4), model=model, voice=voice)      # never the words
    return {"off": False, "reply": switched + text + (("\n\n" + warn) if warn else ""), "offers": [],
            "usd": round(cost, 4), "deep": deep, "model": model, "review_items": made}
