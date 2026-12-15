"""MARKETING WING (Dee, 2026-12-05): a week of posts per brand, frozen versions with fingerprints, Dee's tap on the
exact version, then "Scheduled" = queued inside the Factory. Behind MARKETING (OFF). MARKETING_BUFFER (OFF) is the only
way anything could ever leave, and sending isn't built yet, so nothing leaves.

Rules (each has a test, and the database enforces the first two itself, see 0004_marketing.sql):
  1. No approval, no post: "scheduled" and queue rows need a saved SCREEN approval of that exact version + fingerprint.
  2. Brea can never approve. She may pass on Skip or Send changes; Approve is Dee's tap in the preview.
  3. Videos are finished Brea videos used whole, read in place, pinned by SHA-256; a changed or missing file can't be
     approved. A placeholder can never be approved.
  4. Made-up demo names only. The live list alone decides "Coming soon" (Dee, Dec 5): a ticked feature is live; a post
     that mentions an unticked feature must say "Coming soon" or it can't be approved. No feature is named in the rules.
  5. Approve all only after every post in the batch has been shown.
"""
import hashlib
import json
import os
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from app import activity, alerts, switches
from app.approvals import Refused
from app.marketing_content import BLOCKED_NAMES, BRANDS, LIVE_LIST, VIDEOS, WEEK

TORONTO = ZoneInfo("America/Toronto")
POST_HOUR = 19                                   # Q3: one post a day at 7 PM Toronto
CARDS = Path(__file__).resolve().parent.parent / "static" / "marketing"
CAPTION_MAX, HASHTAG_MAX = 2200, 30
SOON_WORDS = re.compile(r"\b(soon|coming|on its way|not yet)\b", re.I)
SHOWN_RULE = "every post in the batch has to be shown before Approve all"

_hash_cache: dict = {}


def file_sha256(path: str) -> str | None:
    """SHA-256 of a file, cached by (path, size, mtime) so a 40 MB video is hashed once unless it changes."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    k = (path, st.st_size, st.st_mtime_ns)
    if k not in _hash_cache:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        _hash_cache[k] = h.hexdigest()
    return _hash_cache[k]


def fingerprint(post_type: str, caption: str, hashtags: list, media: list) -> str:
    canon = json.dumps({"type": post_type, "caption": caption, "hashtags": list(hashtags),
                        "media": [m["sha256"] for m in media]}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


# ── brand + live list ─────────────────────────────────────────────────────────────────────────────────────────────
def ensure_brands(conn) -> None:
    for b in BRANDS:
        conn.execute("INSERT INTO mkt_brands (key, name, handle, voice, active) VALUES (%s, %s, %s, %s, %s)"
                     " ON CONFLICT (key) DO NOTHING", (b["key"], b["name"], b["handle"], b["voice"], b["active"]))
    for i, (k, label, section, line, at_launch) in enumerate(LIVE_LIST):
        # Dee, Dec 5: launch lines start ticked (live); Dee unticks a line if a feature slips
        conn.execute("INSERT INTO mkt_live (brand, key, label, section, source, at_launch, sort, ticked, ticked_at, ticked_by)"
                     " VALUES ('the_boss', %s, %s, %s, %s, %s, %s, %s, CASE WHEN %s THEN now() END,"
                     " CASE WHEN %s THEN 'MASTER_LIST At launch' END) ON CONFLICT (brand, key) DO NOTHING",
                     (k, label, section, line, at_launch, i, at_launch, at_launch, at_launch))


def live_list(conn, brand: str = "the_boss") -> list:
    return conn.execute("SELECT key, label, section, source, at_launch, ticked, ticked_at, ticked_by FROM mkt_live"
                        " WHERE brand = %s ORDER BY sort", (brand,)).fetchall()


def tick(conn, key: str, ticked: bool, who: str, brand: str = "the_boss") -> None:
    switches.require(conn, "MARKETING")
    ensure_brands(conn)
    n = conn.execute("UPDATE mkt_live SET ticked = %s, ticked_at = now(), ticked_by = %s WHERE brand = %s AND key = %s",
                     (ticked, who, brand, key)).rowcount
    if not n:
        raise Refused(404, "No such line on the live list.")
    activity.log(conn, who, "marketing.live_ticked" if ticked else "marketing.live_unticked", f"live:{brand}:{key}")


# ── media ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def _media(kind: str, ref: str) -> dict:
    if kind == "video":
        v = VIDEOS[ref]
        return {"kind": "video", "ref": ref, "path": v["path"], "sha256": v["sha256"], "w": v["w"], "h": v["h"],
                "seconds": v["seconds"], "sound": v["sound"], "label": v["label"]}
    p = CARDS / ref
    sha = file_sha256(str(p))
    if not sha:
        raise Refused(500, f"The picture {ref} is missing (tools/make_marketing_cards.py makes it).")
    return {"kind": kind, "ref": ref, "path": str(p), "sha256": sha, "w": 1080, "h": 1350,
            "label": "PLACEHOLDER — real Brea clip coming" if kind == "placeholder" else ref}


def media_problems(media: list, conn=None) -> list:
    """Stage B (Dec 15): a pinned video counts if the Aurora's original OR the Factory's uploaded copy matches its pin."""
    from app import media_store
    out = []
    for m in media:
        if m["kind"] == "placeholder":
            out.append("This is a placeholder (real Brea clip coming), so it can't be approved. Skip it or send it back.")
        elif m["kind"] == "video":
            if not media_store.find(m):
                out.append(media_store.problem(conn, m) + " This version can't be approved or sent until it is.")
        elif file_sha256(m["path"]) != m["sha256"]:
            out.append("The picture has changed or isn't on this machine, so this version can't be approved.")
    return out


def media_path(conn, sha: str) -> str | None:
    """Only files a saved version points to can be served, and only while they still match their SHA-256."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha or ""):
        return None
    from app import media_store
    row = conn.execute("SELECT m->>'path' AS path, m->>'kind' AS kind FROM mkt_versions, jsonb_array_elements(media) m"
                       " WHERE m->>'sha256' = %s LIMIT 1", (sha,)).fetchone()
    if not row:
        return None
    if row["kind"] == "video":
        return media_store.find({"sha256": sha, "path": row["path"]})
    return row["path"] if file_sha256(row["path"]) == sha else None


