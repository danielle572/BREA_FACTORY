"""LAUNCHER ROOM: an allow-list of BREA_LAUNCHER entries. Each run needs approval (and a screen tap).
Start_Factory.bat is permanently banned, under any name or path. A launcher that kills processes by image name or
window title is banned too (Dee's rule: no taskkill by name). The agent re-reads each script before running it and
refuses the same things, so a script changed on disk can't slip through."""
from app import activity, approvals, switches

PERMANENT_BAN = ("start_factory.bat", "start_factory_task.xml")

# Read on 2026-11-30 (Desktop\BREA_LAUNCHER). All four restart services from before the rebuild.
ALLOW = {
    "restart_brea3.bat": {"name": "Restart Brea 3 (5000 + 5001)", "banned": False,
                          "note": "Kills only by port PID. Starts BREA_BRAIN + BREA_WEBAPP (the old Brea 3)."},
    "restart_boss.bat": {"name": "Restart BOSS (5002)", "banned": True,
                         "note": "Banned: kills by window title (taskkill /fi WINDOWTITLE)."},
    "restart_factory.bat": {"name": "Restart old Factory (5003 + 5004)", "banned": True,
                            "note": "Banned: kills by window title, and starts the retired old Factory."},
    "restart_ngrok.bat": {"name": "Restart ngrok", "banned": True,
                          "note": "Banned: taskkill /im ngrok.exe (kills by image name)."},
}


class LaunchError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def is_banned(file: str) -> tuple[bool, str]:
    f = file.replace("\\", "/").split("/")[-1].strip().lower()
    if f in PERMANENT_BAN or "start_factory" in f:
        return True, "Start_Factory.bat is permanently banned."
    entry = ALLOW.get(f)
    if not entry:
        return True, "Not on the launcher allow-list."
    if entry["banned"]:
        return True, entry["note"]
    return False, ""


def listing() -> list[dict]:
    return [{"file": f, **e} for f, e in ALLOW.items()] + [
        {"file": "Start_Factory.bat", "name": "Start_Factory", "banned": True, "note": "Permanently banned."}]


def request_run(conn, file: str, actor: str) -> dict:
    switches.require(conn, "LAUNCHERS")
    banned, why = is_banned(file)
    if banned:
        activity.log(conn, actor, "launcher.refused", "launcher:" + file[:80], reason=why)
        raise LaunchError(403, why)
    entry = ALLOW[file.lower()]
    run = conn.execute("INSERT INTO launcher_runs (launcher) VALUES (%s) RETURNING *", (file.lower(),)).fetchone()
    aid = approvals.create(conn, "approve", "launcher", run["id"], f"Run launcher {entry['name']}",
                           f"Run {file} on the Aurora. {entry['note']}", {"file": file}, changes_code=True,
                           created_by=actor)
    conn.execute("UPDATE launcher_runs SET approval_id = %s WHERE id = %s", (aid, run["id"]))
    activity.log(conn, actor, "launcher.requested", f"launcher_run:{run['id']}", file=file)
    return {"run_id": run["id"], "approval_id": aid}


def _hook(conn, approval_row, status):
    conn.execute("UPDATE launcher_runs SET status = %s WHERE id = %s AND status = 'awaiting_approval'",
                 ("approved" if status == "approved" else "rejected", approval_row["subject_id"]))


approvals.HOOKS["launcher"] = _hook


def ready_to_send(conn) -> list[dict]:
    if not switches.is_on(conn, "LAUNCHERS"):
        return []
    rows = conn.execute("UPDATE launcher_runs SET status = 'sent' WHERE status = 'approved' RETURNING *").fetchall()
    return [{"t": "launch", "run_id": r["id"], "file": r["launcher"]} for r in rows]


def on_result(conn, ev: dict) -> None:
    ok = bool(ev.get("ok"))
    conn.execute("UPDATE launcher_runs SET status = %s, result = %s WHERE id = %s",
                 ("done" if ok else "failed", str(ev.get("message") or "")[:1000], int(ev.get("run_id") or 0)))
    activity.log(conn, "agent", "launcher.done" if ok else "launcher.failed", f"launcher_run:{ev.get('run_id')}")
