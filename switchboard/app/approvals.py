"""Approvals, kept in Postgres so they survive restarts (the old Factory held them in memory: brea_factory.py
pending_approvals / pending_criticals). Logic ported from brea_factory.py:
  process_task          -> hard rule first; an unknown kind is held as 'approve', never run automatically
  _hold_for_approval    -> create(kind='approve')
  _hold_for_critical    -> create(kind='critical')
  route_approve/confirm -> decide(..., 'approve'): critical needs a written note of at least 20 characters;
                           the hard rule is checked again before anything is released
  route_reject          -> decide(..., 'reject')
Voice / text approvals (from Brea 3) need the exact read-back line plus Dee's words. Anything that changes code also
needs a tap on screen: a voice "yes" only moves it to 'waiting_tap'."""
from psycopg.types.json import Jsonb

from app import activity, hardrule

CRITICAL_NOTE_MIN = 20
CHANNELS = ("screen", "voice", "text")

# subject_type -> fn(conn, approval_row, decision) ; registered by the modules that own each subject
HOOKS: dict = {}
# fn(conn, approval_row) ; called after an approval is created (alerts to Brea 3)
ON_CREATE: list = []


class Refused(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def create(conn, kind: str, subject_type: str, subject_id, title: str, summary: str, details: dict | None = None,
           changes_code: bool = False, created_by: str = "factory") -> int:
    if kind not in ("approve", "critical"):
        kind = "approve"                                  # unknown -> held for approval, never auto (process_task)
    row = conn.execute(
        "INSERT INTO approvals (kind, subject_type, subject_id, title, summary, details, readback, changes_code, created_by)"
        " VALUES (%s, %s, %s, %s, %s, %s, '', %s, %s) RETURNING *",
        (kind, subject_type, subject_id, title[:200], summary[:2000], Jsonb(details or {}), changes_code, created_by)
    ).fetchone()
    readback = f"Approval {row['id']}: {row['title']}."
    row = conn.execute("UPDATE approvals SET readback = %s WHERE id = %s RETURNING *", (readback, row["id"])).fetchone()
    activity.log(conn, created_by, "approval.created", f"approval:{row['id']}", approval_kind=kind,
                 subject=f"{subject_type}:{subject_id}", title=row["title"], changes_code=changes_code)
    for fn in ON_CREATE:
        fn(conn, row)
    return row["id"]


def get(conn, approval_id: int) -> dict | None:
    return conn.execute("SELECT * FROM approvals WHERE id = %s", (approval_id,)).fetchone()


def pending(conn) -> list[dict]:
    return conn.execute("SELECT * FROM approvals WHERE status IN ('pending', 'waiting_tap') ORDER BY id").fetchall()


def decide(conn, approval_id: int, decision: str, channel: str, actor: str, note: str | None = None,
           confirmation_text: str | None = None, readback: str | None = None) -> dict:
    if decision not in ("approve", "reject"):
        raise Refused(400, "Decision must be approve or reject.")
    if channel not in CHANNELS:
        raise Refused(400, "Unknown channel.")
    row = conn.execute("SELECT * FROM approvals WHERE id = %s FOR UPDATE", (approval_id,)).fetchone()
    if not row:
        raise Refused(404, "No such approval.")
    if row["status"] not in ("pending", "waiting_tap"):
        raise Refused(409, f"Already {row['status']}.")
    note = (note or "").strip()
    confirmation_text = (confirmation_text or "").strip()

    if channel in ("voice", "text"):
        # Brea read the line back and Dee answered: both must be there, and it must be the exact line.
        if (readback or "").strip() != row["readback"]:
            raise Refused(400, "The read-back doesn't match this approval. Nothing changed.")
        if not confirmation_text:
            raise Refused(400, "Dee's confirmation words are needed for a voice or text decision.")

    if decision == "reject":
        status = "rejected"
    else:
        forbidden, reason = hardrule.is_forbidden(row["title"], row["summary"], row["details"])
        if forbidden:                                      # re-check before release (route_approve / route_confirm)
            activity.log(conn, "system", "approval.blocked", f"approval:{approval_id}", reason=reason)
            raise Refused(403, reason)
        if row["kind"] == "critical" and len(note) < CRITICAL_NOTE_MIN:
            raise Refused(400, f"A critical approval needs a written note of at least {CRITICAL_NOTE_MIN} characters.")
        if channel != "screen" and row["changes_code"]:
            status = "waiting_tap"                         # code changes: a voice yes is not enough on its own
        else:
            status = "approved"

    # A tap that finishes a voice yes keeps the voice channel and Dee's words; the tap is recorded on its own.
    tapped = channel == "screen"
    keep = row["status"] == "waiting_tap" and tapped
    row = conn.execute(
        "UPDATE approvals SET status = %s, decided_at = CASE WHEN %s IN ('approved', 'rejected') THEN now() END,"
        " decided_by = %s, channel = %s, screen_tapped = screen_tapped OR %s,"
        " confirmation_text = coalesce(nullif(%s, ''), confirmation_text),"
        " note = coalesce(nullif(%s, ''), note) WHERE id = %s RETURNING *",
        (status, status, actor, row["channel"] if keep else channel, tapped, confirmation_text, note,
         approval_id)).fetchone()
    activity.log(conn, actor, "approval." + status, f"approval:{approval_id}", channel=channel,
                 confirmation=confirmation_text[:200], note_given=bool(note))
    if status in ("approved", "rejected"):
        hook = HOOKS.get(row["subject_type"])
        if hook:
            hook(conn, row, status)
    return row
