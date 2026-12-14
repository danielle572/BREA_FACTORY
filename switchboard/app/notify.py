"""TEXTS AND EMAILS (Stage 5). Used for support one-time codes and replies, and for the FALLBACK when Brea 3 is down.

Senders (DESIGN-SILENT CHOICE, the simplest well-known ones; Dee sets the keys on Railway herself, names only):
  - email: Resend (POST https://api.resend.com/emails, Bearer FALLBACK_EMAIL_API_KEY, from FALLBACK_EMAIL_FROM)
  - text:  Twilio (POST .../Accounts/<SID>/Messages.json, FALLBACK_SMS_API_KEY = "<Account SID>:<Auth token>",
           from FALLBACK_SMS_FROM)
Dee's own: DEE_ALERT_PHONE, DEE_ALERT_EMAIL. Nothing is sent when a key is missing; it says so plainly instead.

FALLBACK (switch FALLBACK_ALERTS, born OFF): when Brea 3 isn't answering (an urgent event still not accepted 5 minutes
after it was queued), urgent alerts go straight to Dee by text and email: one line plus a link, at most once an hour per
problem. Once Brea 3 accepts events again, nothing more goes this way."""
import logging
import os
from datetime import datetime, timezone

import httpx

from app import activity, switches

log = logging.getLogger("switchboard.notify")
STUCK_MIN = 5


def _env(n):
    return os.environ.get(n, "").strip()


def can_email() -> bool:
    return bool(_env("FALLBACK_EMAIL_API_KEY") and _env("FALLBACK_EMAIL_FROM"))


def can_text() -> bool:
    return ":" in _env("FALLBACK_SMS_API_KEY") and bool(_env("FALLBACK_SMS_FROM"))


def email(to: str, subject: str, text: str, client: httpx.Client | None = None) -> bool:
    if not (can_email() and to):
        return False
    c = client or httpx.Client(timeout=15)
    try:
        r = c.post("https://api.resend.com/emails", headers={"Authorization": f"Bearer {_env('FALLBACK_EMAIL_API_KEY')}"},
                   json={"from": _env("FALLBACK_EMAIL_FROM"), "to": [to], "subject": subject[:200], "text": text[:5000]})
        return r.status_code < 300
    except httpx.HTTPError as e:
        log.warning("email: %s", type(e).__name__)
        return False
    finally:
        if client is None:
            c.close()


def text(to: str, body: str, client: httpx.Client | None = None) -> bool:
    if not (can_text() and to):
        return False
    sid, token = _env("FALLBACK_SMS_API_KEY").split(":", 1)
    c = client or httpx.Client(timeout=15)
    try:
        r = c.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", auth=(sid, token),
                   data={"From": _env("FALLBACK_SMS_FROM"), "To": to, "Body": body[:320]})
        return r.status_code < 300
    except httpx.HTTPError as e:
        log.warning("text: %s", type(e).__name__)
        return False
    finally:
        if client is None:
            c.close()


def brea3_stuck(conn) -> list[dict]:
    """Urgent events Brea 3 hasn't accepted 5 minutes after they were queued (her door is down or not answering)."""
    return conn.execute("SELECT event_id, kind, payload FROM outbox WHERE level = 'urgent' AND status <> 'sent'"
                        " AND created_at < now() - make_interval(mins => %s) AND created_at > now() - interval '1 day'"
                        " ORDER BY id", (STUCK_MIN,)).fetchall()


def fallback(conn, public_url: str = "", now: datetime | None = None, client: httpx.Client | None = None) -> int:
    """Send stuck urgent alerts straight to Dee. FALLBACK_ALERTS off = nothing. Once an hour per problem."""
    if not switches.is_on(conn, "FALLBACK_ALERTS"):
        return 0
    now = now or datetime.now(timezone.utc)
    hour, sent = now.strftime("%Y-%m-%dT%H"), 0
    for ev in brea3_stuck(conn):
        key = (ev["payload"] or {}).get("problem_key") or ev["kind"]
        if not conn.execute("INSERT INTO fallback_sent (problem_key, hour) VALUES (%s, %s) ON CONFLICT DO NOTHING"
                            " RETURNING problem_key", (key[:200], hour)).fetchone():
            continue
        line = "Factory URGENT (Brea 3 isn't answering): " + str((ev["payload"] or {}).get("summary") or ev["kind"])[:200]
        link = (public_url.rstrip("/") + "/#review") if public_url else ""
        ch = []
        if text(_env("DEE_ALERT_PHONE"), f"{line} {link}".strip(), client):
            ch.append("text")
        if email(_env("DEE_ALERT_EMAIL"), "Factory: urgent (Brea 3 isn't answering)", f"{line}\n\n{link}", client):
            ch.append("email")
        conn.execute("UPDATE fallback_sent SET channels = %s WHERE problem_key = %s AND hour = %s",
                     (",".join(ch) or "none set up", key[:200], hour))
        activity.log(conn, "factory", "fallback.sent" if ch else "fallback.not_set_up", f"alert:{ev['event_id']}",
                     channels=",".join(ch))
        sent += 1 if ch else 0
    return sent