def public_media(media: list) -> list:
    return [{k: m.get(k) for k in ("kind", "sha256", "w", "h", "seconds", "sound", "label")} for m in media]


# ── checks ────────────────────────────────────────────────────────────────────────────────────────────────────────
def unticked(conn, claims: list, brand: str = "the_boss") -> list:
    """The features a post mentions that are unticked on the live list right now (so they're "Coming soon")."""
    live = {r["key"]: r for r in live_list(conn, brand)}
    return [live[c]["label"] for c in claims if c in live and not live[c]["ticked"]]


def check(conn, caption: str, hashtags: list, claims: list, brand: str = "the_boss") -> dict:
    """save = problems that stop a draft being saved at all; approve = problems that stop an approval.
    Ticks can change after a draft is saved, so the live list is checked again at every approval."""
    save, approve = [], []
    text = caption + " " + " ".join(hashtags)
    for n in BLOCKED_NAMES:
        if re.search(r"(?<![A-Za-z])" + re.escape(n) + r"(?![A-Za-z])", text, re.I):
            save.append(f'"{n}" can\'t appear in a post (made-up demo names only).')
    if len(caption) > CAPTION_MAX:
        save.append(f"The caption is over Instagram's {CAPTION_MAX} characters.")
    if len(hashtags) > HASHTAG_MAX:
        save.append(f"More than {HASHTAG_MAX} hashtags.")
    labelled = "coming soon" in caption.lower()
    if SOON_WORDS.search(caption) and not labelled:
        save.append('It talks about something not live yet, so it must say "Coming soon".')
    live = {r["key"]: r for r in live_list(conn, brand)}
    waiting = []
    for c in claims:
        if c not in live:
            save.append(f"It mentions {c}, which isn't on the live list.")
        elif not live[c]["ticked"] and not labelled:
            waiting.append(live[c]["label"])
    if waiting:
        approve.append("Unticked on the live list: " + ", ".join(waiting) + '. Tick it if it\'s live, or the caption'
                       ' must say "Coming soon".')
    return {"save": save, "approve": approve}


# ── batches and versions ──────────────────────────────────────────────────────────────────────────────────────────
def next_week_start(today: date) -> date:
    return today + timedelta(days=7 - today.weekday())


def week_label(start: date) -> str:
    end = start + timedelta(days=6)
    return f"Posts for {start.strftime('%b')} {start.day}–" + (f"{end.day}" if end.month == start.month
                                                               else f"{end.strftime('%b')} {end.day}")


