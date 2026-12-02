"""LAUNCHER ROOM: an allow-list. Each run needs approval (and a screen tap).

1. BREA_LAUNCHER .bat files. Start_Factory.bat is permanently banned, under any name or path. A launcher that kills
   by name is banned too (Dee's rule): taskkill /im or /fi, Stop-Process -Name, Get-Process <name> | Stop-Process.
   The agent re-reads each script before running it and refuses the same things.
2. Brea's avatar levers (Dee, 2026-12-01): Start Brea, Stop Brea, Restart Brea. Fixed commands only
   (powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\\BREA_UNREAL\\BreaControl\\brea_start.ps1 / brea_stop.ps1).
   Each script's SHA-256 is pinned (settings.avatar_pins); a changed script is refused until Dee approves the new
   fingerprint. Restart is at most once every 15 minutes. The five one-time "Brea - ..." Desktop shortcuts stay OFF."""
import json

from psycopg.types.json import Jsonb

from app import activity, approvals, switches

PERMANENT_BAN = ("start_factory.bat", "start_factory_task.xml")
OFF_THE_WALL = ("back_to_staging.bat", "full_rollback.bat", "go_to_production.bat", "keep_new_face.bat",
                "move_to_live_staging.bat", "move_live.ps1")
RESTART_GAP_MIN = 15
LEVER_NOTE = "Starting her (like the Start Brea icon) clears the watchdog's restart limits and GAVE_UP."

# Dee, 2026-12-02: the wall shows only Start / Stop / Restart Brea (and the chained Start_Factory, banned). The four
# BREA_LAUNCHER .bat files below restart services from before the rebuild and are OFF the wall: listed nowhere, refused if
# asked for. (Nothing listens on 5000/5001 any more; restart_brea3.bat would start the frozen old Brea 3.) The files in
# Desktop\BREA_LAUNCHER are never touched. ALLOW stays as the place a future approved .bat would go.
ALLOW: dict = {}
RETIRED = {
    "restart_brea3.bat": {"name": "Restart Brea 3 (5000 + 5001)", "banned": False,
                          "note": "Kills only by port PID. Starts BREA_BRAIN + BREA_WEBAPP (the old Brea 3)."},
    "restart_boss.bat": {"name": "Restart BOSS (5002)", "banned": True,
                         "note": "Banned: kills by window title (taskkill /fi WINDOWTITLE)."},
    "restart_factory.bat": {"name": "Restart old Factory (5003 + 5004)", "banned": True,
                            "note": "Banned: kills by window title, and starts the retired old Factory."},
    "restart_ngrok.bat": {"name": "Restart ngrok", "banned": True,
                          "note": "Banned: taskkill /im ngrok.exe (kills by image name)."},
}
AVATAR = {
    "avatar_start": {"name": "Start Brea", "action": "start", "scripts": ["brea_start.ps1"],
                     "note": "Starts her signalling server, then her, then the watchdog. " + LEVER_NOTE},
    "avatar_stop": {"name": "Stop Brea", "action": "stop", "scripts": ["brea_stop.ps1"],
                    "note": "Sets PAUSE (so the watchdog leaves her alone), then stops her and her signalling server, by PID."},
    "avatar_restart": {"name": "Restart Brea", "action": "restart", "scripts": ["brea_stop.ps1", "brea_start.ps1"],
                       "note": "Stop, confirm she's gone, then start. At most once every 15 minutes, so it never fights "
                               "the watchdog's 3-in-15 limit. " + LEVER_NOTE},
}
START_CODES = {0: "ok", 2: "busy", 3: "paused", 4: "port held", 5: "failed", 6: "failed", 7: "failed",
               8: "blocked by Smart App Control (never retried)"}


class LaunchError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def is_banned(file: str) -> tuple[bool, str]:
    f = file.replace("\\", "/").split("/")[-1].strip().lower()
    if f in PERMANENT_BAN or "start_factory" in f:
        return True, "Start_Factory.bat is permanently banned."
    if f in OFF_THE_WALL:
        return True, "The one-time 'Brea - ...' move tools stay off the Launcher Room wall."
    if f in AVATAR:
        return False, ""
    if f in RETIRED:
        return True, "Taken off the Launcher Room wall (Dee, 2026-12-02): " + RETIRED[f]["name"] + "."
    entry = ALLOW.get(f)
    if not entry:
        return True, "Not on the launcher allow-list."
    if entry["banned"]:
        return True, entry["note"]
    return False, ""


def pins(conn) -> dict:
    row = conn.execute("SELECT value FROM settings WHERE key = 'avatar_pins'").fetchone()
    return dict(row["value"]) if row else {}


def reported(conn) -> dict:
    """What the agent last saw on disk (read-only fingerprints from its status)."""
    row = conn.execute("SELECT data FROM aurora_status WHERE id = 1").fetchone()
    return (((row or {}).get("data") or {}).get("avatar_watch") or {}).get("scripts") or {}


def pin_status(conn) -> dict:
    p, r = pins(conn), reported(conn)
    return {name: {"pinned": p.get(name), "on_disk": r.get(name),
                   "match": (r.get(name) == p.get(name)) if r.get(name) else None} for name in ("brea_start.ps1", "brea_stop.ps1")}


