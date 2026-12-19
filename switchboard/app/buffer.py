"""BUFFER SENDING for @theboss.app (Stage 3; upload fix Dec 17). Built, behind MARKETING_BUFFER (born OFF).

Only posts Dee approved on screen are ever in mkt_queue (the database refuses anything else). At each post's own time
(7 PM Toronto), with MARKETING and MARKETING_BUFFER on, the post is checked again (the launch wording for TODAY, the live
list, the media still matching its fingerprint) and then handed to Buffer. The result is reported back on the post:
posted, held (with the reason, e.g. a placeholder or the wording no longer fits the date) or failed (after retries),
in the activity log, and to Brea 3 when ALERTS_TO_BREA is on.

HOW MEDIA REACHES BUFFER (Dee, Dec 17; developers.buffer.com "Hosting media", read Dec 17):
- Buffer attaches pictures and videos by the id of a file UPLOADED to Buffer first, never by a link.
- Upload: Buffer's upload service (tus), POST https://uploads.buffer.com/uploads with the file's bytes,
  `Tus-Resumable: 1.0.0`, `Upload-Length`, `Upload-Metadata: filename <b64>,organizationId <b64>` -> 201 + the asset
  ({id, status: ready, ...}). Over 100 MB: create first (201 + Location), then PATCH 48 MB pieces (204 each, 200 + the
  asset on the last). Limits: image 10 MB, video 1 GB. Needs the key's assets:write permission (403 without it).
- Each approved file is uploaded ONCE (table buffer_assets, by SHA-256), right after its fingerprint is checked again.
- Post: GraphQL https://api.buffer.com, createPost(input: {text, channelId, schedulingType: automatic, mode: shareNow,
  assets: [{image: {id}} | {video: {id}}], metadata: {instagram: {type, shouldShareToFeed: true}}}).
- NOT CONFIRMED until the draft test (tools/buffer_connect.py draft-test): Instagram type "reel"; deletePost's input
  shape ({id}); whether Dee's key includes assets:write.
Variables (names only): BUFFER_ACCESS_TOKEN, BUFFER_ORGANIZATION_ID, BUFFER_CHANNEL_ID (the @theboss.app channel)."""
import base64
import hashlib
import hmac
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import httpx

from app import activity, alerts, marketing, switches

