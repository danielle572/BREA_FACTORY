"""BUFFER SENDING for @thebossapp (Stage 3). Built, behind MARKETING_BUFFER (born OFF). Dee connects Buffer later.

Only posts Dee approved on screen are ever in mkt_queue (the database refuses anything else). At each post's own time
(7 PM Toronto), with MARKETING and MARKETING_BUFFER on, the post is checked again (the launch wording for TODAY, the live
list, the media still matching its fingerprint) and then handed to Buffer. The result is reported back on the post:
posted, held (with the reason, e.g. a placeholder or the wording no longer fits the date) or failed (after retries),
in the activity log, and to Brea 3 when ALERTS_TO_BREA is on.

Buffer's API (developers.buffer.com, read Dec 13): ONE GraphQL endpoint https://api.buffer.com, `Authorization: Bearer
<token>`, mutation createPost(input: {text, channelId, schedulingType: automatic, mode: shareNow, assets, metadata}),
answer = PostActionSuccess { post { id } } or MutationError { message }. NOT CONFIRMED from a verbatim example: the asset
shape ({image: {url}} / {video: {url}}) and the Instagram metadata wrapper ({instagram: {type, shouldShareToFeed}}).
Check both against the reference when Dee connects Buffer.
Dec 15 (docs re-read, overnight Stage D): Buffer's examples attach media by an UPLOADED asset's id
({image: {id}} / {video: {id, metadata: {thumbnailOffset}}}), not by a url. So the asset part below is expected to be
refused: before the first real post, upload the approved file (hosting-media guide) and post with its id. Instagram
metadata {instagram: {type: post|reel|story, shouldShareToFeed}} IS confirmed. Drafts: saveToDraft: true. See
CONNECT_BUFFER_CHECKLIST.html step 7. MARKETING_BUFFER stays OFF until then.
Variables (names only): BUFFER_ACCESS_TOKEN, BUFFER_CHANNEL_ID (the @thebossapp channel)."""
import hashlib
import hmac
import logging
import os
import time
from datetime import datetime, timezone

import httpx

from app import activity, alerts, marketing, switches

