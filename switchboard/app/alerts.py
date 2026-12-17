"""ALERTS TO BREA: anything that needs Dee becomes a signed event to Brea 3 (outbox, retried), and Brea 3 sends
Dee's decision back signed (POST /brea/v1/decisions).

Outbound  POST <BREA3_ALERT_URL>
  Factory-Door-Id: <event id>        Factory-Door-Signature: t=<unix>,v1=<hex>   (secret FACTORY_TO_BREA3_SECRET)
  {"id", "type": "approval.needed", "occurred_at", "approval_id", "approval_kind", "summary", "details",
   "readback", "needs_screen_tap", "link"}
Inbound   POST /brea/v1/decisions     (secret BREA3_TO_FACTORY_SECRET, same headers)
  {"id", "approval_id", "decision": "approve" | "reject", "channel": "voice" | "text", "readback",
   "confirmation_text", "note"}
Every event carries a level (urgent | needs_you | fyi) and a "push" flag (urgent only). Once a day a FYI daily
summary goes out for Brea's morning and evening briefings.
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


# Alert levels (Dee, 2026-12-01). Brea 3 is Dee's one window for alerts, approvals and completed work.
#   urgent    - a system down, a backup failed: sent right away AND pushed to Dee's phone
#   needs_you - approvals: a quiet "Needs your attention" item, and mentioned in the next briefing
#   fyi       - completed work, routine: in the briefing only (the daily summary), never a ping
LEVELS = ("urgent", "needs_you", "fyi")
AGENT_DOWN_MIN = 10


def emit(conn, event_id: str, kind: str, level: str, summary: str, details: dict | None = None,
         approval_id: int | None = None, extra: dict | None = None) -> bool:
    """Queue one signed event for Brea 3. With ALERTS_TO_BREA off: nothing. The same event id is never queued twice."""
    if level not in LEVELS:
        raise ValueError("unknown alert level")
    if not switches.is_on(conn, "ALERTS_TO_BREA"):
        return False
    payload = {"id": event_id, "type": kind, "level": level, "push": level == "urgent",
               "briefing": level in ("needs_you", "fyi"), "occurred_at": datetime.now(timezone.utc).isoformat(),
               "summary": summary, "details": details or {}, **(extra or {})}
    if "explain" not in payload and switches.is_on(conn, "BREA_SEES_ALL"):
        payload["explain"] = explain_for(kind, level, summary)
    row = conn.execute("INSERT INTO outbox (event_id, kind, payload, approval_id, level) VALUES (%s, %s, %s, %s, %s)"
                       " ON CONFLICT (event_id) DO NOTHING RETURNING id",
                       (event_id, kind, Jsonb(payload), approval_id, level)).fetchone()
    if row:
        activity.log(conn, "factory", "alert.queued", f"alert:{event_id}", level=level, alert_kind=kind)
    return bool(row)


def explain_for(kind: str, level: str, summary: str) -> dict:
    """Plain English for Brea 3 on a message that isn't a Review room item (Dee, Dec 17)."""
    why = {"urgent": "Something is broken or at risk and needs you now.",
           "needs_you": "It's waiting for your decision in the Factory.",
           "fyi": "Just so you know: nothing to do."}[level]
    choices = ("Open it in the Factory to see it and decide; nothing happens until you do." if level != "fyi"
               else "Nothing to choose: it's for your briefing.")
    if kind == "marketing.review_ready":
        choices = ("Open the post preview: each post needs your tap before it can be posted; skipping one means it "
                   "isn't posted.")
    return {"what": " ".join(str(summary or "").split())[:300], "why": why, "choices": choices}


def on_approval_created(conn, row) -> None:
    if row["subject_type"] == "marketing_week":       # its own heads-up (marketing.review_ready) is the one alert
        return
    extra = {"approval_id": row["id"], "approval_kind": row["kind"], "readback": row["readback"],
             "needs_screen_tap": row["changes_code"], "link": f"/r/a{row['id']}"}
    if switches.is_on(conn, "BREA_SEES_ALL"):
        from app import brea_explain
        e = brea_explain.item(row)
        extra["explain"] = {"what": e["what"], "why": e["why"],
                            "choices": f"Approve: {e['approve']} {e['not_now']} Reject: {e['reject']}"}
    emit(conn, f"fsb-approval-{row['id']}", "approval.needed", "needs_you", row["summary"], row["details"],
         approval_id=row["id"], extra=extra)


approvals.ON_CREATE.append(on_approval_created)


# ── URGENT ─────────────────────────────────────────────────────────────────────────────────────────────────────
def check_status_urgent(conn, data: dict) -> None:
    """Called whenever the Aurora reports. A failed backup (the avatar lane's, as read by the night shift) is URGENT."""
    b = ((data or {}).get("night") or {}).get("backup") or {}
    if b.get("ran") and (str(b.get("result")) != "OK" or b.get("errors")):
        errs = "; ".join(str(e) for e in (b.get("errors") or [])[:3]) or str(b.get("result"))
        emit(conn, f"fsb-urgent-backup-{b.get('last_run')}", "factory.urgent", "urgent",
             f"The overnight backup had problems: {errs}", {"backup": b})


