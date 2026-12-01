"""The one append-only activity log. Every change, decision and event writes a line here (the database refuses
UPDATE / DELETE / TRUNCATE on this table). Never write secrets, vault contents, file contents or transcript text."""
from psycopg.types.json import Jsonb

NEVER_LOG = ("password", "secret", "token", "key", "envelope", "ct", "content", "transcript")


def _scrub(detail: dict) -> dict:
    out = {}
    for k, v in (detail or {}).items():
        if any(w == k.lower() or w in k.lower().split("_") for w in NEVER_LOG):
            out[k] = "[not logged]"
        elif isinstance(v, str):
            out[k] = v[:500]
        else:
            out[k] = v
    return out


def log(conn, actor: str, kind: str, about: str = "", **detail) -> None:
    conn.execute("INSERT INTO activity_log (actor, kind, subject, detail) VALUES (%s, %s, %s, %s)",
                 (actor, kind, about, Jsonb(_scrub(detail))))


def recent(conn, limit: int = 100) -> list[dict]:
    return conn.execute("SELECT id, at, actor, kind, subject, detail FROM activity_log ORDER BY id DESC LIMIT %s",
                        (min(int(limit), 500),)).fetchall()