log = logging.getLogger("switchboard.buffer")
URL = "https://api.buffer.com"
UPLOAD_URL = "https://uploads.buffer.com/uploads"
MAX_TRIES = 5
LINK_TTL = 6 * 3600
MB = 1024 * 1024
ONE_SHOT_MAX = 100 * MB          # one upload request carries at most this much (Buffer's rule)
PIECE = 48 * MB                  # bigger files go in pieces of this size
LIMITS = {"image": 10 * MB, "video": 1024 * MB}
TYPES = {"image": {".jpg", ".jpeg", ".png", ".webp"}, "video": {".mp4", ".mov", ".m4v"}}
MUTATION = """mutation Post($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""
DELETE = """mutation Delete($input: DeletePostInput!) {
  deletePost(input: $input) {
    __typename
    ... on DeletePostSuccess { id }
    ... on MutationError { message }
  }
}"""
IDS = """query Ids { account { organizations { id name channels { id name service } } } }"""


class UploadProblem(Exception):
    """why = plain words for Dee; retry = True when trying again later can work (busy, no answer, Buffer down)."""

    def __init__(self, why: str, retry: bool):
        super().__init__(why)
        self.why, self.retry = why, retry


def keys(conn=None) -> dict:
    """From Keys and connections first (Dee, Dec 19: outside keys go into the app), else the old Railway names."""
    from app import keys_room
    return {"token": keys_room.get(conn, "BUFFER_ACCESS_TOKEN"), "org": keys_room.get(conn, "BUFFER_ORGANIZATION_ID"),
            "channel": keys_room.get(conn, "BUFFER_CHANNEL_ID")}


def missing(k: dict) -> str | None:
    names = [n for n, key in (("BUFFER_ACCESS_TOKEN", "token"), ("BUFFER_ORGANIZATION_ID", "org"),
                              ("BUFFER_CHANNEL_ID", "channel")) if not k[key]]
    return f"Buffer isn't connected yet ({' / '.join(names)})." if names else None


def media_link(cfg, sha: str, now: float | None = None) -> str:
    """A short-lived signed link to one approved file (the preview). Buffer itself never gets a link."""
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


# ── uploading one file ──────────────────────────────────────────────────────────────────────────────────────────────
def _b64(s: str) -> str:
    return base64.b64encode(s.encode("utf-8")).decode("ascii")


def _answer_problem(r: httpx.Response) -> "UploadProblem":
    s = r.status_code
    if s == 429:
        return UploadProblem(f"Buffer is busy (too many uploads); trying again after {r.headers.get('retry-after', '?')} s.",
                             True)
    words = {401: "Buffer refused the API key (BUFFER_ACCESS_TOKEN).",
             403: "The Buffer API key isn't allowed to upload files (it needs assets:write).",
             413: "Buffer says the file is too big for its type.",
             415: "Buffer doesn't take this file type.",
             422: "Buffer couldn't read the file.",
             400: "Buffer refused the upload (a missing or wrong value)."}
    if s in words:
        return UploadProblem(words[s], False)
    return UploadProblem(f"Buffer's upload service answered {s}.", s >= 500)


def _asset(r: httpx.Response) -> dict:
    try:
        a = r.json() or {}
    except ValueError:
        a = {}
    if not a.get("id"):
        raise UploadProblem("Buffer's upload answer had no file id.", True)
    status = a.get("status") or "ready"
    if status == "failed":
        raise UploadProblem("Buffer couldn't process the file.", False)
    if status != "ready":
        raise UploadProblem("Buffer is still processing the file; trying again later.", True)
    return a


def upload(client: httpx.Client, token: str, org: str, path: str, kind: str, sha: str) -> dict:
    """Upload one approved file to Buffer and return its asset ({id, ...}). Raises UploadProblem. The bytes sent are
    the bytes just checked against the approved fingerprint, so a copy that changed is never sent."""
    p = Path(path)
    ext = p.suffix.lower()
    if kind not in TYPES or ext not in TYPES[kind]:
        raise UploadProblem(f"Buffer doesn't take {ext or 'this'} files as a {kind}.", False)
    size = p.stat().st_size
    if size > LIMITS[kind]:
        raise UploadProblem(f"The {kind} is {size / MB:.0f} MB; Buffer's limit is {LIMITS[kind] // MB} MB.", False)
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise UploadProblem("The file no longer matches its approved fingerprint.", False)
    base = {"Authorization": f"Bearer {token}", "Tus-Resumable": "1.0.0", "Upload-Length": str(size),
            "Upload-Metadata": f"filename {_b64(sha[:16] + ext)},organizationId {_b64(org)}"}
    try:
        if size <= ONE_SHOT_MAX:
            r = client.post(UPLOAD_URL, content=data,
                            headers={**base, "Content-Type": "application/offset+octet-stream"}, timeout=300)
            if r.status_code not in (200, 201):
                raise _answer_problem(r)
            return _asset(r)
        r = client.post(UPLOAD_URL, headers=base, timeout=60)               # create, then send the pieces
        if r.status_code != 201 or not r.headers.get("location"):
            raise _answer_problem(r)
        where = urljoin(UPLOAD_URL, r.headers["location"])
        offset = 0
        while offset < size:
            piece = data[offset:offset + PIECE]
            r = client.patch(where, content=piece, timeout=300, headers={
                "Authorization": f"Bearer {token}", "Tus-Resumable": "1.0.0", "Upload-Offset": str(offset),
                "Content-Type": "application/offset+octet-stream"})
            offset += len(piece)
            if offset < size and r.status_code != 204:
                raise _answer_problem(r)
        if r.status_code not in (200, 201):
            raise _answer_problem(r)
        return _asset(r)
    except httpx.HTTPError as e:
        raise UploadProblem(f"no answer from Buffer's upload service ({type(e).__name__}).", True) from e


def asset_ids(db, client: httpx.Client, k: dict, media: list) -> list[dict]:
    """Buffer's assets list for one post: each file uploaded once (buffer_assets), its id reused after that."""
    out = []
    for m in media:
        kind = "video" if m["kind"] == "video" else "image"
        with db.connection() as conn:
            row = conn.execute("SELECT asset_id FROM buffer_assets WHERE sha256 = %s", (m["sha256"],)).fetchone()
            path = None if row else marketing.media_path(conn, m["sha256"])
        if row:
            aid = row["asset_id"]
        else:
            if not path:
                raise UploadProblem(f"The approved {kind} isn't on the Factory (or no longer matches).", False)
            a = upload(client, k["token"], k["org"], path, kind, m["sha256"])
            aid = str(a["id"])
            with db.connection() as conn:
                conn.execute("INSERT INTO buffer_assets (sha256, asset_id, kind, bytes) VALUES (%s, %s, %s, %s)"
                             " ON CONFLICT (sha256) DO UPDATE SET asset_id = EXCLUDED.asset_id, uploaded_at = now()",
                             (m["sha256"], aid, kind, int(a.get("size") or 0)))
                activity.log(conn, "factory", "marketing.buffer_upload", f"sha:{m['sha256'][:12]}", file=kind)
        out.append({kind: {"id": aid}})
    return out