def agent_down(conn, since_iso: str, minutes: int) -> None:
    emit(conn, f"fsb-urgent-agent-{since_iso}", "factory.urgent", "urgent",
         f"The Aurora agent has been offline for {minutes} minutes, so the Factory can't see or reach the Aurora.",
         {"offline_since": since_iso})


# ── the daily summary (FYI; Brea 3 folds it into her morning and evening briefings) ───────────────────────────────
def daily_summary(conn) -> dict:
    row = conn.execute("SELECT at, data FROM aurora_status WHERE id = 1").fetchone()
    data = (row or {}).get("data") or {}
    night, aw, av = data.get("night") or {}, data.get("avatar_watch") or {}, data.get("avatar") or {}
    watch, backup = night.get("watch") or {}, night.get("backup") or {}
    jobs = conn.execute("SELECT status, count(*) AS n FROM jobs WHERE finished_at > now() - interval '24 hours'"
                        " GROUP BY status").fetchall()
    leads = conn.execute("SELECT source, count(*) AS n FROM leads WHERE created_at > now() - interval '24 hours'"
                         " GROUP BY source").fetchall()
    cases_open = conn.execute("SELECT count(*) AS n FROM cases WHERE status <> 'closed'").fetchone()["n"]
    cases_new = conn.execute("SELECT count(*) AS n FROM cases WHERE opened_at > now() - interval '24 hours'").fetchone()["n"]
    cases_closed = conn.execute("SELECT count(*) AS n FROM cases WHERE closed_at > now() - interval '24 hours'").fetchone()["n"]
    waiting = conn.execute("SELECT id, title, subject_type FROM approvals WHERE status IN ('pending', 'waiting_tap')"
                           " ORDER BY id").fetchall()
    cleanups = [w for w in waiting if w["subject_type"] == "cleanup"]
    lines = []
    if backup.get("ran"):
        lines.append(f"Backup: {backup.get('result')} at {backup.get('last_run')} ({backup.get('summary') or 'no details'})"
                     + (f"; D: {backup.get('d_free_gb')} GB free" if backup.get("d_free_gb") is not None else ""))
    elif backup:
        lines.append("Backup: the avatar lane's backup hasn't run yet.")
    if night.get("cleanup"):
        lines.append("Cleanup report ready (nothing moved).")
    lines.append(f"Cleanups waiting for your approval: {len(cleanups)}.")
    mem = watch.get("avatar_private_gb", av.get("private_gb"))
    lines.append(f"Brea's avatar: {'running' if av.get('running') else 'not running'}"
                 + (f", memory {mem} GB" if mem is not None else "")
                 + f", watchdog restarts in 24 h: {aw.get('restarts_24h', 0)}.")
    done = {j["status"]: j["n"] for j in jobs}
    lines.append("Builds finished: " + (", ".join(f"{n} {s}" for s, n in sorted(done.items())) or "none") + ".")
    lines.append("New sign-ups: " + (", ".join(f"{l['n']} from {l['source']}" for l in leads) or "none") + ".")
    lines.append(f"Support: {cases_new} new, {cases_closed} closed, {cases_open} open.")
    if waiting:
        lines.append(f"Waiting for you: {len(waiting)} approval(s): " + "; ".join(w["title"] for w in waiting[:5]) + ".")
    return {"date": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "lines": lines,
            "night": {"backup": backup, "cleanup_ready": bool(night.get("cleanup")), "watch": watch},
            "cleanups_waiting": [dict(c) for c in cleanups], "avatar": {"running": av.get("running"), "memory_gb": mem,
            "restarts_24h": aw.get("restarts_24h", 0), "last_restart": aw.get("last_restart")},
            "builds_finished": done, "new_signups": {l["source"]: l["n"] for l in leads},
            "support": {"new": cases_new, "closed": cases_closed, "open": cases_open},
            "approvals_waiting": [{"id": w["id"], "title": w["title"]} for w in waiting]}


def summary_hour(conn) -> int:
    row = conn.execute("SELECT value FROM settings WHERE key = 'daily_summary_utc_hour'").fetchone()
    try:
        return int(row["value"]) if row else 11
    except (TypeError, ValueError):
        return 11


def maybe_send_daily(conn, now: datetime | None = None) -> bool:
    """Once a day, at or after the set hour (UTC): one FYI daily summary. Never twice for the same day."""
    now = now or datetime.now(timezone.utc)
    if not switches.is_on(conn, "ALERTS_TO_BREA") or now.hour < summary_hour(conn):
        return False
    if conn.execute("SELECT 1 FROM outbox WHERE event_id = %s", (f"fsb-daily-{now.strftime('%Y-%m-%d')}",)).fetchone():
        return False
    s = daily_summary(conn)
    return emit(conn, f"fsb-daily-{now.strftime('%Y-%m-%d')}", "factory.daily_summary", "fyi",
                "The Factory's daily summary (for Dee's morning and evening briefings).", s)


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
