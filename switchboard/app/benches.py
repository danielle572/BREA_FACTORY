"""BENCHES (Workshop) + REVIEW ROOM.

- At most 3 benches at once (setting bench_cap, never above 3); the rest wait: "waiting for a bench".
- Each bench runs Claude Code headless ON THE AURORA (the agent): claude -p --output-format stream-json --verbose,
  always with --settings <Factory permission floor>. The switchboard queues, dispatches and records; the agent runs.
- Lanes come from an allow-list (table lanes). Only FACTORY_SCRAP starts unlocked. The agent checks again.
- Every job declares EXPECTED_ARTIFACT. Verdict with the freshness check ported from brea_factory.py:349-373:
  the file must exist AND be written after the job started (1 s slack). No artifact = Unverified, never success.
- Dee's own prompts (including her send-back notes) go straight to the queue. Jobs the factory makes (architect,
  support) need approval.
- Once a job reaches a bench its box is locked: a later change becomes a new job.
- Pause = finish the current step, then wait. Park = save the session id, resume later with --resume. Stop now."""
from psycopg.types.json import Jsonb

from app import activity, approvals, areas, hardrule, switches, titles

BENCH_MAX = 3
WAITING = "waiting for a bench"
OUTPUT_KEEP = 5000                 # lines kept per job
SLACK_S = 1.0


class BenchError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


# ── the artifact check (ported from brea_factory.py _parse_expected_artifact / freshness check) ──────────────────

def verdict_for(expected: str, exists: bool, mtime: float | None, started_epoch: float, exit_code: int,
                refusal: bool) -> tuple[str, str]:
    """-> (status, reason). status is 'verified', 'unverified' or 'failed'."""
    if refusal:
        return "failed", "Claude Code described a refusal / permission prompt instead of doing the work."
    if exit_code != 0:
        return "failed", f"Claude Code exited with {exit_code}."
    if not expected:
        return "unverified", "No EXPECTED_ARTIFACT declared, so success can't be confirmed."
    if not exists:
        return "unverified", f"Expected artifact not found: {expected}"
    if mtime is None or mtime < started_epoch - SLACK_S:
        return "unverified", f"Artifact exists but was not written by this run (older than the job): {expected}"
    return "verified", f"Artifact verified: {expected}"


def artifact_ok(path: str) -> bool:
    p = (path or "").strip().replace("\\", "/")
    return bool(p) and not p.startswith("/") and ":" not in p and ".." not in p.split("/")


# ── creating jobs ──────────────────────────────────────────────────────────────────────────────────────────────

def lane(conn, key: str) -> dict | None:
    return conn.execute("SELECT * FROM lanes WHERE key = %s", (key,)).fetchone()


def create_job(conn, lane_key: str, title: str, prompt: str, expected_artifact: str, origin: str, actor: str,
               resume_session: str | None = None, parent_job: int | None = None) -> dict:
    switches.require(conn, "BENCHES")
    ln = lane(conn, lane_key)
    if not ln:
        raise BenchError(404, "That lane isn't on the allow-list.")
    if not ln["unlocked"]:
        raise BenchError(409, f"The {ln['name']} lane is locked. Only unlocked lanes take jobs.")
    if ln["state"] != "open":
        raise BenchError(409, f"{ln['name']} is being archived, so it takes no new jobs.")
    prompt = (prompt or "").strip()
    if not prompt:
        raise BenchError(400, "The prompt is empty.")
    title = titles.job_title(title, prompt)               # Dee's name for it, or a short title made from the prompt
    if not artifact_ok(expected_artifact):
        raise BenchError(400, "Every job needs an EXPECTED_ARTIFACT: a file path inside the lane (no .. and no drive).")
    forbidden, reason = hardrule.is_forbidden(title, prompt, expected_artifact)
    if forbidden:
        activity.log(conn, actor, "job.blocked", "lane:" + lane_key, reason=reason)
        raise BenchError(403, reason)
    if origin not in ("dee", "factory", "architect"):
        raise BenchError(400, "unknown origin")
    straight = origin == "dee"
    job = conn.execute(
        "INSERT INTO jobs (lane, title, prompt, expected_artifact, origin, status, resume_session, parent_job, queued_at)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, CASE WHEN %s THEN now() END) RETURNING *",
        (lane_key, title, prompt, expected_artifact.strip(), origin,
         "queued" if straight else "awaiting_approval", resume_session, parent_job, straight)).fetchone()
    activity.log(conn, actor, "job.queued" if straight else "job.needs_approval", f"job:{job['id']}",
                 title=title, lane=lane_key, origin=origin)
    if not straight:
        aid = approvals.create(conn, "approve", "job", job["id"], f"Run job {job['id']} on {ln['name']}: {job['title']}",
                               f"The factory wants to run a Claude Code job in the {ln['name']} lane: {job['title']}. "
                               f"It must produce {job['expected_artifact']}.",
                               {"lane": lane_key, "prompt": prompt[:1500], "expected_artifact": job["expected_artifact"]},
                               changes_code=True, created_by=origin)
        job = conn.execute("UPDATE jobs SET approval_id = %s WHERE id = %s RETURNING *", (aid, job["id"])).fetchone()
    return job