def post_input(v, k: dict, assets: list, draft: bool = False) -> dict:
    inp = {"text": v["caption"] + ("\n\n" + " ".join(v["hashtags"]) if v["hashtags"] else ""),
           "channelId": k["channel"], "schedulingType": "automatic", "mode": "addToQueue" if draft else "shareNow",
           "assets": assets,
           "metadata": {"instagram": {"type": "reel" if v["post_type"] == "reel" else "post", "shouldShareToFeed": True}}}
    if draft:
        inp["saveToDraft"] = True
    return inp


def create_post(client: httpx.Client, token: str, inp: dict) -> tuple[dict, str | None]:
    """({id, ...}, None) or ({}, Buffer's words). Never raises."""
    try:
        r = client.post(URL, json={"query": MUTATION, "variables": {"input": inp}},
                        headers={"Authorization": f"Bearer {token}"})
        body = (r.json() or {}) if r.status_code < 500 else {}
        res = (body.get("data") or {}).get("createPost") or {}
        post = res.get("post") or {}
        err = None if post.get("id") else (res.get("message") or (body.get("errors") or [{}])[0].get("message")
                                            or f"answer {r.status_code}")
        return post, err
    except (httpx.HTTPError, ValueError) as e:
        return {}, f"no answer ({type(e).__name__})"


def _hold(conn, q, why: str, state: str = "held") -> dict:
    conn.execute("UPDATE mkt_queue SET state = %s, last_error = %s, tries = tries + 1 WHERE id = %s", (state, why, q["id"]))
    activity.log(conn, "factory", f"marketing.{state}", f"post:{q['post_id']}", why=why[:200])
    alerts.emit(conn, f"mkt-{state}-{q['post_id']}-{int(time.time() // 3600)}", f"marketing.{state}", "needs_you",
                f"A post for {q['planned_at']:%b %d} was {state}: {why}", {"post_id": q["post_id"]})
    return {"post_id": q["post_id"], "state": state, "why": why}


def _retry(conn, q, why: str) -> dict:
    if q["tries"] + 1 >= MAX_TRIES:
        return _hold(conn, q, why, "failed")
    conn.execute("UPDATE mkt_queue SET tries = tries + 1, last_error = %s WHERE id = %s", (why[:400], q["id"]))
    return {"post_id": q["post_id"], "state": "retrying", "why": why}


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
            k = keys(conn)
        own = client is None
        client = client or (httpx.Client(timeout=30) if rows else None)
        try:
            for q in rows:
                with db.connection() as conn:
                    v = conn.execute("SELECT * FROM mkt_versions WHERE post_id = %s AND number = %s",
                                     (q["post_id"], q["version"])).fetchone()
                    if missing(k):
                        out.append(_hold(conn, q, missing(k)))
                        continue
                    bad = checks_before_posting(conn, q, v, now.astimezone(marketing.TORONTO).date())
                    if bad:
                        out.append(_hold(conn, q, " ".join(bad)[:400]))
                        continue
                try:
                    assets = asset_ids(db, client, k, v["media"])
                except UploadProblem as e:
                    with db.connection() as conn:
                        why = f"Upload: {e.why}"
                        out.append(_retry(conn, q, why) if e.retry else _hold(conn, q, why))
                    continue
                post, err = create_post(client, k["token"], post_input(v, k, assets))
                with db.connection() as conn:
                    if post.get("id"):
                        conn.execute("UPDATE mkt_queue SET state = 'posted', sent_at = now(), buffer_post_id = %s,"
                                     " tries = tries + 1, last_error = NULL WHERE id = %s", (str(post["id"]), q["id"]))
                        activity.log(conn, "factory", "marketing.posted", f"post:{q['post_id']}")
                        alerts.emit(conn, f"mkt-posted-{q['post_id']}", "marketing.posted", "fyi",
                                    f"Posted to @theboss.app: {v['caption'][:80]}", {"post_id": q["post_id"]})
                        out.append({"post_id": q["post_id"], "state": "posted"})
                    else:
                        out.append(_retry(conn, q, f"Buffer said: {err or 'no answer'}"))
        finally:
            if own and client is not None:
                client.close()
    except Exception as e:
        log.warning("buffer sender: %s", type(e).__name__)
    return out


