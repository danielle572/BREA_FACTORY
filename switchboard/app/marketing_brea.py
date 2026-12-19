"""BREA WRITES THE WEEK (Stage 3, Dee Dec 13). Behind MARKETING + ARCHITECT, inside the one monthly cap.

Each week Brea drafts 7 posts for The BOSS from the CONFIRMED part of marketing/BRAND_FILE_DRAFT.md only (the
"THE BOSS (CONFIRMED" section; the Brea Executive DRAFT and the "STILL OPEN" list are never sent). One Sonnet call, the
brand file cached. Every post is then checked by the same rules as the fixed week (marketing.check: blocked names, the
live list, "Coming soon", lengths) plus:
  - the launch wording for its own date (launch_line), checked when written and again right before it posts;
  - "never say before Jan 18" phrases;
  - mostly light posts, about one true-black post a week (at most 2);
  - one of the six mood tags each;
  - prices always with their currency.
Videos: the finished whole Brea videos (V1, V4) where they fit; otherwise a labelled placeholder (new clips are designed,
not built), which can never be approved. If anything fails, Brea gets one try to fix it; then nothing is saved."""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from app import activity, architect, brea, marketing, switches
from app.approvals import Refused

BRAND_FILE = Path(__file__).resolve().parent.parent / "marketing" / "BRAND_FILE_DRAFT.md"
LAUNCH = date(2027, 1, 18)
SITE = "theboss-app.com"
NOW_OPEN_OFFER = "Now open. Your first 30 days are free at theboss-app.com."
NOW_OPEN_PLAIN = "Now open at theboss-app.com"
NEVER_BEFORE = ("now live", "available now", "launching now", "is here", "sign up today and start", "now open")
MOODS = ("Funny", "Hype", "Real talk", "How-to", "Calm", "Behind the scenes")
VIDEO_FOR = {"V1": "Meet Brea, the full social video (76 s, with sound, captions burned in)",
             "V4": "Brea idle loop (45 s, no sound)"}
PRICE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?![\d,.]*\d)(?!\s*(?:CAD|USD))", re.I)


def confirmed_brand_text() -> str:
    text = BRAND_FILE.read_text(encoding="utf-8")
    start = text.find("## THE BOSS (CONFIRMED")
    end = text.find("## BREA EXECUTIVE", start)
    if start < 0:
        raise Refused(500, "The brand file has no confirmed BOSS section.")
    return text[start:end if end > 0 else None].strip()


def offer_on(conn) -> bool:
    row = conn.execute("SELECT value FROM settings WHERE key = 'mkt_launch_offer_on'").fetchone()
    return bool(row["value"]) if row else True


def launch_line(d: date, offer: bool = True) -> str:
    """The confirmed launch wording for a date (brand file, "Launch wording")."""
    if d < date(2027, 1, 12):
        return "Launching January 18"
    if d < date(2027, 1, 17):
        n = (LAUNCH - d).days
        return f"{n} days to go"
    if d == date(2027, 1, 17):
        return "Tomorrow"
    return NOW_OPEN_OFFER if offer else NOW_OPEN_PLAIN


def wording_problems(caption: str, d: date, offer: bool = True) -> list[str]:
    out, low = [], caption.lower()
    want = launch_line(d, offer)
    if want.lower() not in low:
        out.append(f'For {d:%b} {d.day} the post must say "{want}".')
    if d < LAUNCH:
        out += [f'"{w}" can\'t be said before Jan 18.' for w in NEVER_BEFORE if w in low]
    if PRICE.search(caption):
        out.append("Every price needs its currency (CAD or USD).")
    return out


SYSTEM = """YOUR TASK NOW: write next week's 7 Instagram posts for The BOSS (@theboss.app), one per day, Monday to
Sunday, posted at 7 PM Toronto. Use ONLY the confirmed brand file below. Rules that are checked by code after you write:
- Each caption MUST contain the exact launch line given for its day, word for word.
- Never use a real person's or business's name; made-up demo names only. Never name a competitor.
- Mention only features from the live list given; give each post's features as "claims" (their keys).
- Mostly light posts; about ONE true-black ("dark") post in the week, never more than two.
- One mood tag per post, mixed across the week, from: Funny, Hype, Real talk, How-to, Calm, Behind the scenes.
- Any price must show its currency (CAD or USD), exactly as the brand file gives it.
- Media: "V1" (Meet Brea, full social video) or "V4" (Brea idle loop, no sound) only where they truly fit, at most once
  each; otherwise "placeholder" with a short "clip_idea" describing a new clip (it won't be approved until made).
- Captions under 2,200 characters, at most 30 hashtags, clean language, no markdown.
Answer ONLY with JSON: {"posts": [{"day": 1-7, "theme": short, "type": "reel"|"single", "look": "light"|"dark",
"mood": one tag, "caption": text, "hashtags": [..], "claims": [keys], "media": "V1"|"V4"|"placeholder",
"clip_idea": text or ""}]}"""


