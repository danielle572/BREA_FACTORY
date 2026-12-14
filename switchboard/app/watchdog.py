"""CATCH IT EARLY, HANDLE IT ONCE (Stage 5; design Part B). Switch WATCHDOG (born OFF).

POST /support/v1/watchdog   Factory-Support-Signature: t=<unix>,v1=<hex>  (secret SUPPORT_SECRET_<APP>, + _PREVIOUS)
  {"app": "boss" | "brea3" | "brea_executive" | "site", "suite": "<business>", "kind": "error" | "failed_request" |
   "slow", "route": "/clients/123?x=1", "error_type": "TypeError", "where": "calendar.js:88", "message": "...",
   "version": "abc123", "ms": 6200, "count": 3}
NO customer data is kept: the route loses its query string and IDs, the message loses numbers, emails, phone numbers
and capitalised names. The plug-in sends the same error at most once a minute with a count; this end also ignores a
repeat from the same business within a minute. Matching reports (same app, route, error, place and version) are ONE
problem with ONE case; it counts the businesses hit and when it was first and last seen. Each problem puts ONE item in
the Review room (a code change, with the number of businesses hit); approving it sends a bench job (waiting for its own
approval). Many businesses at once (3 or more within an hour) is URGENT. When the fixed version is out, the problem is
closed and every customer who asked about it gets a short "it's fixed" message (a free template)."""
import hashlib
import json
import re

from app import activity, alerts, approvals, benches, signing, switches

APPS = {"boss": ("The BOSS", "BOSS_REBUILD"), "brea3": ("Brea 3", "BREA3"),
        "brea_executive": ("Brea Executive", "BREA_EXECUTIVE_SITE"), "site": ("Websites", None)}
URGENT_BUSINESSES = 3
FIXED_TEXT = "Good news: the problem you told us about is fixed (version {v}). Thanks for your patience."


class WatchError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def clean_route(route: str) -> str:
    r = str(route or "/").split("?")[0].split("#")[0]
    r = re.sub(r"/[0-9]+(?=/|$)", "/:id", r)
    r = re.sub(r"/[0-9a-fA-F-]{16,}(?=/|$)", "/:id", r)
    r = re.sub(r"/[^/@]+@[^/]+", "/:email", r)
    return r[:200] or "/"


def clean_message(msg: str) -> str:
    m = str(msg or "")
    m = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", m)
    m = re.sub(r"\+?\d[\d\s().-]{6,}\d", "[number]", m)
    m = re.sub(r"\d+", "#", m)
    m = re.sub(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]{2,}\b", "[name]", m)        # capitalised words mid-sentence
    return m[:300]


def fingerprint(app, route, error_type, where, version) -> str:
    return hashlib.sha256(json.dumps([app, route, error_type, where, version]).encode()).hexdigest()[:24]


def receive(conn, cfg_secrets: dict, signature: str | None, body: bytes) -> dict:
    if not switches.is_on(conn, "WATCHDOG"):
        raise switches.SwitchOff("WATCHDOG")
    try:
        ev = json.loads(body)
        assert isinstance(ev, dict)
    except (ValueError, AssertionError):
        raise WatchError(400, "not JSON")
    app = str(ev.get("app") or "")
    if app not in APPS:
        raise WatchError(400, "unknown app")
    try:
        signing.check(signature, body, cfg_secrets.get(app, []))
    except signing.BadSignature as e:
        raise WatchError(e.code, e.message)
    business = str(ev.get("suite") or "").strip()[:120]
    if not business:
        raise WatchError(400, "suite is required")
    kind = ev.get("kind") if ev.get("kind") in ("error", "failed_request", "slow") else "error"
    route, etype = clean_route(ev.get("route")), str(ev.get("error_type") or kind)[:80]
    where, version = str(ev.get("where") or "")[:120], str(ev.get("version") or "")[:40]
    fp = fingerprint(app, route, etype, where, version)
    p = conn.execute("INSERT INTO problems (fingerprint, app, route, error_type, where_in_code, message, version, kind)"
                     " VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (fingerprint) DO UPDATE SET last_seen = now()"
                     " RETURNING *, (xmax = 0) AS new", (fp, app, route, etype, where, clean_message(ev.get("message")),
                                                          version, kind)).fetchone()
    hit = conn.execute("INSERT INTO problem_hits (problem_id, business) VALUES (%s, %s) ON CONFLICT (problem_id, business)"
                       " DO UPDATE SET count = problem_hits.count + 1, last_at = now()"
                       " WHERE problem_hits.last_at < now() - interval '1 minute' RETURNING count",
                       (p["id"], business)).fetchone()
    if not hit and not p["new"]:
        return {"ok": True, "problem": p["id"], "quiet": True}
    n = max(1, min(int(ev.get("count") or 1), 1000))
    conn.execute("UPDATE problems SET reports = reports + %s WHERE id = %s", (n, p["id"]))
    hit_count = businesses_hit(conn, p["id"])
    if p["new"] or not p["case_id"]:
        _open(conn, p)
    else:
        conn.execute("UPDATE approvals SET summary = %s WHERE id = %s AND status IN ('pending', 'waiting_tap')",
                     (_summary(p, hit_count), p["review_item"]))
    recent = conn.execute("SELECT count(*) AS n FROM problem_hits WHERE problem_id = %s AND last_at > now() - interval"
                          " '1 hour'", (p["id"],)).fetchone()["n"]
    if recent >= URGENT_BUSINESSES and not p["urgent_sent"]:
        conn.execute("UPDATE problems SET urgent_sent = true WHERE id = %s", (p["id"],))
        alerts.emit(conn, f"fsb-problem-{p['id']}-urgent", "support.outage", "urgent",
                    f"{APPS[app][0]}: one problem is hitting {recent} businesses ({route}).",
                    {"problem_id": p["id"], "problem_key": f"problem-{p['id']}", "link": f"/r/a{p['review_item'] or ''}"},
                    extra={"problem_key": f"problem-{p['id']}"})
    return {"ok": True, "problem": p["id"], "businesses": hit_count}