def _job_hook(conn, approval_row, status):
    job_id = approval_row["subject_id"]
    if status == "approved":
        conn.execute("UPDATE jobs SET status = 'queued', queued_at = now() WHERE id = %s AND status = 'awaiting_approval'",
                     (job_id,))
    else:
        conn.execute("UPDATE jobs SET status = 'rejected', finished_at = now() WHERE id = %s"
                     " AND status = 'awaiting_approval'", (job_id,))


approvals.HOOKS["job"] = _job_hook


def add_change(conn, job_id: int, text: str, actor: str, origin: str = "dee") -> dict:
    """Architect rule: a change joins a job that is still waiting; once a job is on a bench (locked) it becomes a new job."""
    job = conn.execute("SELECT * FROM jobs WHERE id = %s FOR UPDATE", (job_id,)).fetchone()
    if not job:
        raise BenchError(404, "No such job.")
    text = (text or "").strip()
    if not text:
        raise BenchError(400, "The change is empty.")
    if not job["locked"] and job["status"] in ("awaiting_approval", "queued"):
        conn.execute("INSERT INTO job_changes (job_id, text, actor) VALUES (%s, %s, %s)", (job_id, text, actor))
        activity.log(conn, actor, "job.change_attached", f"job:{job_id}", title=job["title"])
        return {"attached_to": job_id}
    new = create_job(conn, job["lane"], f"Change: {titles.auto_title(text)}", text, job["expected_artifact"], origin,
                     actor, parent_job=job_id)
    return {"new_job": new["id"]}


def full_prompt(conn, job: dict) -> str:
    changes = conn.execute("SELECT text FROM job_changes WHERE job_id = %s ORDER BY id", (job["id"],)).fetchall()
    text = job["prompt"]
    if changes:
        text += "\n\nLATER CHANGES (apply these too):\n" + "\n".join("- " + c["text"] for c in changes)
    return text + f"\n\nEXPECTED_ARTIFACT: {job['expected_artifact']}"


# ── the bench scheduler ────────────────────────────────────────────────────────────────────────────────────────

def cap(conn) -> int:
    row = conn.execute("SELECT value FROM settings WHERE key = 'bench_cap'").fetchone()
    try:
        return max(1, min(BENCH_MAX, int(row["value"]))) if row else BENCH_MAX
    except (TypeError, ValueError):
        return BENCH_MAX


def dispatch(conn, agent_online: bool) -> list[dict]:
    """Put queued jobs on free benches (at most 3 busy). Returns the jobs to start; the caller sends them to the agent."""
    if not agent_online or not switches.is_on(conn, "BENCHES"):
        return []
    conn.execute("SELECT pg_advisory_xact_lock(7001)")       # one dispatcher at a time
    busy = {r["bench"] for r in conn.execute(
        "SELECT bench FROM jobs WHERE status IN ('running', 'pausing') AND bench IS NOT NULL").fetchall()}
    free = [b for b in range(1, cap(conn) + 1) if b not in busy]
    started = []
    for b in free:
        job = conn.execute("SELECT * FROM jobs WHERE status = 'queued' ORDER BY queued_at, id LIMIT 1 FOR UPDATE SKIP LOCKED"
                           ).fetchone()
        if not job:
            break
        job = conn.execute("UPDATE jobs SET status = 'running', bench = %s, locked = true, started_at = now()"
                           " WHERE id = %s RETURNING *", (b, job["id"])).fetchone()
        activity.log(conn, "factory", "job.on_bench", f"job:{job['id']}", title=job["title"], bench=b)
        started.append(job)
    return started


