"""Stage 3 (Dee, Dec 13): Brea writes the week from the CONFIRMED brand file, checked by code; one Review room item per
week; Buffer sending behind MARKETING_BUFFER (OFF), posted / held / failed reported back. No network: fakes only."""
import base64
import hashlib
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


def fake_buffer(seen, create=None, upload=None):
    """A stand-in Buffer: the upload service (tus) and the GraphQL API. Records every request."""
    def api(request):
        seen.append(request)
        assert request.headers["authorization"] == "Bearer buf-test"
        if request.url.host == "uploads.buffer.com":
            if upload:
                return upload(request)
            return httpx.Response(201, json={"id": f"asset-{len(seen)}", "status": "ready", "type": "image",
                                             "size": int(request.headers["upload-length"])})
        if create:
            return create(request)
        return httpx.Response(200, json={"data": {"createPost": {"post": {"id": "bp1", "dueAt": None}}}})
    return httpx.Client(transport=httpx.MockTransport(api))


def connect(monkeypatch):
    monkeypatch.setenv("BUFFER_ACCESS_TOKEN", "buf-test")
    monkeypatch.setenv("BUFFER_ORGANIZATION_ID", "org-1")
    monkeypatch.setenv("BUFFER_CHANNEL_ID", "chan-1")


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
    assert "BUFFER_ORGANIZATION_ID" in held[0]["why"]
    connect(monkeypatch)
    with db.connection() as c:
        c.execute("UPDATE mkt_queue SET state = 'in_factory'")
    seen = []
    assert buffer.send_due(db, cfg, fake_buffer(seen), late)[0]["state"] == "posted"
    up, gql = seen[0], seen[1]
    assert up.url == httpx.URL(buffer.UPLOAD_URL) and up.method == "POST"           # 1. the file's bytes, uploaded
    assert up.headers["tus-resumable"] == "1.0.0" and up.headers["content-type"] == "application/offset+octet-stream"
    with db.connection() as c:
        ver = c.execute("SELECT media FROM mkt_versions WHERE post_id = %s", (p["id"],)).fetchone()["media"]
        path = marketing.media_path(c, ver[0]["sha256"])
    assert up.content == open(path, "rb").read() and up.headers["upload-length"] == str(len(up.content))
    meta = dict(x.split(" ") for x in up.headers["upload-metadata"].split(","))
    assert base64.b64decode(meta["organizationId"]).decode() == "org-1" and "filename" in meta
    body = json.loads(gql.content)                                                   # 2. the post, by that id
    inp = body["variables"]["input"]
    assert inp["channelId"] == "chan-1" and inp["mode"] == "shareNow" and inp["schedulingType"] == "automatic"
    assert inp["assets"] == [{"image": {"id": "asset-1"}}] and "saveToDraft" not in inp
    assert "createPost" in body["query"] and "url" not in json.dumps(inp["assets"])
    with db.connection() as c:
        q = c.execute("SELECT state, buffer_post_id FROM mkt_queue").fetchone()
        kept = c.execute("SELECT asset_id, kind FROM buffer_assets").fetchall()
    assert q["state"] == "posted" and q["buffer_post_id"] == "bp1"
    assert [(r["asset_id"], r["kind"]) for r in kept] == [("asset-1", "image")]


def test_buffer_errors_retry_then_fail(db, week, monkeypatch):
    connect(monkeypatch)
    cfg = make_cfg(db.url, public_url="https://factory.example")
    with db.connection() as c:
        approved_card(db, c)
    turn_on(db, "MARKETING_BUFFER")
    seen = []
    bad = fake_buffer(seen, create=lambda r: httpx.Response(200, json={"data": {"createPost": {"message": "Invalid channel"}}}))
    late = datetime(2026, 12, 20, tzinfo=timezone.utc)
    states = [buffer.send_due(db, cfg, bad, late)[0]["state"] for _ in range(buffer.MAX_TRIES)]
    assert states[:-1] == ["retrying"] * (buffer.MAX_TRIES - 1) and states[-1] == "failed"
    assert sum(r.url.host == "uploads.buffer.com" for r in seen) == 1                # uploaded once, id reused
    with db.connection() as c:
        assert "Invalid channel" in c.execute("SELECT last_error FROM mkt_queue").fetchone()["last_error"]