def businesses_hit(conn, pid: int) -> int:
    return conn.execute("SELECT count(*) AS n FROM problem_hits WHERE problem_id = %s", (pid,)).fetchone()["n"]


def _summary(p, hits: int) -> str:
    return (f"{APPS[p['app']][0]} · {p['kind'].replace('_', ' ')} on {p['route']} ({p['error_type']}"
            f"{' at ' + p['where_in_code'] if p['where_in_code'] else ''}, version {p['version'] or '?'}). "
            f"Businesses hit: {hits}. First seen {str(p['first_seen'])[:16]}. Approving sends a bench job to "
            f"investigate on a test copy; the fix itself still waits for your tap.")


def _open(conn, p) -> None:
    """ONE case for the problem (business = '<App> (all businesses)'), and ONE Review room item."""
    name = APPS[p["app"]][0]
    case = conn.execute("INSERT INTO cases (business, platform, reporter, title) VALUES (%s, %s, 'watchdog', %s)"
                        " RETURNING id", (f"{name} (all businesses)", p["app"],
                                          f"{p['error_type']} on {p['route']}"[:200])).fetchone()
    conn.execute("INSERT INTO case_steps (case_id, business, step, stage, action, result, actor) VALUES"
                 " (%s, %s, 1, 'opened', 'Opened by the watchdog', %s, 'watchdog')",
                 (case["id"], f"{name} (all businesses)", p["message"][:300]))
    item = approvals.create(conn, "approve", "problem", p["id"], f"{name}: {p['error_type']} on {p['route']}"[:200],
                            _summary(p, businesses_hit(conn, p["id"])), {"problem_id": p["id"], "case_id": case["id"]},
                            changes_code=True, created_by="watchdog")
    conn.execute("UPDATE problems SET case_id = %s, review_item = %s WHERE id = %s", (case["id"], item, p["id"]))
    activity.log(conn, "watchdog", "problem.opened", f"problem:{p['id']}", app=p["app"], route=p["route"])


def _approved(conn, row, status) -> None:
    """Dee approved a problem: a bench job to investigate on a test copy (it waits for its own approval)."""
    if status != "approved":
        return
    p = conn.execute("SELECT * FROM problems WHERE id = %s", (row["subject_id"],)).fetchone()
    lane = APPS.get(p["app"], (None, None))[1] if p else None
    if not lane:
        return
    try:
        benches.create_job(conn, lane, f"Fix: {p['error_type']} on {p['route']}"[:120],
                           f"Investigate on a TEST COPY only. The watchdog saw {p['error_type']} at {p['where_in_code']} "
                           f"on {p['route']} (version {p['version']}), {businesses_hit(conn, p['id'])} businesses hit. "
                           "Find the cause, write the fix plan to the expected artifact, and change nothing live.",
                           f"support/problem_{p['id']}_plan.md", "factory", "watchdog")
    except (benches.BenchError, switches.SwitchOff) as e:
        activity.log(conn, "factory", "problem.job_not_made", f"problem:{p['id']}",
                     why=getattr(e, "message", "") or "BENCHES off")


approvals.HOOKS["problem"] = _approved


def open_for_app(conn, app: str) -> list[dict]:
    return conn.execute("SELECT id, route, error_type, kind, first_seen, version FROM problems WHERE app = %s AND"
                        " status = 'open' ORDER BY last_seen DESC LIMIT 20", (app,)).fetchall()


def mark_fixed(conn, pid: int, version: str, actor: str) -> dict:
    """The fixed version is out: close the problem and its case; tell each customer who asked (free template)."""
    p = conn.execute("UPDATE problems SET status = 'fixed', fixed_version = %s, fixed_at = now() WHERE id = %s"
                     " AND status = 'open' RETURNING *", (version[:40], pid)).fetchone()
    if not p:
        raise WatchError(404, "No such open problem.")
    if p["case_id"]:
        conn.execute("UPDATE cases SET status = 'closed', closed_at = now(), proof = %s WHERE id = %s",
                     (f"Fixed in version {version}; no new reports needed after it is out.", p["case_id"]))
    told = 0
    for w in conn.execute("SELECT * FROM problem_watchers WHERE problem_id = %s AND NOT told_fixed", (pid,)).fetchall():
        conn.execute("INSERT INTO support_messages (business, role, text) VALUES (%s, 'factory', %s)",
                     (w["business"], FIXED_TEXT.format(v=version)))
        conn.execute("UPDATE problem_watchers SET told_fixed = true WHERE problem_id = %s AND business = %s",
                     (pid, w["business"]))
        told += 1
    activity.log(conn, actor, "problem.fixed", f"problem:{pid}", version=version, told=told)
    return {"problem": pid, "told": told}