# ── connecting Buffer (CONNECT_BUFFER_CHECKLIST.html steps 6 and 8; run by tools/buffer_connect.py) ─────────────────
def find_ids(client: httpx.Client, token: str) -> list[dict]:
    """Step 6: the organizations and their channels (names and ids; ids aren't secrets). Raises on a refusal."""
    r = client.post(URL, json={"query": IDS}, headers={"Authorization": f"Bearer {token}"})
    body = r.json() or {}
    if body.get("errors"):
        raise RuntimeError(body["errors"][0].get("message") or "Buffer refused the question")
    return ((body.get("data") or {}).get("account") or {}).get("organizations") or []


def draft_test(db, client: httpx.Client, post_id: int | None = None) -> dict:
    """Step 8: ONE approved post (from the queue: only approved posts are ever in it) sent to Buffer as a DRAFT, never
    published; its files uploaded first. Works with MARKETING_BUFFER off: nothing is published and the queue is not
    changed. A reel is picked first when there is one, so the reel type and a video upload are both proved."""
    with db.connection() as conn:
        k = keys(conn)
    if missing(k):
        return {"ok": False, "why": missing(k)}
    with db.connection() as conn:
        v = conn.execute("SELECT v.* FROM mkt_queue q JOIN mkt_versions v ON v.post_id = q.post_id AND v.number = q.version"
                         + (" WHERE q.post_id = %s" if post_id else "") +
                         " ORDER BY (v.post_type = 'reel') DESC, q.planned_at LIMIT 1",
                         (post_id,) if post_id else ()).fetchone()
        if not v:
            return {"ok": False, "why": "No approved post to test with yet."}
        bad = marketing.media_problems(v["media"], conn)
        if bad:
            return {"ok": False, "why": " ".join(bad)}
    try:
        assets = asset_ids(db, client, k, v["media"])
    except UploadProblem as e:
        return {"ok": False, "why": f"Upload: {e.why}"}
    post, err = create_post(client, k["token"], post_input(v, k, assets, draft=True))
    with db.connection() as conn:
        activity.log(conn, "factory", "marketing.buffer_draft_test", f"post:{v['post_id']}",
                     ok=bool(post.get("id")), draft=str(post.get("id") or ""))
    if not post.get("id"):
        return {"ok": False, "why": f"Buffer said: {err}"}
    return {"ok": True, "draft_id": str(post["id"]), "post_id": v["post_id"], "type": v["post_type"],
            "assets": [list(a)[0] for a in assets]}


def delete_post(client: httpx.Client, token: str, buffer_post_id: str) -> tuple[bool, str]:
    """Delete one Buffer post by id (the draft test's). (True, id) or (False, Buffer's words)."""
    try:
        r = client.post(URL, json={"query": DELETE, "variables": {"input": {"id": buffer_post_id}}},
                        headers={"Authorization": f"Bearer {token}"})
        body = r.json() or {}
        res = (body.get("data") or {}).get("deletePost") or {}
        if res.get("id"):
            return True, str(res["id"])
        return False, res.get("message") or (body.get("errors") or [{}])[0].get("message") or f"answer {r.status_code}"
    except (httpx.HTTPError, ValueError) as e:
        return False, f"no answer ({type(e).__name__})"