def _new_version(conn, post_id: int, number: int, spec: dict, who: str, what_changed: str = "") -> dict:
    media = [_media(k, r) for k, r in spec["media"]]
    found = check(conn, spec["caption"], spec["hashtags"], spec["claims"])
    if found["save"]:
        raise Refused(422, "Not saved: " + " ".join(found["save"]))
    fp = fingerprint(spec["type"], spec["caption"], spec["hashtags"], media)
    conn.execute("INSERT INTO mkt_versions (post_id, number, post_type, caption, hashtags, media, claims, coming_soon,"
                 " what_changed, fingerprint, created_by, look, mood) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                 (post_id, number, spec["type"], spec["caption"], Jsonb(spec["hashtags"]), Jsonb(media),
                  Jsonb(spec["claims"]), Jsonb(unticked(conn, spec["claims"])), what_changed, fp, who,
                  spec.get("look"), spec.get("mood")))
    activity.log(conn, who, "marketing.version_made", f"post:{post_id}", version=number, fingerprint=fp[:12])
    return {"number": number, "fingerprint": fp}


def draft_week(conn, cfg, who: str, today: date | None = None, brand: str = "the_boss", specs: list | None = None,
               written_by: str = "fixed week", start: date | None = None) -> dict:
    """Drafts one week: Brea's 7 posts (marketing_brea.write_week, Stage 3) or the fixed WEEK (no AI). Then the heads-up:
    ONE Review room item for the week that opens the post preview, and Brea 3's alert when ALERTS_TO_BREA is on."""
    switches.require(conn, "MARKETING")
    ensure_brands(conn)
    WEEK_ = specs or WEEK
    start = start or next_week_start(today or datetime.now(TORONTO).date())
    got = conn.execute("SELECT id FROM mkt_batches WHERE brand = %s AND week_start = %s", (brand, start)).fetchone()
    if got:
        raise Refused(409, "That week is already drafted.")
    label = week_label(start)
    b = conn.execute("INSERT INTO mkt_batches (brand, week_start, label, written_by) VALUES (%s, %s, %s, %s) RETURNING id",
                     (brand, start, label, written_by)).fetchone()["id"]
    for i, spec in enumerate(WEEK_):
        at = datetime.combine(start + timedelta(days=i), time(POST_HOUR), TORONTO)
        p = conn.execute("INSERT INTO mkt_posts (batch_id, slot, planned_at, theme) VALUES (%s, %s, %s, %s) RETURNING id",
                         (b, i + 1, at, spec["theme"])).fetchone()["id"]
        _new_version(conn, p, 1, spec, who)
    name = next(x["name"] for x in BRANDS if x["key"] == brand)
    text = f"Your posts for next week are ready: {name}, {label[10:]} ({len(WEEK_)} posts). Open the preview to look at each one."
    from app import approvals
    item = approvals.create(conn, "approve", "marketing_week", b, f"{name}: {label}", text + " Approving here only says "
                            "you've seen the week; each post still needs your tap in the preview.",
                            {"link": "/#marketing", "posts": len(WEEK_), "written_by": written_by},
                            created_by="brea" if written_by == "brea" else "factory")
    conn.execute("UPDATE mkt_batches SET review_item = %s WHERE id = %s", (item, b))
    queued = alerts.emit(conn, f"mkt-ready-{b}", "marketing.review_ready", "needs_you", text,
                         {"brand": name, "batch": label, "posts": len(WEEK_)}, extra={"link": f"/r/a{item}"})
    heads = {"text": text, "queued": queued, "at": datetime.now(TORONTO).isoformat(),
             "why_not": "" if queued else "Brea's alert switch (ALERTS_TO_BREA) is OFF, so nothing was sent."}
    conn.execute("UPDATE mkt_batches SET heads_up = %s WHERE id = %s", (Jsonb(heads), b))
    activity.log(conn, who, "marketing.week_drafted", f"batch:{b}", brand=brand, posts=len(WEEK_), heads_up_queued=queued,
                 written_by=written_by)
    return {"batch_id": b, "label": label, "review_item": item}


def _post(conn, post_id: int):
    p = conn.execute("SELECT p.*, b.brand FROM mkt_posts p JOIN mkt_batches b ON b.id = p.batch_id WHERE p.id = %s",
                     (post_id,)).fetchone()
    if not p:
        raise Refused(404, "No such post.")
    return p


def _version(conn, post_id: int, number: int):
    return conn.execute("SELECT * FROM mkt_versions WHERE post_id = %s AND number = %s", (post_id, number)).fetchone()


def mark_shown(conn, post_id: int, version: int) -> dict:
    switches.require(conn, "MARKETING")
    p = _post(conn, post_id)
    if version != p["current_version"]:
        raise Refused(409, "That's an older version.")
    conn.execute("INSERT INTO mkt_shown (post_id, version) VALUES (%s, %s) ON CONFLICT DO NOTHING", (post_id, version))
    return {"ok": True}


