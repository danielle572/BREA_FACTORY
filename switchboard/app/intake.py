"""INTAKE: signed lead events from BOSS HQ and askbrea HQ become boxes on the Loading dock.
POST /intake/v1/events
  Factory-Source: boss_hq | brea_hq
  Factory-Event-Id: <the event's id>  (also in the body as "id")
  Factory-Signature: t=<unix>,v1=<hex>   (see signing.py)
Body: {"id", "type": "lead.created" | "lead.stage", "occurred_at", "lead": {"ref", "business", "kind", "name",
       "email", "phone", "note", "stage"}}
Unsigned / wrong / too old -> 401, nothing stored. Seen id -> 200 duplicate. Switch INTAKE off -> nothing at all."""
import json

from app import activity, signing

SOURCES = ("boss_hq", "brea_hq")
STAGES = ("new", "replied", "onboarding", "live")


class IntakeError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def masked(email: str) -> str:
    if "@" not in email:
        return ""
    name, _, domain = email.partition("@")
    return (name[:1] + "***@" + domain) if name else "***@" + domain


def _s(v, n=200) -> str:
    return str(v or "").strip()[:n]


def receive(conn, secrets_by_source: dict, source: str | None, signature: str | None, body: bytes) -> dict:
    if source not in SOURCES:
        raise IntakeError(400, "unknown source")
    try:
        signing.check(signature, body, secrets_by_source.get(source, []))
    except signing.BadSignature as e:
        raise IntakeError(e.code, e.message)
    try:
        ev = json.loads(body)
    except ValueError:
        raise IntakeError(400, "not JSON")
    if not isinstance(ev, dict) or not _s(ev.get("id")) or not isinstance(ev.get("lead"), dict):
        raise IntakeError(400, "id and lead are required")
    event_id = _s(ev["id"], 120)
    fresh = conn.execute("INSERT INTO seen_events (source, event_id) VALUES (%s, %s) ON CONFLICT DO NOTHING"
                         " RETURNING event_id", (source, event_id)).fetchone()
    if not fresh:
        return {"ok": True, "duplicate": True}
    lead = ev["lead"]
    ref = _s(lead.get("ref"), 120)
    if not ref:
        raise IntakeError(400, "lead.ref is required")
    typ = ev.get("type", "lead.created")
    if typ == "lead.stage":
        stage = _s(lead.get("stage")).lower()
        if stage not in STAGES:
            raise IntakeError(400, "unknown stage")
        row = conn.execute("SELECT id FROM leads WHERE source = %s AND ref = %s", (source, ref)).fetchone()
        if not row:
            raise IntakeError(404, "no such lead")
        move(conn, row["id"], stage, source, _s(lead.get("note"), 500))
        return {"ok": True, "lead_id": row["id"]}
    row = conn.execute(
        "INSERT INTO leads (source, ref, business, kind, name, email, phone, note) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)"
        " ON CONFLICT (source, ref) DO UPDATE SET updated_at = now() RETURNING id, (xmax = 0) AS added",
        (source, ref, _s(lead.get("business")), _s(lead.get("kind"), 40), _s(lead.get("name")),
         _s(lead.get("email")), _s(lead.get("phone"), 40), _s(lead.get("note"), 1000))).fetchone()
    if row["added"]:
        conn.execute("INSERT INTO lead_history (lead_id, stage, actor, note) VALUES (%s, 'new', %s, 'arrived')",
                     (row["id"], source))
    activity.log(conn, source, "lead.arrived" if row["added"] else "lead.repeat", f"lead:{row['id']}",
                 email=masked(_s(lead.get("email"))), lead_kind=_s(lead.get("kind"), 40))
    return {"ok": True, "lead_id": row["id"]}


def move(conn, lead_id: int, stage: str, actor: str, note: str = "") -> None:
    if stage not in STAGES:
        raise IntakeError(400, "unknown stage")
    n = conn.execute("UPDATE leads SET stage = %s, updated_at = now() WHERE id = %s", (stage, lead_id)).rowcount
    if not n:
        raise IntakeError(404, "no such lead")
    conn.execute("INSERT INTO lead_history (lead_id, stage, actor, note) VALUES (%s, %s, %s, %s)",
                 (lead_id, stage, actor, note))
    activity.log(conn, actor, "lead.stage", f"lead:{lead_id}", stage=stage)


def board(conn) -> list[dict]:
    leads = conn.execute("SELECT * FROM leads ORDER BY created_at DESC LIMIT 300").fetchall()
    for l in leads:
        l["history"] = conn.execute("SELECT at, stage, actor, note FROM lead_history WHERE lead_id = %s ORDER BY id",
                                    (l["id"],)).fetchall()
    return leads