def _ask(conn, cfg, user: str, caller=None) -> dict:
    ok, why = architect.talk_allowed(conn)
    if not ok:
        raise Refused(402, why)
    if not cfg.anthropic_api_key and caller is None:
        raise Refused(503, "ANTHROPIC_API_KEY isn't set on the switchboard.")
    system = [{"type": "text", "text": brea.persona() + "\n\n" + SYSTEM + "\n\n# THE CONFIRMED BRAND FILE\n" +
               confirmed_brand_text(), "cache_control": {"type": "ephemeral"}}]
    resp = (caller or brea._call)(cfg.anthropic_api_key, system, [{"role": "user", "content": user}],
                                  model=brea.EVERYDAY, tools=None, deep=False)
    architect.record_cost(conn, resp, brea.EVERYDAY, "marketing")
    text = "".join(getattr(b, "text", "") for b in resp.content if getattr(b, "type", "") == "text")
    try:
        return json.loads(text[text.find("{"): text.rfind("}") + 1])
    except ValueError:
        raise Refused(502, "Brea's week didn't come back as posts. Nothing was saved.")


def _spec(p: dict, day: date, slot: int) -> dict:
    media = str(p.get("media") or "placeholder")
    m = [("video", media)] if media in VIDEO_FOR else [("placeholder", ["placeholder_wed.jpg", "placeholder_fri.jpg",
                                                                         "placeholder_sun.jpg"][slot % 3])]
    return {"theme": str(p.get("theme") or f"Day {slot + 1}")[:60], "type": "reel" if media in VIDEO_FOR or str(p.get("type")) == "reel" else "single",
            "caption": str(p.get("caption") or "").strip(), "hashtags": [str(h)[:60] for h in (p.get("hashtags") or [])][:30],
            "claims": [str(c) for c in (p.get("claims") or [])], "media": m,
            "look": "dark" if p.get("look") == "dark" else "light",
            "mood": p.get("mood") if p.get("mood") in MOODS else None, "clip_idea": str(p.get("clip_idea") or "")[:300]}


def problems(conn, specs: list, start: date, offer: bool) -> list[str]:
    out = []
    if len(specs) != 7:
        out.append(f"There must be 7 posts (got {len(specs)}).")
    if sum(1 for s in specs if s["look"] == "dark") > 2:
        out.append("Too many dark posts: about one true-black post a week, never more than two.")
    for i, s in enumerate(specs):
        d = start + timedelta(days=i)
        found = marketing.check(conn, s["caption"], s["hashtags"], s["claims"])
        bad = found["save"] + wording_problems(s["caption"], d, offer) + ([] if s["mood"] else ["It needs one mood tag."])
        out += [f"Post {i + 1}: {b}" for b in bad]
    return out


