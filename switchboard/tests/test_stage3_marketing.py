"""Stage 3 (Dee, Dec 13): Brea writes the week from the CONFIRMED brand file, checked by code; one Review room item per
week; Buffer sending behind MARKETING_BUFFER (OFF), posted / held / failed reported back. No network: fakes only."""
import json
from datetime import date, datetime, timezone
from types import SimpleNamespace

import httpx
import pytest

from app import buffer, marketing, marketing_brea
from app.approvals import Refused
from tests.conftest import make_cfg, turn_on
from tests.test_marketing import TUESDAY, fake_videos, show_and_approve, v, week  # noqa: F401  (fixtures)

START = date(2026, 12, 14)          # the Monday after TUESDAY


def good_posts(dark=1, name=None):
    out = []
    for i in range(7):
        d = date(2026, 12, 14 + i)
        cap = f"Your whole team on one calendar. {marketing_brea.launch_line(d)} at theboss-app.com."
        if name and i == 2:
            cap += f" Ask {name}."
        out.append({"day": i + 1, "theme": f"Day {i + 1}", "type": "reel" if i == 0 else "single",
                    "look": "dark" if i < dark else "light", "mood": marketing_brea.MOODS[i % 6], "caption": cap,
                    "hashtags": ["#TheBOSS"], "claims": ["calendar"], "media": "V1" if i == 0 else "placeholder",
                    "clip_idea": "Brea at the front desk" if i else ""})
    return {"posts": out}


def caller_of(*replies):
    calls = []

    def caller(key, system, messages, **kw):
        calls.append({"system": system, "messages": messages, **kw})
        body = replies[min(len(calls) - 1, len(replies) - 1)]
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(body))],
                               usage=SimpleNamespace(input_tokens=5000, output_tokens=1500))
    return caller, calls


def test_launch_wording_follows_the_calendar():
    L = marketing_brea.launch_line
    assert L(date(2026, 12, 20)) == L(date(2027, 1, 11)) == "Launching January 18"
    assert L(date(2027, 1, 12)) == "6 days to go" and L(date(2027, 1, 16)) == "2 days to go"
    assert L(date(2027, 1, 17)) == "Tomorrow"
    assert L(date(2027, 1, 18)) == "Now open. Your first 30 days are free at theboss-app.com."
    assert L(date(2027, 2, 1), offer=False) == "Now open at theboss-app.com"
    bad = marketing_brea.wording_problems("Launching January 18. Available now for $139!", date(2026, 12, 20))
    assert any("available now" in b for b in bad) and any("currency" in b for b in bad)
    assert marketing_brea.wording_problems("Launching January 18. Solo is $139 USD a month.", date(2026, 12, 20)) == []


def test_only_the_confirmed_boss_section_is_sent():
    t = marketing_brea.confirmed_brand_text()
    assert t.startswith("## THE BOSS (CONFIRMED") and "BREA EXECUTIVE" not in t and "STILL OPEN" not in t


def test_brea_writes_the_week_with_one_review_item(db, fake_videos):
    cfg = make_cfg(db.url)
    with db.connection() as c:
        with pytest.raises(Exception):
            marketing_brea.write_week(c, cfg, "dee", today=TUESDAY, caller=caller_of(good_posts())[0])   # switches off
    turn_on(db, "MARKETING", "ARCHITECT")
    caller, calls = caller_of(good_posts())
    with db.connection() as c:
        out = marketing_brea.write_week(c, cfg, "dee", today=TUESDAY, caller=caller)
        batch = c.execute("SELECT * FROM mkt_batches WHERE id = %s", (out["batch_id"],)).fetchone()
        item = c.execute("SELECT * FROM approvals WHERE id = %s", (out["review_item"],)).fetchone()
        vs = c.execute("SELECT look, mood, created_by, media FROM mkt_versions ORDER BY post_id").fetchall()
        spent = c.execute("SELECT kind, usd FROM spend_by_kind").fetchall()
    assert batch["written_by"] == "brea" and batch["review_item"] == item["id"]
    assert item["subject_type"] == "marketing_week" and item["details"]["link"] == "/#marketing" and item["status"] == "pending"
    assert [x["look"] for x in vs].count("dark") == 1 and all(x["mood"] for x in vs) and vs[0]["created_by"] == "brea"
    assert vs[0]["media"][0]["kind"] == "video" and vs[1]["media"][0]["kind"] == "placeholder"
    assert calls[0]["model"] == "claude-sonnet-5-5" and "CONFIRMED BRAND FILE" in calls[0]["system"][0]["text"]
    assert "Launching January 18" in calls[0]["messages"][0]["content"] and spent[0]["kind"] == "marketing"