def listing() -> list[dict]:
    return ([{"file": k, "kind": "avatar", "banned": False, **v} for k, v in AVATAR.items()] +
            [{"file": f, "kind": "bat", **e} for f, e in ALLOW.items()] +   # empty since 2026-12-02
            [{"file": "Start_Factory.bat", "kind": "bat", "name": "Start_Factory", "banned": True, "note": "Permanently banned."}])


def request_run(conn, file: str, actor: str) -> dict:
    switches.require(conn, "LAUNCHERS")
    banned, why = is_banned(file)
    if banned:
        activity.log(conn, actor, "launcher.refused", "launcher:" + file[:80], reason=why)
        raise LaunchError(403, why)
    key = file.lower()
    if key in AVATAR:
        lever = AVATAR[key]
        st = pin_status(conn)
        changed = [n for n in lever["scripts"] if st[n]["match"] is False]
        if changed:
            raise LaunchError(409, f"{', '.join(changed)} changed since Dee approved it. Approve the new fingerprint first.")
        if lever["action"] == "restart":
            recent = conn.execute(
                "SELECT 1 FROM launcher_runs WHERE launcher = 'avatar_restart' AND status NOT IN ('rejected')"
                " AND created_at > now() - make_interval(mins => %s) LIMIT 1", (RESTART_GAP_MIN,)).fetchone()
            if recent:
                raise LaunchError(429, "Restart Brea is limited to once every 15 minutes (so it never fights the watchdog).")
        entry = lever
        summary = f"{lever['name']} on the Aurora. {lever['note']}"
    else:
        entry = ALLOW[key]
        summary = f"Run {file} on the Aurora. {entry['note']}"
    run = conn.execute("INSERT INTO launcher_runs (launcher) VALUES (%s) RETURNING *", (key,)).fetchone()
    aid = approvals.create(conn, "approve", "launcher", run["id"], f"Run launcher {entry['name']}", summary,
                           {"file": key}, changes_code=True, created_by=actor)
    conn.execute("UPDATE launcher_runs SET approval_id = %s WHERE id = %s", (aid, run["id"]))
    activity.log(conn, actor, "launcher.requested", f"launcher_run:{run['id']}", file=key)
    return {"run_id": run["id"], "approval_id": aid}


def request_new_pins(conn, actor: str) -> dict:
    """The avatar lane changed a script: Dee approves the new fingerprint (critical, with a note and a tap)."""
    st = pin_status(conn)
    new = {n: v["on_disk"] for n, v in st.items() if v["on_disk"] and v["match"] is False}
    if not new:
        raise LaunchError(409, "Nothing to approve: the fingerprints on disk match (or the agent hasn't reported yet).")
    aid = approvals.create(conn, "critical", "avatar_pin", None, "Approve new fingerprints for Brea's levers",
                           "The avatar lane changed " + ", ".join(new) + ". Approving lets the Factory run the new version.",
                           {"new_pins": new, "old_pins": {n: st[n]["pinned"] for n in new}}, changes_code=True,
                           created_by=actor)
    return {"approval_id": aid}


def _hook(conn, approval_row, status):
    conn.execute("UPDATE launcher_runs SET status = %s WHERE id = %s AND status = 'awaiting_approval'",
                 ("approved" if status == "approved" else "rejected", approval_row["subject_id"]))


def _pin_hook(conn, approval_row, status):
    if status != "approved":
        return
    p = pins(conn)
    p.update(approval_row["details"].get("new_pins") or {})
    conn.execute("UPDATE settings SET value = %s WHERE key = 'avatar_pins'", (Jsonb(p),))
    activity.log(conn, "dee", "avatar.pins_approved", "settings:avatar_pins", scripts=list(p))


approvals.HOOKS["launcher"] = _hook
approvals.HOOKS["avatar_pin"] = _pin_hook


def ready_to_send(conn) -> list[dict]:
    if not switches.is_on(conn, "LAUNCHERS"):
        return []
    rows = conn.execute("UPDATE launcher_runs SET status = 'sent' WHERE status = 'approved' RETURNING *").fetchall()
    frames, current = [], pins(conn)
    for r in rows:
        if r["launcher"] in AVATAR:
            lever = AVATAR[r["launcher"]]
            frames.append({"t": "avatar", "run_id": r["id"], "action": lever["action"],
                           "pins": {n: current.get(n) for n in lever["scripts"]}})
        else:
            frames.append({"t": "launch", "run_id": r["id"], "file": r["launcher"]})
    return frames


def on_result(conn, ev: dict) -> None:
    ok = bool(ev.get("ok"))
    text = str(ev.get("message") or "")[:600]
    tail = [str(x)[:200] for x in (ev.get("watchdog") or [])][-8:]
    if tail:
        text += "\n\nLatest watchdog.log lines:\n" + "\n".join(tail)
    conn.execute("UPDATE launcher_runs SET status = %s, result = %s WHERE id = %s",
                 ("done" if ok else "failed", text[:2000], int(ev.get("run_id") or 0)))
    activity.log(conn, "agent", "launcher.done" if ok else "launcher.failed", f"launcher_run:{ev.get('run_id')}",
                 code=ev.get("code"))