log = logging.getLogger("switchboard.buffer")
URL = "https://api.buffer.com"
MAX_TRIES = 5
LINK_TTL = 6 * 3600
MUTATION = """mutation Post($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""


def keys() -> dict:
    return {"token": os.environ.get("BUFFER_ACCESS_TOKEN", "").strip(),
            "channel": os.environ.get("BUFFER_CHANNEL_ID", "").strip()}


def media_link(cfg, sha: str, now: float | None = None) -> str:
    """A short-lived public link to one approved file (Buffer has to fetch it). Signed with the session secret."""
    exp = int((now or time.time()) + LINK_TTL)
    sig = hmac.new(cfg.session_secret.encode(), f"{sha}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    return f"{cfg.public_url.rstrip('/')}/m/{sha}?e={exp}&s={sig}"


def link_ok(cfg, sha: str, exp: str, sig: str) -> bool:
    try:
        if int(exp) < time.time():
            return False
    except ValueError:
        return False
    want = hmac.new(cfg.session_secret.encode(), f"{sha}.{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    return bool(cfg.session_secret) and hmac.compare_digest(want, sig or "")


def _hold(conn, q, why: str, state: str = "held") -> dict:
    conn.execute("UPDATE mkt_queue SET state = %s, last_error = %s, tries = tries + 1 WHERE id = %s", (state, why, q["id"]))
    activity.log(conn, "factory", f"marketing.{state}", f"post:{q['post_id']}", why=why[:200])
    alerts.emit(conn, f"mkt-{state}-{q['post_id']}-{int(time.time() // 3600)}", f"marketing.{state}", "needs_you",
                f"A post for {q['planned_at']:%b %d} was {state}: {why}", {"post_id": q["post_id"]})
    return {"post_id": q["post_id"], "state": state, "why": why}


def checks_before_posting(conn, q, v, today) -> list[str]:
    """Checked again right before posting: the media, the live list, and (Brea's posts) today's launch wording."""
    from app import marketing_brea
    bad = marketing.media_problems(v["media"], conn) + marketing.check(conn, v["caption"], v["hashtags"], v["claims"])["approve"]
    if v["created_by"] == "brea":
        bad += marketing_brea.wording_problems(v["caption"], today, marketing_brea.offer_on(conn))
    return bad


def send_due(db, cfg, client: httpx.Client | None = None, now: datetime | None = None) -> list[dict]:
    """Hand every due, approved post to Buffer. Never raises. MARKETING_BUFFER off = nothing at all."""
    out = []
    try:
        with db.connection() as conn:
            if not (switches.is_on(conn, "MARKETING") and switches.is_on(conn, "MARKETING_BUFFER")):
                return []
            now = now or datetime.now(timezone.utc)
            rows = conn.execute("SELECT * FROM mkt_queue WHERE state = 'in_factory' AND planned_at <= %s ORDER BY"
                                " planned_at LIMIT 5", (now,)).fetchall()
        k = keys()
        own = client is None
        client = client or (httpx.Client(timeout=30) if rows else None)
        try:
            for q in rows:
                with db.connection() as conn:
                    v = conn.execute("SELECT * FROM mkt_versions WHERE post_id = %s AND number = %s",
                                     (q["post_id"], q["version"])).fetchone()
                    if not k["token"] or not k["channel"]:
                        out.append(_hold(conn, q, "Buffer isn't connected yet (BUFFER_ACCESS_TOKEN / BUFFER_CHANNEL_ID)."))
                        continue
                    if not cfg.public_url or not cfg.session_secret:
                        out.append(_hold(conn, q, "The Factory's address isn't set, so Buffer can't fetch the picture."))
                        continue
                    bad = checks_before_posting(conn, q, v, now.astimezone(marketing.TORONTO).date())
                    if bad:
                        out.append(_hold(conn, q, " ".join(bad)[:400]))
                        continue
                text = v["caption"] + ("\n\n" + " ".join(v["hashtags"]) if v["hashtags"] else "")
                assets = [{"video" if m["kind"] == "video" else "image": {"url": media_link(cfg, m["sha256"])}}
                          for m in v["media"]]
                body = {"query": MUTATION, "variables": {"input": {
                    "text": text, "channelId": k["channel"], "schedulingType": "automatic", "mode": "shareNow",
                    "assets": assets, "metadata": {"instagram": {"type": "reel" if v["post_type"] == "reel" else "post",
                                                                 "shouldShareToFeed": True}}}}}
                try:
                    r = client.post(URL, json=body, headers={"Authorization": f"Bearer {k['token']}"})
                    data = (r.json() or {}).get("data") or {} if r.status_code < 500 else {}
                    res = data.get("createPost") or {}
                    post = res.get("post") or {}
                    err = res.get("message") or ((r.json() or {}).get("errors") or [{}])[0].get("message") \
                        if not post else None
                except (httpx.HTTPError, ValueError) as e:
                    post, err = {}, f"no answer ({type(e).__name__})"
                with db.connection() as conn:
                    if post.get("id"):
                        conn.execute("UPDATE mkt_queue SET state = 'posted', sent_at = now(), buffer_post_id = %s,"
                                     " tries = tries + 1, last_error = NULL WHERE id = %s", (str(post["id"]), q["id"]))
                        activity.log(conn, "factory", "marketing.posted", f"post:{q['post_id']}")
                        alerts.emit(conn, f"mkt-posted-{q['post_id']}", "marketing.posted", "fyi",
                                    f"Posted to @thebossapp: {v['caption'][:80]}", {"post_id": q["post_id"]})
                        out.append({"post_id": q["post_id"], "state": "posted"})
                    elif q["tries"] + 1 >= MAX_TRIES:
                        out.append(_hold(conn, q, f"Buffer said: {err or 'no answer'}", "failed"))
                    else:
                        conn.execute("UPDATE mkt_queue SET tries = tries + 1, last_error = %s WHERE id = %s",
                                     (f"Buffer said: {err or 'no answer'}"[:400], q["id"]))
                        out.append({"post_id": q["post_id"], "state": "retrying", "why": err})
        finally:
            if own and client is not None:
                client.close()
    except Exception as e:
        log.warning("buffer sender: %s", type(e).__name__)
    return out
