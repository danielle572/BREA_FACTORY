"""Every feature sits behind a switch, OFF by default. With a switch off the feature does nothing."""
from fastapi import HTTPException

from app import activity

ALL = ("INTAKE", "ALERTS_TO_BREA", "NIGHT_BACKUP", "NIGHT_CLEANUP", "SUPPORT", "BENCHES", "ARCHITECT",
       "FILE_ROOM", "LAUNCHERS", "VAULT", "REVIEW", "MARKETING", "MARKETING_BUFFER",
       # Stage 1 (Dec 13): Brea's voice, the board + idea pad, and one signed door per lane
       "BREA_VOICE", "STATUS_BOARD", "DOOR_BREA3", "DOOR_BOSS_REBUILD", "DOOR_BREA_EXECUTIVE",
       # Stage 4: the design room (shows only)
       "DESIGN_ROOM",
       # Stage 5: support from anywhere
       "SUPPORT_CHAT", "SUPPORT_EMAIL", "WATCHDOG", "FALLBACK_ALERTS",
       # Dec 17: Brea can read what Dee sees
       "BREA_SEES_ALL",
       # Dec 19: outside keys go into the app (Keys and connections)
       "KEYS_ROOM")


class SwitchOff(Exception):
    def __init__(self, key: str):
        super().__init__(key)
        self.key = key


def is_on(conn, key: str) -> bool:
    row = conn.execute("SELECT is_on FROM switches WHERE key = %s", (key,)).fetchone()
    return bool(row and row["is_on"])


def require(conn, key: str) -> None:
    if not is_on(conn, key):
        raise SwitchOff(key)


def all_states(conn) -> dict:
    rows = conn.execute("SELECT key, is_on, changed_at, changed_by FROM switches ORDER BY key").fetchall()
    return {r["key"]: {"on": r["is_on"], "changed_at": r["changed_at"], "changed_by": r["changed_by"]} for r in rows}


def set_switch(conn, key: str, on: bool, actor: str) -> None:
    if key not in ALL:
        raise HTTPException(404, "No such switch")
    conn.execute("UPDATE switches SET is_on = %s, changed_at = now(), changed_by = %s WHERE key = %s", (on, actor, key))
    activity.log(conn, actor, "switch.on" if on else "switch.off", "switch:" + key)
