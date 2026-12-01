"""ALERTS TO BREA: anything that needs Dee becomes a signed event to Brea 3 (outbox, retried), and Brea 3 sends
Dee's decision back signed (POST /brea/v1/decisions).

Outbound  POST <BREA3_ALERT_URL>
  Factory-Door-Id: <event id>        Factory-Door-Signature: t=<unix>,v1=<hex>   (secret FACTORY_TO_BREA3_SECRET)
  {"id", "type": "approval.needed", "occurred_at", "approval_id", "approval_kind", "summary", "details",
   "readback", "needs_screen_tap", "link"}
Inbound   POST /brea/v1/decisions     (secret BREA3_TO_FACTORY_SECRET, same headers)
  {"id", "approval_id", "decision": "approve" | "reject", "channel": "voice" | "text", "readback",
   "confirmation_text", "note"}
Switch ALERTS_TO_BREA off -> nothing is queued, nothing is sent, decisions are refused."""
import json
import logging
import time
from datetime import datetime, timezone

import httpx
from psycopg.types.json import Jsonb

from app import activity, approvals, signing, switches

log = logging.getLogger("switchboard.alerts")
MAX_TRIES = 8


def on_approval_created(conn, row) -> None:
    if not switches.is_on(conn, "ALERTS_TO_BREA"):
        return
    event_id = f"fsb-approval-{row['id']}"
    payload = {"id": event_id, "type": "approval.needed", "occurred_at": datetime.now(timezone.utc).isoformat(),
               "approval_id": row["id"], "approval_kind": row["kind"], "summary": row["summary"],
               "details": row["details"], "readback": row["readback"], "needs_screen_tap": row["changes_code"],
               "link": "/#desk"}
    conn.execute("INSERT INTO outbox (event_id, kind, payload, approval_id) VALUES (%s, 'approval.needed', %s, %s)"
                 " ON CONFLICT (event_id) DO NOTHING", (event_id, Jsonb(payload), row["id"]))


approvals.ON_CREATE.append(on_approval_created)


def send_pending(db, cfg, client: httpx.Client | None = None) -> int:
    """Send what's queued. Returns how many went out. Never raises."""
    sent = 0
    try:
        with db.connection() as conn:
            if not switches.is_on(conn, "ALERTS_TO_BREA"):
                return 0
            rows = conn.execute("SELECT * FROM outbox WHERE status IN ('queued', 'held') AND tries < %s ORDER BY id"
                                " LIMIT 20", (MAX_TRIES,)).fetchall()
        if not rows:
            return 0
        if not cfg.brea3_alert_url or not cfg.factory_to_brea3_secret:
            with db.connection() as conn:
                for r in rows:
                    conn.execute("UPDATE outbox SET status = 'held', last_error = %s WHERE id = %s",
                                 ("not set up yet (BREA3_ALERT_URL / FACTORY_TO_BREA3_SECRET)", r["id"]))
            return 0
        own = client is None
        client = client or httpx.Client(timeout=10)
        try:
            for r in rows:
                body = json.dumps(r["payload"], separators=(",", ":"), default=str).encode()
                t = str(int(time.time()))
                headers = {"Content-Type": "application/json", "Factory-Door-Id": r["event_id"],
                           "Factory-Door-Signature": signing.header(t, body, cfg.factory_to_brea3_secret[0])}
                try:
                    resp = client.post(cfg.brea3_alert_url, content=body, headers=headers)
                    ok, err = resp.status_code < 300, f"Brea 3 said {resp.status_code}"
                except httpx.HTTPError as e:
                    ok, err = False, f"no answer ({type(e).__name__})"
                with db.connection() as conn:
                    if ok:
                        conn.execute("UPDATE outbox SET status = 'sent', sent_at = now(), tries = tries + 1,"
                                     " last_error = NULL WHERE id = %s", (r["id"],))
                        activity.log(conn, "factory", "alert.sent", f"approval:{r['approval_id']}")
                        sent += 1
                    else:
                        conn.execute("UPDATE outbox SET tries = tries + 1, last_error = %s,"
                                     " status = CASE WHEN tries + 1 >= %s THEN 'failed' ELSE 'queued' END WHERE id = %s",
                                     (err, MAX_TRIES, r["id"]))
        finally:
            if own:
                client.close()
    except Exception as e:
        log.warning("alert sender: %s", type(e).__name__)
    return sent


def decision_from_brea(conn, cfg, signature: str | None, body: bytes) -> dict:
    switches.require(conn, "ALERTS_TO_BREA")
    signing.check(signature, body, cfg.brea3_to_factory_secret)
    try:
        ev = json.loads(body)
    except ValueError:
        raise approvals.Refused(400, "not JSON")
    if not isinstance(ev, dict) or not str(ev.get("id") or "").strip():
        raise approvals.Refused(400, "id is required")
    fresh = conn.execute("INSERT INTO seen_events (source, event_id) VALUES ('brea3', %s) ON CONFLICT DO NOTHING"
                         " RETURNING event_id", (str(ev["id"])[:120],)).fetchone()
    if not fresh:
        return {"ok": True, "duplicate": True}
    channel = ev.get("channel") if ev.get("channel") in ("voice", "text") else "voice"
    row = approvals.decide(conn, int(ev.get("approval_id") or 0), str(ev.get("decision") or ""), channel, "brea3",
                           note=ev.get("note"), confirmation_text=ev.get("confirmation_text"),
                           readback=ev.get("readback"))
    return {"ok": True, "status": row["status"],
            "message": "Waiting for Dee's tap on screen." if row["status"] == "waiting_tap" else "Done."}