def start_frame(conn, job: dict) -> dict:
    ln = lane(conn, job["lane"])
    return {"t": "bench_start", "job_id": job["id"], "bench": job["bench"], "lane": job["lane"], "folder": ln["folder"],
            "prompt": full_prompt(conn, job), "expected_artifact": job["expected_artifact"],
            "resume_session": job["resume_session"]}


def board(conn) -> dict:
    jobs = conn.execute("SELECT j.*, l.name AS lane_name FROM jobs j JOIN lanes l ON l.key = j.lane"
                        " ORDER BY j.id DESC LIMIT 200").fetchall()
    benches = {b: None for b in range(1, BENCH_MAX + 1)}
    for j in jobs:
        if j["status"] in ("running", "pausing") and j["bench"]:
            benches[j["bench"]] = j
    queue = sorted([j for j in jobs if j["status"] == "queued"], key=lambda j: (j["queued_at"], j["id"]))
    for i, j in enumerate(queue, 1):
        j["position"], j["waiting"] = i, WAITING
    return {"cap": cap(conn), "benches": benches, "queue": queue,
            "shelf": [j for j in jobs if j["status"] in ("parked", "paused")],
            "awaiting_approval": [j for j in jobs if j["status"] == "awaiting_approval"],
            "review": [j for j in jobs if j["status"] in ("verified", "unverified", "failed")],
            "done": [j for j in jobs if j["status"] in ("approved_review", "sent_back", "stopped", "rejected")][:30]}


# ── controls from Dee ──────────────────────────────────────────────────────────────────────────────────────────

def control(conn, job_id: int, action: str, actor: str) -> dict | None:
    """-> a frame for the agent, or None. pause / park / stop act on a running job; resume puts a shelf job back."""
    switches.require(conn, "BENCHES")
    job = conn.execute("SELECT * FROM jobs WHERE id = %s FOR UPDATE", (job_id,)).fetchone()
    if not job:
        raise BenchError(404, "No such job.")
    if action in ("pause", "park", "stop"):
        if job["status"] == "queued" and action == "stop":
            conn.execute("UPDATE jobs SET status = 'stopped', finished_at = now() WHERE id = %s", (job_id,))
            activity.log(conn, actor, "job.stopped", f"job:{job_id}", title=job["title"], before="queued")
            return None
        if job["status"] not in ("running", "pausing"):
            raise BenchError(409, f"Job {job_id} isn't on a bench.")
        if action == "pause":
            conn.execute("UPDATE jobs SET status = 'pausing' WHERE id = %s", (job_id,))
        activity.log(conn, actor, "job." + action, f"job:{job_id}", title=job["title"])
        return {"t": "bench_control", "job_id": job_id, "action": action}
    if action == "resume":
        if job["status"] not in ("paused", "parked"):
            raise BenchError(409, "Only a paused or parked job can resume.")
        if not job["session_id"]:
            raise BenchError(409, "No saved session to resume.")
        conn.execute("UPDATE jobs SET status = 'queued', queued_at = now(), resume_session = session_id, bench = NULL"
                     " WHERE id = %s", (job_id,))
        activity.log(conn, actor, "job.resume", f"job:{job_id}", title=job["title"])
        return None
    raise BenchError(400, "Unknown action.")


# ── events from the agent ──────────────────────────────────────────────────────────────────────────────────────

