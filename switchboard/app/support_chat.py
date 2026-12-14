"""SUPPORT FROM ANYWHERE (Stage 5; design Part B). Customers (owners and their teams), never Dee's own chats.

Ways in:
  - the Support button inside each app (the plug-in): a signed 10-minute link /support/start?... naming the app, the
    business and the person, signed with that app's own SUPPORT_SECRET_<APP>. No password.
  - the "Support" link on the websites -> the Factory's own support page /support/ (runs on the Factory, so it stays up
    when the app is down): the owner types their business email or phone, a one-time code goes ONLY to the contact on
    file, and they land in their own business's chat.
  - the support email line (switch SUPPORT_EMAIL): mail to the support address is passed to /support/v1/email (signed
    with SUPPORT_EMAIL_SECRET); a known owner's address opens or updates their case and gets a reply with the page link.
The chat (switch SUPPORT_CHAT): Brea on Sonnet with the SUPPORT persona only (brea_support_persona.md; never Dee's), the
context of ONE business: its own case and messages, the help library's matching parts for its app, and that app's open
problems ("already being fixed"). Her tools: write_case (open or update this business's case), already_known (join a known
problem, so they hear when it's fixed), request_fix (a bench job for the app's lane: it waits in the Review room for
Dee's tap). Routine playbook fixes stay refused until Dee activates the playbook. One cap: support may use the whole cap
(the $10 reserve is for it); if even that is gone, the case is still written, the customer is told plainly, and Dee
gets a NEEDS YOU alert. No model is called then."""
import hashlib
import hmac
import json
import re
import secrets
import time

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app import activity, alerts, approvals, architect, benches, brea, notify, signing, support, switches, watchdog

COOKIE = "factory_support"
MAX_AGE = 2 * 3600
CODE_MIN = 10
LINK_MAX_S = 600
MAX_MESSAGE = 3000


class SupportError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def _ser(cfg):
    return URLSafeTimedSerializer(cfg.session_secret, salt="factory-support")


def session_cookie(cfg, business: str, name: str, app: str) -> str:
    return _ser(cfg).dumps({"b": business, "n": name[:80], "a": app})