def write_week(conn, cfg, who: str, today: date | None = None, caller=None) -> dict:
    switches.require(conn, "MARKETING")
    switches.require(conn, "ARCHITECT")
    marketing.ensure_brands(conn)
    start = marketing.next_week_start(today or datetime.now(marketing.TORONTO).date())
    if conn.execute("SELECT 1 FROM mkt_batches WHERE brand = 'the_boss' AND week_start = %s", (start,)).fetchone():
        raise Refused(409, "That week is already drafted.")
    offer = offer_on(conn)
    live = "\n".join(f"- {r['key']}: {r['label']}{'' if r['ticked'] else ' (NOT live: say Coming soon)'}"
                     for r in marketing.live_list(conn))
    days = "\n".join(f"Day {i + 1} ({start + timedelta(days=i):%a %b} {(start + timedelta(days=i)).day}): launch line "
                     f'"{launch_line(start + timedelta(days=i), offer)}"' for i in range(7))
    user = f"The live list:\n{live}\n\nThe week:\n{days}\n\nWrite the 7 posts."
    specs, bad = [], ["not written yet"]
    for attempt in range(2):
        got = _ask(conn, cfg, user, caller)
        posts = sorted([p for p in got.get("posts") or [] if isinstance(p, dict)], key=lambda p: int(p.get("day") or 0))
        specs = [_spec(p, start + timedelta(days=i), i) for i, p in enumerate(posts[:7])]
        bad = problems(conn, specs, start, offer)
        if not bad:
            break
        user += "\n\nYour last try had these problems. Fix every one and answer with all 7 posts again:\n- " + "\n- ".join(bad)
    if bad:
        activity.log(conn, "brea", "marketing.week_refused", "marketing", problems=len(bad))
        raise Refused(422, "Brea's week didn't pass the brand checks, so nothing was saved: " + " ".join(bad[:6]))
    out = marketing.draft_week(conn, cfg, "brea", brand="the_boss", specs=specs, written_by="brea", start=start)
    return out


def rewrite(conn, cfg, post_id: int, note: str, who: str, caller=None) -> dict:
    """Dee sent a post back with a note: Brea writes ONE new version (a normal capped call), checked the same way."""
    switches.require(conn, "MARKETING")
    switches.require(conn, "ARCHITECT")
    p = conn.execute("SELECT p.*, b.written_by FROM mkt_posts p JOIN mkt_batches b ON b.id = p.batch_id WHERE p.id = %s",
                     (post_id,)).fetchone()
    if not p or p["written_by"] != "brea" or p["status"] != "changes_asked":
        raise Refused(409, "Only Brea's own posts that were sent back can be rewritten.")
    v = conn.execute("SELECT * FROM mkt_versions WHERE post_id = %s AND number = %s",
                     (post_id, p["current_version"])).fetchone()
    d = p["planned_at"].astimezone(marketing.TORONTO).date()
    offer = offer_on(conn)
    user = (f"Rewrite this ONE post (day {p['slot']}, {d:%a %b} {d.day}, launch line \"{launch_line(d, offer)}\"). "
            f"Danny's note: {note[:1000]}\n\nThe post now: {json.dumps({'caption': v['caption'], 'hashtags': v['hashtags'], 'claims': v['claims'], 'look': v['look'], 'mood': v['mood']})}\n"
            'Answer with {"posts": [one post]}.')
    got = _ask(conn, cfg, user, caller)
    posts = [x for x in got.get("posts") or [] if isinstance(x, dict)]
    if not posts:
        raise Refused(502, "Brea's rewrite didn't come back. Nothing was saved.")
    spec = _spec(posts[0], d, p["slot"] - 1)
    bad = marketing.check(conn, spec["caption"], spec["hashtags"], spec["claims"])["save"] + \
        wording_problems(spec["caption"], d, offer)
    if bad:
        raise Refused(422, "The rewrite didn't pass the brand checks, so nothing was saved: " + " ".join(bad[:4]))
    n = p["current_version"] + 1
    marketing._new_version(conn, post_id, n, spec, "brea", ("Rewritten from your note: " + note)[:200])
    conn.execute("UPDATE mkt_posts SET current_version = %s, status = 'ready' WHERE id = %s", (n, post_id))
    return {"post_id": post_id, "new_version": n}


def due_this_week(conn, now: datetime | None = None) -> bool:
    """Each week, on Tuesday from 10 AM Toronto, if next week isn't drafted yet (and both switches are on). Once."""
    local = (now or datetime.now(marketing.TORONTO)).astimezone(marketing.TORONTO)
    if local.weekday() != 1 or local.hour < 10:
        return False
    if not (switches.is_on(conn, "MARKETING") and switches.is_on(conn, "ARCHITECT")):
        return False
    start = marketing.next_week_start(local.date())
    if conn.execute("SELECT 1 FROM mkt_batches WHERE brand = 'the_boss' AND week_start = %s", (start,)).fetchone():
        return False
    # ONE automatic try per week (a refused week is never retried in a loop; Dee can still tap "Draft the week")
    return bool(conn.execute("INSERT INTO board_sent (kind, fingerprint) VALUES (%s, 'tried') ON CONFLICT DO NOTHING"
                             " RETURNING kind", (f"mkt_auto:{start.isoformat()}",)).fetchone())
