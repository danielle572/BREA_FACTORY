"""SIGNED LANE DOORS (Stage 1, Dee Dec 13): ONE approval path. Other lanes send items INTO the Review room through
their own signed door, and Dee's answer goes BACK to that lane, signed and retried. Each door has its own switch, born
OFF (DOOR_BREA3, DOOR_BOSS_REBUILD, DOOR_BREA_EXECUTIVE).

In   POST /doors/v1/<lane>/items     Factory-Door-Signature: t=<unix>,v1=<hex>   (secret DOOR_SECRET_<LANE>, + _PREVIOUS)
     {"id": "<the lane's own item id>", "type": one of the lane's allow-list, "title", "summary", "details": {},
      "changes_code": bool}
     -> {"ok": true, "review_item": <id>}   (the same id again = the same item, never a second one)
Back POST <DOOR_ANSWER_URL_<LANE>>     the same signature header, signed with DOOR_SECRET_<LANE>
     {"id": "fsb-answer-<review item>", "item_id": "<the lane's id>", "decision": "approved" | "rejected",
      "decided_at", "channel", "note"}
     Retried with growing waits (1, 2, 4 … 60 minutes), up to MAX_TRIES. With the lane's switch off nothing is sent.
Anything that changes code always needs Dee's tap on screen (approvals.decide)."""
import json
import logging
import time
from datetime import datetime, timezone

import httpx
from psycopg.types.json import Jsonb

from app import activity, approvals, hardrule, signing, switches

log = logging.getLogger("switchboard.doors")
LANES = {"BREA3": "Brea 3", "BOSS_REBUILD": "The BOSS", "BREA_EXECUTIVE": "Brea Executive"}
# What each lane may send in (the allow-list). Anything else is refused.
ALLOW = {
    "BREA3": ("decision", "draft", "note"),
    "BOSS_REBUILD": ("decision", "code_change", "note"),
    "BREA_EXECUTIVE": ("decision", "code_change", "note"),
}
MAX_TRIES = 10


class DoorError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def switch_for(lane: str) -> str:
    return "DOOR_" + lane


def receive(conn, cfg, lane: str, signature: str | None, body: bytes) -> dict:
    lane = (lane or "").upper()
    if lane not in LANES:
        raise DoorError(404, "No such door.")
    if not switches.is_on(conn, switch_for(lane)):
        raise switches.SwitchOff(switch_for(lane))
    try:
        signing.check(signature, body, cfg.door_secrets.get(lane, []))
    except signing.BadSignature as e:
        raise DoorError(e.code, e.message)
    try:
        ev = json.loads(body)
        assert isinstance(ev, dict)
    except (ValueError, AssertionError):
        raise DoorError(400, "not JSON")
    item_id = str(ev.get("id") or "").strip()[:120]
    typ = str(ev.get("type") or "").strip()
    title = str(ev.get("title") or "").strip()
    if not item_id or not title:
        raise DoorError(400, "id and title are required")
    if typ not in ALLOW[lane]:
        raise DoorError(403, f"'{typ}' isn't on {LANES[lane]}'s allow-list.")
    details = ev.get("details") if isinstance(ev.get("details"), dict) else {}
    summary = str(ev.get("summary") or title)
    forbidden, reason = hardrule.is_forbidden(title, summary, details)
    if forbidden:
        raise DoorError(403, reason)
    seen = conn.execute("SELECT id FROM approvals WHERE from_lane = %s AND lane_item_id = %s",
                        (lane, item_id)).fetchone()
    if seen:
        return {"ok": True, "review_item": seen["id"], "duplicate": True}
    aid = approvals.create(conn, "approve", "lane_item", None, f"{LANES[lane]}: {title}", summary,
                           {**details, "type": typ}, changes_code=bool(ev.get("changes_code")) or typ == "code_change",
                           created_by=lane.lower())
    conn.execute("UPDATE approvals SET from_lane = %s, lane_item_id = %s WHERE id = %s", (lane, item_id, aid))
    activity.log(conn, lane.lower(), "door.item_in", f"approval:{aid}", lane=lane, item_type=typ)
    return {"ok": True, "review_item": aid}


def on_decided(conn, row, status: str) -> None:
    """approvals hook for lane items: queue the signed answer back (sent by send_pending)."""
    lane = row.get("from_lane")
    if not lane:
        return
    payload = {"id": f"fsb-answer-{row['id']}", "item_id": row.get("lane_item_id"), "decision": status,
               "decided_at": datetime.now(timezone.utc).isoformat(), "channel": row.get("channel"),
               "note": (row.get("note") or "")[:500]}
    conn.execute("INSERT INTO door_outbox (lane, event_id, payload) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                 (lane, payload["id"], Jsonb(payload)))
    activity.log(conn, "factory", "door.answer_queued", f"approval:{row['id']}", lane=lane, decision=status)


approvals.HOOKS["lane_item"] = on_decided


def send_pending(db, cfg, client: httpx.Client | None = None) -> int:
    """Send queued answers whose lane door is on. Never raises. Returns how many went out."""
    sent = 0
    try:
        with db.connection() as conn:
            rows = conn.execute("SELECT * FROM door_outbox WHERE status IN ('queued', 'held') AND next_try_at <= now()"
                                " ORDER BY id LIMIT 20").fetchall()
            rows = [r for r in rows if switches.is_on(conn, switch_for(r["lane"]))]
        own = client is None
        client = client or (httpx.Client(timeout=10) if rows else None)
        try:
            for r in rows:
                url, keys = cfg.door_answer_urls.get(r["lane"], ""), cfg.door_secrets.get(r["lane"], [])
                if not url or not keys:
                    with db.connection() as conn:
                        conn.execute("UPDATE door_outbox SET status = 'held', last_error = %s, next_try_at = now() +"
                                     " interval '10 minutes' WHERE id = %s",
                                     (f"not set up yet (DOOR_ANSWER_URL_{r['lane']} / DOOR_SECRET_{r['lane']})", r["id"]))
                    continue
                body = json.dumps(r["payload"], separators=(",", ":"), default=str).encode()
                headers = {"Content-Type": "application/json", "Factory-Door-Id": r["event_id"],
                           "Factory-Door-Signature": signing.header(str(int(time.time())), body, keys[0])}
                try:
                    resp = client.post(url, content=body, headers=headers)
                    ok, err = resp.status_code < 300, f"the lane said {resp.status_code}"
                except httpx.HTTPError as e:
                    ok, err = False, f"no answer ({type(e).__name__})"
                with db.connection() as conn:
                    if ok:
                        conn.execute("UPDATE door_outbox SET status = 'sent', sent_at = now(), tries = tries + 1,"
                                     " last_error = NULL WHERE id = %s", (r["id"],))
                        activity.log(conn, "factory", "door.answer_sent", f"door:{r['lane']}", event=r["event_id"])
                        sent += 1
                    else:
                        wait = min(60, 2 ** r["tries"])
                        conn.execute("UPDATE door_outbox SET tries = tries + 1, last_error = %s, next_try_at = now() +"
                                     " make_interval(mins => %s), status = CASE WHEN tries + 1 >= %s THEN 'failed'"
                                     " ELSE 'queued' END WHERE id = %s", (err, wait, MAX_TRIES, r["id"]))
        finally:
            if own and client is not None:
                client.close()
    except Exception as e:
        log.warning("door sender: %s", type(e).__name__)
    return sent