def test_problems_get_one_fix_then_nothing_is_saved(db, fake_videos):
    turn_on(db, "MARKETING", "ARCHITECT")
    cfg = make_cfg(db.url)
    caller, calls = caller_of(good_posts(name="Vagaro"), good_posts())
    with db.connection() as c:
        marketing_brea.write_week(c, cfg, "dee", today=TUESDAY, caller=caller)
    assert len(calls) == 2 and "Vagaro" in calls[1]["messages"][0]["content"]
    turn_on(db, "MARKETING")
    caller, calls = caller_of(good_posts(dark=3))
    with db.connection() as c:
        c.execute("DELETE FROM mkt_versions WHERE false")          # nothing; next week instead
        with pytest.raises(Refused) as e:
            marketing_brea.write_week(c, cfg, "dee", today=date(2026, 12, 15 + 7), caller=caller)
    assert e.value.code == 422 and "dark" in e.value.message and len(calls) == 2


def test_auto_draft_tries_once_a_week_on_tuesdays(db):
    tue = datetime(2026, 12, 15, 16, 0, tzinfo=timezone.utc)                # 11 AM Toronto, a Tuesday
    with db.connection() as c:
        assert not marketing_brea.due_this_week(c, tue)                     # switches off
    turn_on(db, "MARKETING", "ARCHITECT")
    with db.connection() as c:
        assert marketing_brea.due_this_week(c, tue) and not marketing_brea.due_this_week(c, tue)
        assert not marketing_brea.due_this_week(c, tue.replace(day=16))


def approved_card(db, c):
    posts = c.execute("SELECT * FROM mkt_posts ORDER BY slot").fetchall()
    marketing.tick(c, "calendar", True, "dee")
    show_and_approve(c, posts[1]["id"])                                     # Tuesday's picture post
    return posts[1]


def test_buffer_off_sends_nothing_then_holds_reports_and_posts(db, week, monkeypatch):
    cfg = make_cfg(db.url, public_url="https://factory.example")
    never = httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("must not send")))
    with db.connection() as c:
        p = approved_card(db, c)
    late = datetime(2026, 12, 20, tzinfo=timezone.utc)
    assert buffer.send_due(db, cfg, never, late) == []                      # MARKETING_BUFFER off
    turn_on(db, "MARKETING_BUFFER")
    held = buffer.send_due(db, cfg, never, late)
    assert held[0]["state"] == "held" and "BUFFER_ACCESS_TOKEN" in held[0]["why"]
    monkeypatch.setenv("BUFFER_ACCESS_TOKEN", "buf-test")
    monkeypatch.setenv("BUFFER_CHANNEL_ID", "chan-1")
    with db.connection() as c:
        c.execute("UPDATE mkt_queue SET state = 'in_factory'")
    seen = []

    def api(request):
        seen.append(json.loads(request.content))
        assert request.headers["authorization"] == "Bearer buf-test"
        return httpx.Response(200, json={"data": {"createPost": {"post": {"id": "bp1", "dueAt": None}}}})
    assert buffer.send_due(db, cfg, httpx.Client(transport=httpx.MockTransport(api)), late)[0]["state"] == "posted"
    inp = seen[0]["variables"]["input"]
    assert inp["channelId"] == "chan-1" and inp["mode"] == "shareNow" and inp["schedulingType"] == "automatic"
    url = inp["assets"][0]["image"]["url"]
    assert url.startswith("https://factory.example/m/") and "createPost" in seen[0]["query"]
    with db.connection() as c:
        q = c.execute("SELECT state, buffer_post_id FROM mkt_queue").fetchone()
    assert q["state"] == "posted" and q["buffer_post_id"] == "bp1"
    sha, rest = url.split("/m/")[1].split("?")
    e, s = rest.split("&")
    assert buffer.link_ok(cfg, sha, e[2:], s[2:]) and not buffer.link_ok(cfg, sha, e[2:], "0" * 32)


def test_buffer_errors_retry_then_fail(db, week, monkeypatch):
    monkeypatch.setenv("BUFFER_ACCESS_TOKEN", "buf-test")
    monkeypatch.setenv("BUFFER_CHANNEL_ID", "chan-1")
    cfg = make_cfg(db.url, public_url="https://factory.example")
    with db.connection() as c:
        approved_card(db, c)
    turn_on(db, "MARKETING_BUFFER")
    bad = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"data": {"createPost": {"message": "Invalid channel"}}})))
    late = datetime(2026, 12, 20, tzinfo=timezone.utc)
    states = [buffer.send_due(db, cfg, bad, late)[0]["state"] for _ in range(buffer.MAX_TRIES)]
    assert states[:-1] == ["retrying"] * (buffer.MAX_TRIES - 1) and states[-1] == "failed"
    with db.connection() as c:
        assert "Invalid channel" in c.execute("SELECT last_error FROM mkt_queue").fetchone()["last_error"]