@pytest.mark.parametrize("status,state,words", [
    (403, "held", "assets:write"), (415, "held", "file type"), (413, "held", "too big"),
    (429, "retrying", "busy"), (503, "retrying", "answered 503")])
def test_upload_refusals_hold_or_retry_with_plain_words(db, week, monkeypatch, status, state, words):
    connect(monkeypatch)
    cfg = make_cfg(db.url)
    with db.connection() as c:
        approved_card(db, c)
    turn_on(db, "MARKETING_BUFFER")
    seen = []
    client = fake_buffer(seen, create=lambda r: pytest.fail("no post without its file"),
                         upload=lambda r: httpx.Response(status, headers={"Retry-After": "30"}))
    out = buffer.send_due(db, cfg, client, datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert out[0]["state"] == state and words in out[0]["why"] and out[0]["why"].startswith("Upload:")
    with db.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM buffer_assets").fetchone()["n"] == 0


def test_big_video_goes_in_pieces_and_a_changed_file_is_never_sent(tmp_path, monkeypatch):
    monkeypatch.setattr(buffer, "ONE_SHOT_MAX", 10)
    monkeypatch.setattr(buffer, "PIECE", 8)
    f = tmp_path / "clip.mp4"
    f.write_bytes(b"0123456789abcdefghij")                                 # 20 bytes: 8 + 8 + 4
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    seen = []

    def up(r):
        if r.method == "POST":
            assert r.content == b"" and r.headers["upload-length"] == "20"
            return httpx.Response(201, headers={"Location": "/uploads/abc"})
        assert r.url == httpx.URL("https://uploads.buffer.com/uploads/abc")
        end = int(r.headers["upload-offset"]) + len(r.content)
        return httpx.Response(204) if end < 20 else httpx.Response(200, json={"id": "vid-9", "status": "ready"})
    client = fake_buffer(seen, upload=up)
    assert buffer.upload(client, "buf-test", "org-1", str(f), "video", sha)["id"] == "vid-9"
    assert [r.headers.get("upload-offset") for r in seen] == [None, "0", "8", "16"]
    assert b"".join(r.content for r in seen[1:]) == f.read_bytes()
    with pytest.raises(buffer.UploadProblem) as e:                          # changed since approval: never sent
        buffer.upload(client, "buf-test", "org-1", str(f), "video", "0" * 64)
    assert "fingerprint" in e.value.why and not e.value.retry and len(seen) == 4
    with pytest.raises(buffer.UploadProblem):                               # not a type Buffer takes
        buffer.upload(client, "buf-test", "org-1", str(f).replace(".mp4", ".gif"), "image", sha)


def test_draft_test_makes_one_draft_with_switch_off_and_changes_nothing(db, week, monkeypatch):
    connect(monkeypatch)
    with db.connection() as c:
        approved_card(db, c)
        before = c.execute("SELECT state, tries FROM mkt_queue").fetchall()
    seen = []
    res = buffer.draft_test(db, fake_buffer(seen))                          # MARKETING_BUFFER is OFF
    assert res["ok"] and res["draft_id"] == "bp1" and res["assets"] == ["image"]
    inp = json.loads(seen[-1].content)["variables"]["input"]
    assert inp["saveToDraft"] is True and inp["mode"] == "addToQueue"
    with db.connection() as c:
        assert c.execute("SELECT state, tries FROM mkt_queue").fetchall() == before
        assert c.execute("SELECT count(*) AS n FROM activity_log WHERE kind = 'marketing.buffer_draft_test'"
                         ).fetchone()["n"] == 1
    ok, what = buffer.delete_post(fake_buffer(seen, create=lambda r: httpx.Response(
        200, json={"data": {"deletePost": {"__typename": "DeletePostSuccess", "id": "bp1"}}})), "buf-test", "bp1")
    assert ok and what == "bp1" and json.loads(seen[-1].content)["variables"]["input"] == {"id": "bp1"}
    monkeypatch.delenv("BUFFER_ORGANIZATION_ID")
    assert not buffer.draft_test(db, fake_buffer(seen))["ok"]