def on_agent_event(conn, ev: dict) -> bool:
    """Record one bench event. -> True when a bench came free (dispatch again)."""
    try:
        job_id = int(ev.get("job_id"))
    except (TypeError, ValueError):
        return False
    job = conn.execute("SELECT * FROM jobs WHERE id = %s FOR UPDATE", (job_id,)).fetchone()
    if not job:
        return False
    kind = ev.get("kind")
    if kind == "line":
        text = str(ev.get("text") or "")[:4000]
        n = conn.execute("SELECT count(*) AS n FROM job_output WHERE job_id = %s", (job_id,)).fetchone()["n"]
        if n < OUTPUT_KEEP:
            conn.execute("INSERT INTO job_output (job_id, line) VALUES (%s, %s)", (job_id, text))
        return False
    if kind == "session":
        conn.execute("UPDATE jobs SET session_id = %s WHERE id = %s", (str(ev.get("session_id") or "")[:100], job_id))
        return False
    if kind in ("paused", "parked", "stopped"):
        sid = str(ev.get("session_id") or job["session_id"] or "")[:100] or None
        conn.execute("UPDATE jobs SET status = %s, bench = NULL, session_id = %s, report = coalesce(nullif(%s, ''), report),"
                     " finished_at = CASE WHEN %s = 'stopped' THEN now() END WHERE id = %s",
                     (kind, sid, str(ev.get("report") or "")[:20000], kind, job_id))
        activity.log(conn, "agent", "job." + kind, f"job:{job_id}", title=job["title"])
        return True
    if kind == "finished":
        status, reason = verdict_for(job["expected_artifact"], bool(ev.get("artifact_exists")), ev.get("artifact_mtime"),
                                     float(ev.get("started_epoch") or 0), int(ev.get("exit_code") or 0),
                                     bool(ev.get("refusal")))
        conn.execute(
            "UPDATE jobs SET status = %s, verdict = %s, bench = NULL, finished_at = now(), report = %s,"
            " session_id = coalesce(nullif(%s, ''), session_id), changed_files = %s, previews = %s, screenshots = %s"
            " WHERE id = %s",
            (status, reason, str(ev.get("report") or "")[:20000], str(ev.get("session_id") or "")[:100],
             Jsonb([str(x)[:300] for x in (ev.get("changed_files") or [])][:200]),
             Jsonb([str(x)[:500] for x in (ev.get("previews") or [])][:20]),
             Jsonb([str(x)[:500] for x in (ev.get("screenshots") or [])][:20]), job_id))
        activity.log(conn, "agent", "job." + status, f"job:{job_id}", title=job["title"], reason=reason)
        return True
    if kind == "error":
        conn.execute("UPDATE jobs SET status = 'failed', verdict = %s, bench = NULL, finished_at = now() WHERE id = %s",
                     (str(ev.get("message") or "the agent couldn't run it")[:500], job_id))
        activity.log(conn, "agent", "job.failed", f"job:{job_id}", title=job["title"], reason=str(ev.get("message") or "")[:200])
        return True
    return False


def output(conn, job_id: int, after: int = 0) -> list[dict]:
    return conn.execute("SELECT id, at, line FROM job_output WHERE job_id = %s AND id > %s ORDER BY id LIMIT 500",
                        (job_id, after)).fetchall()


def requeue_after_link_loss(conn) -> None:
    """Nothing: jobs keep running on the Aurora while the link is down; the agent re-reports on reconnect."""


# ── review room ────────────────────────────────────────────────────────────────────────────────────────────────

def review(conn, job_id: int, decision: str, note: str, actor: str) -> dict:
    switches.require(conn, "REVIEW")
    job = conn.execute("SELECT * FROM jobs WHERE id = %s FOR UPDATE", (job_id,)).fetchone()
    if not job or job["status"] not in ("verified", "unverified", "failed"):
        raise BenchError(409, "That job isn't waiting in the Review room.")
    if decision == "approve":
        conn.execute("UPDATE jobs SET status = 'approved_review', review_note = %s WHERE id = %s", (note or "", job_id))
        activity.log(conn, actor, "review.approved", f"job:{job_id}", title=job["title"])
        return {"ok": True}
    if decision == "send_back":
        note = (note or "").strip()
        if len(note) < 5:
            raise BenchError(400, "Say what to change (a short note).")
        conn.execute("UPDATE jobs SET status = 'sent_back', review_note = %s WHERE id = %s", (note, job_id))
        activity.log(conn, actor, "review.sent_back", f"job:{job_id}", title=job["title"])
        new = create_job(conn, job["lane"], f"Again: {job['title']}"[:80], note, job["expected_artifact"], "dee",
                         actor, resume_session=job["session_id"], parent_job=job_id)
        return {"ok": True, "new_job": new["id"]}
    raise BenchError(400, "Approve or send back.")