def who(cfg, token: str | None) -> dict | None:
    if not token or not cfg.session_secret:
        return None
    try:
        return _ser(cfg).loads(token, max_age=MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None


# ── ways in ─────────────────────────────────────────────────────────────────────────────────────────────────────
def link_check(cfg, app: str, business: str, name: str, t: str, sig: str, now: float | None = None) -> None:
    """The plug-in's Support button: HMAC-SHA256(secret, "<app>|<business>|<name>|<t>"), at most 10 minutes old."""
    keys = cfg.support_secrets.get(app, [])
    try:
        age = (now or time.time()) - int(t)
    except ValueError:
        raise SupportError(401, "That support link isn't valid.")
    if not keys or not 0 <= age <= LINK_MAX_S:
        raise SupportError(401, "That support link has expired. Tap Support again in the app.")
    msg = f"{app}|{business}|{name}|{t}".encode()
    if not any(hmac.compare_digest(hmac.new(k.encode(), msg, hashlib.sha256).hexdigest(), sig or "") for k in keys):
        raise SupportError(401, "That support link isn't valid.")


def _norm_phone(s: str) -> str:
    return re.sub(r"\D", "", s or "")[-10:]


def find_contact(conn, contact: str) -> dict | None:
    c = (contact or "").strip().lower()
    if "@" in c:
        return conn.execute("SELECT * FROM support_contacts WHERE lower(email) = %s", (c,)).fetchone()
    p = _norm_phone(c)
    if len(p) < 7:
        return None
    for row in conn.execute("SELECT * FROM support_contacts WHERE phone <> ''").fetchall():
        if _norm_phone(row["phone"]) == p:
            return row
    return None


def send_code(conn, contact: str, sender=None) -> dict:
    """Always the same answer, found or not (nobody can test which contacts exist)."""
    switches.require(conn, "SUPPORT_CHAT")
    row = find_contact(conn, contact)
    same = {"ok": True, "message": "If that's the contact on file, a code is on its way. It works for 10 minutes."}
    if not row:
        return same
    code = f"{secrets.randbelow(1_000_000):06d}"
    conn.execute("INSERT INTO support_codes (business, code_hash, expires_at) VALUES (%s, %s, now() + make_interval("
                 "mins => %s))", (row["business"], hashlib.sha256(code.encode()).hexdigest(), CODE_MIN))
    line = f"Your support code is {code}. It works for 10 minutes."
    send = sender or (lambda r, l: notify.email(r["email"], "Your support code", l) if r["email"] and "@" in contact
                      else notify.text(r["phone"], l))
    ok = send(row, line)
    activity.log(conn, "support", "support.code_sent" if ok else "support.code_not_sent", f"business:{row['business']}")
    if not ok:
        return {"ok": False, "message": "We can't send codes right now. Please email support, or try again later."}
    return same


def check_code(conn, contact: str, code: str) -> dict:
    switches.require(conn, "SUPPORT_CHAT")
    row = find_contact(conn, contact)
    bad = SupportError(401, "That code didn't work. Ask for a new one.")
    if not row:
        raise bad
    c = conn.execute("SELECT * FROM support_codes WHERE business = %s AND used_at IS NULL AND expires_at > now()"
                     " ORDER BY id DESC LIMIT 1 FOR UPDATE", (row["business"],)).fetchone()
    if not c or c["tries"] >= 5:
        raise bad
    if not hmac.compare_digest(c["code_hash"], hashlib.sha256(str(code).strip().encode()).hexdigest()):
        conn.execute("UPDATE support_codes SET tries = tries + 1 WHERE id = %s", (c["id"],))
        raise bad
    conn.execute("UPDATE support_codes SET used_at = now() WHERE id = %s", (c["id"],))
    activity.log(conn, "support", "support.signed_in", f"business:{row['business']}", way="code")
    return row


# ── the help library ────────────────────────────────────────────────────────────────────────────────────────────
def add_article(conn, app: str, title: str, body: str, source: str, actor: str) -> dict:
    if app not in watchdog.APPS or not title.strip() or not body.strip():
        raise SupportError(400, "App, title and text are all needed.")
    row = conn.execute("INSERT INTO help_articles (app, title, body, source) VALUES (%s, %s, %s, %s) ON CONFLICT"
                       " (app, title) DO UPDATE SET body = excluded.body, source = excluded.source RETURNING id",
                       (app, title.strip()[:200], body.strip()[:20000], source[:200])).fetchone()
    activity.log(conn, actor, "help.article_saved", f"help:{row['id']}", app=app)
    return row


def help_for(conn, app: str, question: str, limit: int = 3) -> list[dict]:
    q = (question or "")[:300]
    return conn.execute("SELECT title, body FROM help_articles WHERE app = %s AND to_tsvector('english', title || ' ' ||"
                        " body) @@ plainto_tsquery('english', %s) ORDER BY ts_rank(to_tsvector('english', title || ' '"
                        " || body), plainto_tsquery('english', %s)) DESC LIMIT %s", (app, q, q, limit)).fetchall()


# ── the chat ────────────────────────────────────────────────────────────────────────────────────────────────────
TOOLS = [
    {"name": "write_case", "description": "Open or update THIS business's support case: what's wrong, what you checked, "
     "what was tried, what you think the fix is.", "input_schema": {"type": "object", "required": ["title", "notes"],
                                                                     "properties": {"title": {"type": "string"}, "notes": {"type": "string"}}}},
    {"name": "already_known", "description": "The customer's problem matches one of the known open problems listed: join "
     "it, so they get a message when it's fixed.", "input_schema": {"type": "object", "required": ["problem_id"],
                                                                     "properties": {"problem_id": {"type": "integer"}}}},
    {"name": "request_fix", "description": "It needs a code change: ask for a fix. It becomes a job that waits for "
     "approval; nothing changes until then.", "input_schema": {"type": "object", "required": ["what_to_fix"],
                                                                "properties": {"what_to_fix": {"type": "string"}}}},
]


def _case_for(conn, business: str):
    return conn.execute("SELECT * FROM cases WHERE business = %s AND status <> 'closed' ORDER BY id DESC LIMIT 1",
                        (business,)).fetchone()


def _tool(conn, s: dict, name: str, args: dict) -> str:
    b, app = s["b"], s["a"]
    case = _case_for(conn, b)
    if name == "write_case":
        if not case:
            case = support.open_case(conn, b, app, s["n"] or "owner", str(args.get("title") or "Support request")[:200],
                                     "brea")
        support._step(conn, case, case["step"], "notes", "Brea's notes", str(args.get("notes") or "")[:2000], "brea")
        conn.execute("UPDATE support_messages SET case_id = %s WHERE business = %s AND case_id IS NULL", (case["id"], b))
        return f"Case {case['id']} is written."
    if name == "already_known":
        pid = int(args.get("problem_id") or 0)
        if not conn.execute("SELECT 1 FROM problems WHERE id = %s AND app = %s AND status = 'open'", (pid, app)).fetchone():
            return "That isn't one of this app's open problems."
        conn.execute("INSERT INTO problem_watchers (problem_id, business) VALUES (%s, %s) ON CONFLICT DO NOTHING", (pid, b))
        return "Joined: they'll get a message when it's fixed."
    if name == "request_fix":
        lane = watchdog.APPS.get(app, (None, None))[1]
        what = str(args.get("what_to_fix") or "")[:2000]
        if not case:
            case = support.open_case(conn, b, app, s["n"] or "owner", what[:200] or "Needs a fix", "brea")
        try:
            if not lane:
                raise benches.BenchError(404, "no lane")
            job = benches.create_job(conn, lane, f"Support: {what[:80]}",
                                     f"Support case {case['id']}. Investigate on a TEST COPY only and write the fix plan. "
                                     f"Reported: {what}", f"support/case_{case['id']}_plan.md", "factory", "brea")
            support._step(conn, case, 4, "investigate", "Fix requested (bench job, waits for Dee's approval)",
                          f"job {job.get('id')}", "brea")
            return "A fix job is waiting for approval. Tell them the team will follow up."
        except (benches.BenchError, switches.SwitchOff):
            support._step(conn, case, case["step"], "notes", "Fix needed (no bench free to take it yet)", what, "brea")
            alerts.emit(conn, f"fsb-case-{case['id']}-fix", "support.needs_fix", "needs_you",
                        f"Support case {case['id']} needs a code fix.", {"case_id": case["id"]})
            return "The case is written and flagged for a fix. Tell them the team will follow up."
    return "No such tool."


def history(conn, business: str, limit: int = 30) -> list[dict]:
    rows = conn.execute("SELECT role, text, at FROM support_messages WHERE business = %s ORDER BY id DESC LIMIT %s",
                        (business, limit)).fetchall()
    return list(reversed(rows))


def chat(conn, cfg, s: dict, message: str, caller=None) -> dict:
    switches.require(conn, "SUPPORT_CHAT")
    switches.require(conn, "SUPPORT")
    b, app = s["b"], s["a"]
    message = (message or "").strip()[:MAX_MESSAGE]
    if not message:
        raise SupportError(400, "Type your question first.")
    conn.execute("INSERT INTO support_messages (business, role, text) VALUES (%s, 'customer', %s)", (b, message))
    cap, spent = architect.cap_usd(conn), architect.spent_usd(conn)
    if cap <= 0 or spent >= cap or (not cfg.anthropic_api_key and caller is None):
        case = _case_for(conn, b) or support.open_case(conn, b, app, s["n"] or "owner", message[:200], "support")
        support._step(conn, case, case["step"], "notes", "Customer message (no model: cap reached)", message, "support")
        alerts.emit(conn, f"fsb-support-capped-{case['id']}-{int(time.time() // 3600)}", "support.capped", "needs_you",
                    f"Support case {case['id']} came in while Brea's cap is used up. The customer was told you'll follow up.",
                    {"case_id": case["id"]})
        reply = f"Thanks, I've written this up as case {case['id']}. The team will follow up with you directly."
        conn.execute("INSERT INTO support_messages (business, case_id, role, text) VALUES (%s, %s, 'brea', %s)",
                     (b, case["id"], reply))
        return {"reply": reply, "case_id": case["id"], "model": None}
    case = _case_for(conn, b)
    known = watchdog.open_for_app(conn, app)
    helps = help_for(conn, app, message)
    contact = conn.execute("SELECT owner_name FROM support_contacts WHERE business = %s", (b,)).fetchone()
    facts = {"business": b, "app": watchdog.APPS[app][0], "owner_name_on_file": (contact or {}).get("owner_name") or s["n"],
             "their_open_case": {"id": case["id"], "title": case["title"], "step": case["step"]} if case else None,
             "known_open_problems": [{"problem_id": k["id"], "page": k["route"], "error": k["error_type"]} for k in known],
             "help_library": [{"title": h["title"], "text": h["body"][:3000]} for h in helps]}
    system = [{"type": "text", "text": brea.support_persona(), "cache_control": {"type": "ephemeral"}},
              {"type": "text", "text": "Records for THIS business only (facts you may use):\n" + json.dumps(facts, default=str)}]
    msgs = []
    for h in history(conn, b, 20):
        role = "user" if h["role"] == "customer" else "assistant"
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n" + h["text"]
        elif msgs or role == "user":
            msgs.append({"role": role, "content": h["text"]})
    call = caller or brea._call
    cost, resp = 0.0, None
    for _ in range(4):
        resp = call(cfg.anthropic_api_key, system, msgs, model=brea.EVERYDAY, tools=TOOLS, deep=False)
        cost += architect.record_cost(conn, resp, brea.EVERYDAY, "support")
        if getattr(resp, "stop_reason", None) != "tool_use":
            break
        msgs = msgs + [{"role": "assistant", "content": [brea._block(x) for x in resp.content]}]
        results = [{"type": "tool_result", "tool_use_id": x.id, "content": _tool(conn, s, x.name, x.input)}
                   for x in resp.content if getattr(x, "type", "") == "tool_use"]
        msgs.append({"role": "user", "content": results})
    text = "".join(getattr(x, "text", "") for x in (resp.content if resp else []) if getattr(x, "type", "") == "text").strip()
    if not text:
        text = "Thanks. I've noted this and the team will follow up."
    case = _case_for(conn, b)
    conn.execute("INSERT INTO support_messages (business, case_id, role, text) VALUES (%s, %s, 'brea', %s)",
                 (b, case["id"] if case else None, text))
    activity.log(conn, "support", "support.chat", f"business:{b}", usd=round(cost, 4))          # never the words
    return {"reply": text, "case_id": case["id"] if case else None, "model": brea.EVERYDAY}


# ── the email line ──────────────────────────────────────────────────────────────────────────────────────────────
def email_in(conn, cfg, signature: str | None, body: bytes, sender=None) -> dict:
    """The mail service passes each support email here, signed with SUPPORT_EMAIL_SECRET. Unknown senders: nothing."""
    switches.require(conn, "SUPPORT_EMAIL")
    try:
        signing.check(signature, body, cfg.support_email_secret)
    except signing.BadSignature as e:
        raise SupportError(e.code, e.message)
    try:
        ev = json.loads(body)
        frm = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", str(ev.get("from") or "")).group(0)
    except (ValueError, AttributeError):
        raise SupportError(400, "from is required")
    row = find_contact(conn, frm)
    if not row:
        activity.log(conn, "support", "support.email_unknown", "email")
        return {"ok": True, "known": False}
    subject, text = str(ev.get("subject") or "Support email")[:200], str(ev.get("text") or "")[:5000]
    case = _case_for(conn, row["business"]) or support.open_case(conn, row["business"], row["app"], row["owner_name"],
                                                                  subject, "support")
    support._step(conn, case, case["step"], "email", "Email from the owner", f"{subject}\n{text}"[:2000], "support")
    conn.execute("INSERT INTO support_messages (business, case_id, role, text) VALUES (%s, %s, 'customer', %s)",
                 (row["business"], case["id"], f"(email) {subject}\n{text}"[:MAX_MESSAGE]))
    link = (cfg.public_url.rstrip("/") + "/support/") if cfg.public_url else ""
    reply = (f"Hi {row['owner_name']}, thanks for writing. Your message is case {case['id']}. You can chat with support "
             f"any time here: {link}")
    (sender or notify.email)(row["email"], f"Re: {subject}", reply)
    activity.log(conn, "support", "support.email_in", f"case:{case['id']}")
    return {"ok": True, "known": True, "case_id": case["id"]}