def decide(conn, post_id: int, version: int, fp: str, decision: str, who: str, channel: str = "screen",
           note: str = "") -> dict:
    switches.require(conn, "MARKETING")
    if decision not in ("approve", "skip", "changes"):
        raise Refused(400, "Approve, Skip or Send changes.")
    if decision == "approve" and channel != "screen":
        activity.log(conn, who, "marketing.approve_refused", f"post:{post_id}", why="not a tap on the preview")
        raise Refused(403, "Brea can't approve a post. Dee taps Approve in the preview.")
    p = conn.execute("SELECT p.*, b.brand FROM mkt_posts p JOIN mkt_batches b ON b.id = p.batch_id WHERE p.id = %s"
                     " FOR UPDATE OF p", (post_id,)).fetchone()
    if not p:
        raise Refused(404, "No such post.")
    v = _version(conn, post_id, p["current_version"])
    if version != p["current_version"] or fp != v["fingerprint"]:
        activity.log(conn, who, "marketing.decision_refused", f"post:{post_id}", why="version_mismatch",
                     version=version, current=p["current_version"])
        raise Refused(409, "That was an older version, so it wasn't saved. Look at the new one.")
    if p["status"] != "ready":
        raise Refused(409, {"scheduled": "Already approved and scheduled.", "skipped": "This post was skipped.",
                            "changes_asked": "Changes were asked for; it needs a new version first."}.get(p["status"], "Not open."))
    if decision == "approve":
        if not conn.execute("SELECT 1 FROM mkt_shown WHERE post_id = %s AND version = %s", (post_id, version)).fetchone():
            raise Refused(409, "Look at this post first (it hasn't been shown yet).")
        problems = media_problems(v["media"], conn) + check(conn, v["caption"], v["hashtags"], v["claims"],
                                                      p["brand"])["approve"]
        if fingerprint(v["post_type"], v["caption"], v["hashtags"], v["media"]) != v["fingerprint"]:
            problems.append("The fingerprint doesn't match the files.")
        if problems:
            activity.log(conn, who, "marketing.approve_refused", f"post:{post_id}", why=" ".join(problems)[:300])
            raise Refused(409, " ".join(problems))
    conn.execute("INSERT INTO mkt_decisions (post_id, version, fingerprint, decision, note, channel, by_whom)"
                 " VALUES (%s, %s, %s, %s, %s, %s, %s)", (post_id, version, fp, decision, note[:2000], channel, who))
    out = {"ok": True, "decision": decision}
    if decision == "approve":
        conn.execute("UPDATE mkt_posts SET status = 'scheduled' WHERE id = %s", (post_id,))
        conn.execute("INSERT INTO mkt_queue (post_id, version, fingerprint, planned_at) VALUES (%s, %s, %s, %s)",
                     (post_id, version, fp, p["planned_at"]))
        out["status"] = "scheduled"
    elif decision == "skip":
        conn.execute("UPDATE mkt_posts SET status = 'skipped' WHERE id = %s", (post_id,))
        out["status"] = "skipped"
    else:
        conn.execute("UPDATE mkt_posts SET status = 'changes_asked' WHERE id = %s", (post_id,))
        out["status"] = "changes_asked"
        alt = _alt(conn, p)
        if alt:            # the demo's ready-made second version; live redrafting is a later step
            n = p["current_version"] + 1
            spec = {**WEEK[p["slot"] - 1], **alt, "media": alt.get("media", WEEK[p["slot"] - 1]["media"])}
            _new_version(conn, post_id, n, spec, "factory", alt["what_changed"])
            conn.execute("UPDATE mkt_posts SET current_version = %s, status = 'ready' WHERE id = %s", (n, post_id))
            out.update(status="ready", new_version=n)
    activity.log(conn, who, "marketing." + decision, f"post:{post_id}", version=version, channel=channel,
                 fingerprint=fp[:12])
    return out


def _alt(conn, p) -> dict | None:
    by = conn.execute("SELECT written_by FROM mkt_batches WHERE id = %s", (p["batch_id"],)).fetchone()
    if by and by["written_by"] == "brea":         # Brea's own weeks are rewritten by her (marketing_brea.rewrite)
        return None
    alt = WEEK[p["slot"] - 1].get("alt") if 0 < p["slot"] <= len(WEEK) else None
    return alt if alt and p["current_version"] == 1 else None


