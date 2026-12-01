"""WORK AREAS (Dee, 2026-12-01).

- Lanes are built from the Aurora's real Desktop lane folders (the agent reports them; nothing is hard-coded here).
  Every lane arrives LOCKED, except FACTORY_SCRAP. Locked = "locked - needs Dee's OK to unlock".
- "New project": Dee types a name; the agent creates a fresh empty folder Desktop\\FACTORY_PROJECTS\\<safe-name>. Nothing
  else lives there, so it counts as unlocked.
- "Archive this project" needs approval. The agent MOVES the folder to FACTORY_PROJECTS\\_archive\\. Nothing is deleted.
- Two jobs may work in the same area at once; Dee is warned."""
import re

from app import activity, approvals, denylist, switches

PROJECTS = "FACTORY_PROJECTS"
ALWAYS_OPEN = "FACTORY_SCRAP"
LOCKED_TEXT = "locked - needs Dee's OK to unlock"
BUSY_TEXT = "Another job is building in this area right now."
ACTIVE = ("queued", "running", "pausing")
# Desktop lane folders are named in capitals (FACTORY_SCRAP, BREA3, BOSS_CUSTOMER_LANE_demo).
LANE_NAME = re.compile(r"^[A-Z][A-Z0-9]+(?:_[A-Za-z0-9]+)*$")
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10))}


class AreaError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def safe_name(name: str) -> str:
    """'Holiday gift cards!' -> 'holiday-gift-cards'. '' when nothing safe is left."""
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").strip().lower()).strip("-")[:40].strip("-")
    if not s or s in RESERVED or denylist.denied_name(s):
        return ""
    return s


def pretty(folder: str) -> str:
    words = folder.replace("-", "_").split("_")
    out = [w if any(c.isdigit() for c in w) or w in ("BOSS", "BEOS") else w.capitalize() for w in words if w]
    return " ".join(out) or folder


def sync_lanes(conn, folders) -> int:
    """The agent's list of real Desktop lane folders. New ones arrive locked; ones that went away are marked absent."""
    names = sorted({str(f.get("folder") if isinstance(f, dict) else f) for f in (folders or [])})
    names = [n for n in names if LANE_NAME.match(n) and n != PROJECTS][:200]
    if not names:
        return 0
    added = 0
    for n in names:
        row = conn.execute("INSERT INTO lanes (key, name, folder, unlocked) VALUES (%s, %s, %s, %s)"
                           " ON CONFLICT (key) DO UPDATE SET present = true RETURNING (xmax = 0) AS added",
                           (n, pretty(n), n, n == ALWAYS_OPEN)).fetchone()
        if row["added"]:
            added += 1
            activity.log(conn, "agent", "area.found", "area:" + n, title=pretty(n))
    conn.execute("UPDATE lanes SET present = false WHERE kind = 'lane' AND NOT (key = ANY(%s))", (names,))
    return added


def listing(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT l.*, (SELECT count(*) FROM jobs j WHERE j.lane = l.key AND j.status = ANY(%s)) AS busy"
        " FROM lanes l WHERE l.state <> 'archived' AND (l.present OR l.key = %s)"
        " ORDER BY l.unlocked DESC, l.kind DESC, l.name", (list(ACTIVE), ALWAYS_OPEN)).fetchall()
    for r in rows:
        r["note"] = "" if r["unlocked"] else LOCKED_TEXT
    return rows


def busy_warning(conn, key: str, not_job: int | None = None) -> str:
    row = conn.execute("SELECT count(*) AS n FROM jobs WHERE lane = %s AND status = ANY(%s) AND id <> %s",
                       (key, list(ACTIVE), not_job or 0)).fetchone()
    return BUSY_TEXT if row["n"] else ""


def check_new(conn, name: str) -> tuple[str, str, str]:
    """-> (key, clean display name, safe folder name). Refuses before anything is created."""
    switches.require(conn, "BENCHES")
    clean = " ".join((name or "").split())[:60]
    safe = safe_name(clean)
    if not safe:
        raise AreaError(400, "That name can't be used for a project folder. Try plain words, like “Holiday gift cards”.")
    key = "P_" + safe.upper().replace("-", "_")
    if conn.execute("SELECT 1 FROM lanes WHERE key = %s", (key,)).fetchone():
        raise AreaError(409, f"There's already a project called {safe}.")
    return key, clean, safe


def add_project(conn, key: str, clean: str, safe: str, actor: str) -> dict:
    """Called only after the agent really made the folder."""
    row = conn.execute("INSERT INTO lanes (key, name, folder, unlocked, kind) VALUES (%s, %s, %s, true, 'project') RETURNING *",
                       (key, clean, f"{PROJECTS}/{safe}")).fetchone()
    activity.log(conn, actor, "project.created", "area:" + key, title=clean, folder=row["folder"])
    return row


def request_archive(conn, key: str, actor: str) -> dict:
    switches.require(conn, "BENCHES")
    row = conn.execute("SELECT * FROM lanes WHERE key = %s FOR UPDATE", (key,)).fetchone()
    if not row or row["kind"] != "project":
        raise AreaError(404, "Only a project made here can be archived.")
    if row["state"] != "open":
        raise AreaError(409, "That project is already being archived.")
    if conn.execute("SELECT 1 FROM jobs WHERE lane = %s AND status = ANY(%s) LIMIT 1",
                    (key, list(ACTIVE) + ["paused", "parked", "awaiting_approval"])).fetchone():
        raise AreaError(409, "A job is still working, parked or waiting in that project. Archive it when that's finished.")
    conn.execute("UPDATE lanes SET state = 'archiving' WHERE key = %s", (key,))
    aid = approvals.create(conn, "approve", "project_archive", None, f"Archive the project {row['name']}",
                           f"Move the project folder {row['folder']} to {PROJECTS}/_archive. Nothing is deleted.",
                           {"area": key, "folder": row["folder"]}, changes_code=True, created_by=actor)
    activity.log(conn, actor, "project.archive_requested", "area:" + key, title=row["name"])
    return {"approval_id": aid}


def _hook(conn, approval_row, status):
    key = (approval_row["details"] or {}).get("area")
    conn.execute("UPDATE lanes SET state = %s WHERE key = %s AND state = 'archiving'",
                 ("archive_approved" if status == "approved" else "open", key))


approvals.HOOKS["project_archive"] = _hook


def ready_to_archive(conn) -> list[dict]:
    rows = conn.execute("SELECT key, folder FROM lanes WHERE state = 'archive_approved' ORDER BY key").fetchall()
    return [{"t": "project_archive", "area": r["key"], "name": r["folder"].split("/")[-1]} for r in rows]


def archive_done(conn, key: str, ok: bool, message: str, to: str = "") -> None:
    if ok:
        conn.execute("UPDATE lanes SET state = 'archived', unlocked = false, archived_to = %s WHERE key = %s"
                     " AND state = 'archive_approved'", (to[:200], key))
        activity.log(conn, "agent", "project.archived", "area:" + key, moved_to=to[:200])
    else:
        conn.execute("UPDATE lanes SET state = 'open' WHERE key = %s AND state = 'archive_approved'", (key,))
        activity.log(conn, "agent", "project.archive_failed", "area:" + key, reason=message[:200])