def approve_all(conn, batch_id: int, items: list, who: str) -> dict:
    """Only after every post in the batch has been shown. Each post is approved with its own fingerprint; anything
    that can't be approved (a placeholder, an unticked feature) is listed, never forced through."""
    switches.require(conn, "MARKETING")
    posts = conn.execute("SELECT id, current_version, status FROM mkt_posts WHERE batch_id = %s ORDER BY slot",
                         (batch_id,)).fetchall()
    if not posts:
        raise Refused(404, "No such batch.")
    shown = {(r["post_id"], r["version"]) for r in conn.execute(
        "SELECT s.post_id, s.version FROM mkt_shown s JOIN mkt_posts p ON p.id = s.post_id WHERE p.batch_id = %s",
        (batch_id,)).fetchall()}
    unseen = [p for p in posts if (p["id"], p["current_version"]) not in shown]
    if unseen:
        raise Refused(409, f"Show every post first: {len(posts) - len(unseen)} of {len(posts)} shown.")
    want = {int(i.get("post_id", 0)): i for i in items or []}
    approved, not_approved = [], []
    for p in posts:
        if p["status"] != "ready":
            continue
        i = want.get(p["id"])
        if not i:
            not_approved.append({"post_id": p["id"], "why": "Not in what you approved."})
            continue
        try:
            with conn.transaction():
                decide(conn, p["id"], int(i.get("version", 0)), str(i.get("fingerprint", "")), "approve", who)
            approved.append(p["id"])
        except Refused as e:
            not_approved.append({"post_id": p["id"], "why": e.message})
    activity.log(conn, who, "marketing.approve_all", f"batch:{batch_id}", approved=len(approved),
                 not_approved=len(not_approved))
    return {"approved": approved, "not_approved": not_approved}


# ── what the wing shows ───────────────────────────────────────────────────────────────────────────────────────────
def overview(conn, brand: str = "the_boss") -> dict:
    on = switches.is_on(conn, "MARKETING")
    out = {"on": on, "buffer_on": switches.is_on(conn, "MARKETING_BUFFER"),
           "alerts_on": switches.is_on(conn, "ALERTS_TO_BREA"), "brand": None, "batch": None, "live": []}
    if not on:
        return out
    ensure_brands(conn)
    b = conn.execute("SELECT key, name, handle FROM mkt_brands WHERE key = %s", (brand,)).fetchone()
    out["brand"] = b
    lv = live_list(conn, brand)
    out["live"] = lv
    batch = conn.execute("SELECT * FROM mkt_batches WHERE brand = %s ORDER BY week_start DESC LIMIT 1", (brand,)).fetchone()
    if not batch:
        return out
    posts = []
    for p in conn.execute("SELECT * FROM mkt_posts WHERE batch_id = %s ORDER BY slot", (batch["id"],)).fetchall():
        vs = conn.execute("SELECT number, post_type, caption, hashtags, media, claims, coming_soon, what_changed,"
                          " fingerprint, created_at, look, mood FROM mkt_versions WHERE post_id = %s ORDER BY number", (p["id"],)).fetchall()
        v = vs[-1]
        shown = bool(conn.execute("SELECT 1 FROM mkt_shown WHERE post_id = %s AND version = %s",
                                  (p["id"], p["current_version"])).fetchone())
        found = check(conn, v["caption"], v["hashtags"], v["claims"], brand)
        blockers = media_problems(v["media"], conn) + found["approve"]
        last = conn.execute("SELECT decision, note, channel, at FROM mkt_decisions WHERE post_id = %s ORDER BY id DESC"
                            " LIMIT 1", (p["id"],)).fetchone()
        posts.append({"id": p["id"], "slot": p["slot"], "theme": p["theme"], "status": p["status"],
                      "planned_at": p["planned_at"].isoformat(), "version": p["current_version"], "shown": shown,
                      "type": v["post_type"], "caption": v["caption"], "hashtags": v["hashtags"],
                      "media": public_media(v["media"]), "fingerprint": v["fingerprint"], "what_changed": v["what_changed"],
                      "coming_soon": unticked(conn, v["claims"], brand), "blockers": blockers, "last_decision": last,
                      "look": v["look"], "mood": v["mood"],
                      "sending": conn.execute("SELECT state, last_error, sent_at FROM mkt_queue WHERE post_id = %s",
                                              (p["id"],)).fetchone(),
                      "versions": [{"number": x["number"], "caption": x["caption"], "media": public_media(x["media"]),
                                    "what_changed": x["what_changed"], "fingerprint": x["fingerprint"]} for x in vs]})
    out["batch"] = {"id": batch["id"], "label": batch["label"], "week_start": batch["week_start"].isoformat(),
                    "written_by": batch["written_by"], "review_item": batch["review_item"],
                    "heads_up": batch["heads_up"], "posts": posts,
                    "shown": sum(1 for p in posts if p["shown"]), "decided": sum(1 for p in posts if p["status"] != "ready")}
    return out
