"""Marketing wing (Dee, 2026-12-05). No approval, no post; Brea can never approve; whole videos pinned by SHA-256;
placeholders never approved; demo names only; claims only from Dee's ticked live list; Approve all only after every
post has been shown. Videos here are throwaway files standing in for Dee's (her real files are never touched)."""
import hashlib
import json
import time
from datetime import date

import psycopg
import pytest

from app import marketing, signing
from app.approvals import Refused
from app.marketing_content import LIVE_LIST, VIDEOS, WEEK
from tests.conftest import HDR, make_cfg, turn_on

TUESDAY = date(2026, 12, 8)


@pytest.fixture
def fake_videos(tmp_path, monkeypatch):
    for k in list(VIDEOS):
        p = tmp_path / f"{k}.mp4"
        p.write_bytes(k.encode() * 5000)
        monkeypatch.setitem(VIDEOS, k, {**VIDEOS[k], "path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    return tmp_path


@pytest.fixture
def week(db, fake_videos):
    turn_on(db, "MARKETING")
    with db.connection() as c:
        b = marketing.draft_week(c, make_cfg(db.url), "dee", today=TUESDAY)
        posts = c.execute("SELECT * FROM mkt_posts WHERE batch_id = %s ORDER BY slot", (b["batch_id"],)).fetchall()
    return b, posts


def v(c, post_id, n=None):
    return c.execute("SELECT * FROM mkt_versions WHERE post_id = %s ORDER BY number DESC LIMIT 1", (post_id,)).fetchone() \
        if n is None else c.execute("SELECT * FROM mkt_versions WHERE post_id = %s AND number = %s", (post_id, n)).fetchone()


def tick_all(c):
    for r in marketing.live_list(c):
        marketing.tick(c, r["key"], True, "dee")


def show_and_approve(c, post_id):
    ver = v(c, post_id)
    marketing.mark_shown(c, post_id, ver["number"])
    return marketing.decide(c, post_id, ver["number"], ver["fingerprint"], "approve", "dee")


# ── switch off ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_switch_off_does_nothing(signed_in, db):
    assert signed_in.get("/api/marketing").json()["on"] is False
    for url, body in (("/api/marketing/week", {}), ("/api/marketing/live/calendar", {"ticked": True}),
                      ("/api/marketing/posts/1/shown", {"version": 1}), ("/api/marketing/posts/1/decide", {}),
                      ("/api/marketing/batches/1/approve-all", {"items": []})):
        r = signed_in.post(url, json=body, headers=HDR)
        assert r.status_code == 409 and r.json()["message"] == "Switch off", url
    assert signed_in.get("/api/marketing/media/" + "0" * 64).status_code == 409
    with db.connection() as c:
        for t in ("mkt_batches", "mkt_posts", "mkt_versions", "mkt_decisions", "mkt_queue"):
            assert c.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"] == 0


def test_buffer_switch_exists_and_starts_off(signed_in):
    sw = signed_in.get("/api/state").json()["switches"]
    assert sw["MARKETING_BUFFER"]["on"] is False and sw["MARKETING"]["on"] is False


# ── drafting ──────────────────────────────────────────────────────────────────────────────────────────────────────
def test_week_dates_and_seven_frozen_versions(db, week):
    b, posts = week
    assert b["label"] == "Posts for Dec 14–20" and len(posts) == 7
    assert [p["planned_at"].isoformat() for p in posts][:2] == ["2026-12-15T00:00:00+00:00", "2026-12-16T00:00:00+00:00"]
    with db.connection() as c:
        for p in posts:
            ver = v(c, p["id"])
            assert ver["number"] == 1 and p["status"] == "ready"
            assert marketing.fingerprint(ver["post_type"], ver["caption"], ver["hashtags"], ver["media"]) == ver["fingerprint"]


def test_videos_are_whole_files_pinned_and_placeholders_labelled(db, week):
    _, posts = week
    with db.connection() as c:
        mon, sat, wed = v(c, posts[0]["id"]), v(c, posts[5]["id"]), v(c, posts[2]["id"])
    assert mon["media"][0]["kind"] == "video" and mon["media"][0]["sha256"] == VIDEOS["V1"]["sha256"]
    assert sat["media"][0]["sha256"] == VIDEOS["V4"]["sha256"]
    assert wed["media"][0]["kind"] == "placeholder" and wed["media"][0]["label"] == "PLACEHOLDER — real Brea clip coming"
    # Dee, Dec 5: the live list alone decides "Coming soon"; every feature Monday mentions is ticked, so no caption in
    # the week hard-codes "coming soon" and nothing was saved as coming soon
    assert mon["coming_soon"] == []
    assert not any("coming soon" in w["caption"].lower() for w in WEEK)
    assert not any("coming_soon" in w for w in WEEK)
    assert len(mon["caption"]) <= 2200


def test_heads_up_with_brea_alerts_off_is_a_labelled_demo_message(db, week):
    b, _ = week
    with db.connection() as c:
        hu = c.execute("SELECT heads_up FROM mkt_batches WHERE id = %s", (b["batch_id"],)).fetchone()["heads_up"]
        assert c.execute("SELECT count(*) AS n FROM outbox").fetchone()["n"] == 0
    assert hu["queued"] is False and hu["text"].startswith("Your posts for next week are ready")
    assert "ALERTS_TO_BREA" in hu["why_not"]


def test_heads_up_goes_through_the_alert_path_when_alerts_on(db, fake_videos):
    turn_on(db, "MARKETING", "ALERTS_TO_BREA")
    with db.connection() as c:
        marketing.draft_week(c, make_cfg(db.url), "dee", today=TUESDAY)
        row = c.execute("SELECT kind, level, payload FROM outbox").fetchone()
    assert row["kind"] == "marketing.review_ready" and row["level"] == "needs_you"
    assert row["payload"]["summary"].startswith("Your posts for next week are ready")


def test_same_week_twice_refused(db, week):
    with db.connection() as c, pytest.raises(Refused):
        marketing.draft_week(c, make_cfg(db.url), "dee", today=TUESDAY)


# ── checks ────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_checks_names_soon_limits_claims(db, week):
    with db.connection() as c:
        assert any("demo names" in x for x in marketing.check(c, "Booked by Dee today", [], [], [])["save"])
        assert any("Vagaro" in x for x in marketing.check(c, "Better than Vagaro", [], [], [])["save"])
        assert any("Coming soon" in x for x in marketing.check(c, "Payroll is on its way", [], [])["save"])
        assert not marketing.check(c, "Payroll: Coming soon", [], [])["save"]
        assert any("2200" in x for x in marketing.check(c, "x" * 2201, [], [])["save"])
        assert any("30" in x for x in marketing.check(c, "ok", ["#a"] * 31, [])["save"])
        assert any("isn't on the live list" in x for x in marketing.check(c, "ok", [], ["teleport"])["save"])


def test_the_live_list_alone_decides_coming_soon(db, week):
    """Dee, Dec 5: ticked = live, unticked = "Coming soon". Checked for every line, no feature named."""
    with db.connection() as c:
        for r in marketing.live_list(c):
            k = r["key"]
            assert not marketing.check(c, "ok", [], [k])["approve"], k                 # ticked: live
            marketing.tick(c, k, False, "dee")                                       # the feature slipped
            assert any("live list" in x and "Coming soon" in x
                       for x in marketing.check(c, "ok", [], [k])["approve"]), k     # must say Coming soon
            assert not marketing.check(c, "Coming soon.", [], [k])["approve"], k       # and then it's fine
            assert marketing.unticked(c, [k]) == [r["label"]]
            marketing.tick(c, k, True, "dee")
            assert marketing.unticked(c, [k]) == []


def test_every_launch_line_starts_ticked(db, week):
    with db.connection() as c:
        lv = marketing.live_list(c)
    assert len(lv) >= 20 and len(lv) == len(LIVE_LIST)
    assert all(r["at_launch"] for r in lv)                                     # Dee, Dec 5: all expected at launch
    assert all(r["ticked"] == r["at_launch"] for r in lv)
    assert all(r["ticked_by"] == "MASTER_LIST At launch" for r in lv if r["ticked"])


# ── approval rules ────────────────────────────────────────────────────────────────────────────────────────────────
def test_approve_needs_the_post_shown_first(db, week):
    _, posts = week
    with db.connection() as c:
        tick_all(c)
        ver = v(c, posts[1]["id"])
        with pytest.raises(Refused, match="Look at this post first"):
            marketing.decide(c, posts[1]["id"], 1, ver["fingerprint"], "approve", "dee")


def test_approve_refused_when_dee_unticks_a_feature(db, week):
    _, posts = week
    with db.connection() as c:
        marketing.tick(c, "calendar", False, "dee")                       # the feature slipped
        with pytest.raises(Refused, match="Unticked on the live list"):
            show_and_approve(c, posts[1]["id"])


def test_monday_approves_with_the_default_live_list(db, week):
    _, posts = week
    with db.connection() as c:
        assert show_and_approve(c, posts[0]["id"])["status"] == "scheduled"


def test_approve_schedules_inside_the_factory_only(db, week):
    _, posts = week
    with db.connection() as c:
        tick_all(c)
        out = show_and_approve(c, posts[1]["id"])
        q = c.execute("SELECT * FROM mkt_queue").fetchall()
        assert c.execute("SELECT count(*) AS n FROM outbox").fetchone()["n"] == 0
    assert out["status"] == "scheduled" and len(q) == 1 and q[0]["state"] == "in_factory"


def test_stale_version_or_wrong_fingerprint_refused_and_logged(signed_in, db, week):
    _, posts = week
    pid = posts[1]["id"]
    with db.connection() as c:
        tick_all(c)
        marketing.mark_shown(c, pid, 1)
    r = signed_in.post(f"/api/marketing/posts/{pid}/decide", headers=HDR,
                       json={"version": 1, "fingerprint": "f" * 64, "decision": "approve"})
    assert r.status_code == 409 and "older version" in r.json()["message"]
    with db.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM mkt_decisions").fetchone()["n"] == 0
        assert c.execute("SELECT count(*) AS n FROM activity_log WHERE kind = 'marketing.refused'").fetchone()["n"] == 1


def test_placeholder_can_never_be_approved(db, week):
    _, posts = week
    with db.connection() as c:
        tick_all(c)
        with pytest.raises(Refused, match="placeholder"):
            show_and_approve(c, posts[2]["id"])


def test_changed_video_cant_be_approved_or_served(signed_in, db, week, fake_videos):
    _, posts = week
    (fake_videos / "V1.mp4").write_bytes(b"re-cut")             # someone changed the file
    with db.connection() as c:
        tick_all(c)
        with pytest.raises(Refused, match="changed or isn't on this machine"):
            show_and_approve(c, posts[0]["id"])
    assert signed_in.get("/api/marketing/media/" + VIDEOS["V1"]["sha256"]).status_code == 404


def test_whole_video_approves_and_is_served_untouched(signed_in, db, week, fake_videos):
    _, posts = week
    with db.connection() as c:
        tick_all(c)
        assert show_and_approve(c, posts[5]["id"])["status"] == "scheduled"
    r = signed_in.get("/api/marketing/media/" + VIDEOS["V4"]["sha256"])
    assert r.status_code == 200 and r.content == (fake_videos / "V4.mp4").read_bytes()
    assert signed_in.get("/api/marketing/media/" + "a" * 64).status_code == 404
    assert signed_in.get("/api/marketing/media/..%2F..%2Fapp%2Fconfig.py").status_code == 404


def test_media_is_owner_only(client, db, week):
    assert client.get("/api/marketing/media/" + VIDEOS["V4"]["sha256"]).status_code == 401


# ── the database itself: no approval, no post; frozen rows ────────────────────────────────────────────────────────
def test_database_refuses_scheduled_without_approval(db_url, week):
    _, posts = week
    with psycopg.connect(db_url, autocommit=True) as c:
        with pytest.raises(psycopg.Error, match="no approval, no post"):
            c.execute("UPDATE mkt_posts SET status = 'scheduled' WHERE id = %s", (posts[1]["id"],))
        with pytest.raises(psycopg.Error, match="no approval, no post"):
            c.execute("INSERT INTO mkt_queue (post_id, version, fingerprint, planned_at) SELECT post_id, number, fingerprint,"
                      " now() FROM mkt_versions WHERE post_id = %s", (posts[1]["id"],))
        with pytest.raises(psycopg.Error, match="frozen"):
            c.execute("UPDATE mkt_versions SET caption = 'edited' WHERE post_id = %s", (posts[1]["id"],))
        with pytest.raises(psycopg.Error, match="frozen"):
            c.execute("DELETE FROM mkt_versions WHERE post_id = %s", (posts[1]["id"],))
        with pytest.raises(psycopg.Error):                      # Brea can never approve, even straight in the database
            c.execute("INSERT INTO mkt_decisions (post_id, version, fingerprint, decision, channel, by_whom)"
                      " SELECT post_id, number, fingerprint, 'approve', 'brea', 'brea3' FROM mkt_versions WHERE post_id = %s",
                      (posts[1]["id"],))


# ── Brea ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_brea_can_never_approve(db, week):
    _, posts = week
    with db.connection() as c:
        tick_all(c)
        ver = v(c, posts[1]["id"])
        marketing.mark_shown(c, posts[1]["id"], 1)
        with pytest.raises(Refused, match="Brea can't approve"):
            marketing.decide(c, posts[1]["id"], 1, ver["fingerprint"], "approve", "brea3", channel="brea")


def _brea_post(client, ev):
    body = json.dumps(ev).encode()
    return client.post("/brea/v1/marketing/decisions", content=body,
                       headers={"Factory-Door-Signature": signing.header(int(time.time()), body, "b2f-test")})


def test_brea_door_passes_on_skip_but_never_approve(client, db, week):
    _, posts = week
    turn_on(db, "ALERTS_TO_BREA")
    with db.connection() as c:
        tick_all(c)
        a, b = v(c, posts[1]["id"]), v(c, posts[3]["id"])
        marketing.mark_shown(c, posts[1]["id"], 1)
    r = _brea_post(client, {"id": "d1", "post_id": posts[1]["id"], "post_version": 1, "fingerprint": a["fingerprint"],
                            "decision": "approve"})
    assert r.status_code == 403
    r = _brea_post(client, {"id": "d2", "post_id": posts[3]["id"], "post_version": 1, "fingerprint": b["fingerprint"],
                            "decision": "skip", "note": "Dee said skip this one"})
    assert r.status_code == 200 and r.json()["status"] == "skipped"
    assert _brea_post(client, {"id": "d2", "post_id": posts[3]["id"]}).json()["duplicate"] is True
    unsigned = client.post("/brea/v1/marketing/decisions", content=b'{"id":"x"}')
    assert unsigned.status_code == 401


def test_brea_door_off_with_alerts_off(client, db, week):
    assert _brea_post(client, {"id": "z"}).status_code == 409


# ── Send changes, Skip, Approve all ───────────────────────────────────────────────────────────────────────────────
def test_send_changes_makes_a_new_version_and_the_old_one_cant_be_approved(db, week):
    _, posts = week
    pid = posts[1]["id"]
    with db.connection() as c:
        tick_all(c)
        old = v(c, pid)
        marketing.mark_shown(c, pid, 1)
        out = marketing.decide(c, pid, 1, old["fingerprint"], "changes", "dee", note="Shorter please")
        new = v(c, pid)
        assert out["new_version"] == 2 and new["what_changed"] == "Shorter caption, gold border"
        assert new["fingerprint"] != old["fingerprint"]
        with pytest.raises(Refused, match="older version"):
            marketing.decide(c, pid, 1, old["fingerprint"], "approve", "dee")
        with pytest.raises(Refused, match="Look at this post first"):     # v2 has to be shown on its own
            marketing.decide(c, pid, 2, new["fingerprint"], "approve", "dee")
        assert show_and_approve(c, pid)["status"] == "scheduled"
        assert v(c, pid, 1)["caption"] == WEEK[1]["caption"]                 # v1 kept, unchanged


def test_skip_means_never_posted(db, week):
    _, posts = week
    with db.connection() as c:
        tick_all(c)
        ver = v(c, posts[3]["id"])
        marketing.decide(c, posts[3]["id"], 1, ver["fingerprint"], "skip", "dee")
        with pytest.raises(Refused, match="skipped"):
            show_and_approve(c, posts[3]["id"])


def test_approve_all_only_after_every_post_shown(signed_in, db, week):
    b, posts = week
    with db.connection() as c:
        tick_all(c)
        items = [{"post_id": p["id"], "version": 1, "fingerprint": v(c, p["id"])["fingerprint"]} for p in posts]
        for p in posts[:6]:
            marketing.mark_shown(c, p["id"], 1)
    r = signed_in.post(f"/api/marketing/batches/{b['batch_id']}/approve-all", json={"items": items}, headers=HDR)
    assert r.status_code == 409 and "6 of 7 shown" in r.json()["message"]
    with db.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM mkt_queue").fetchone()["n"] == 0
        marketing.mark_shown(c, posts[6]["id"], 1)
    out = signed_in.post(f"/api/marketing/batches/{b['batch_id']}/approve-all", json={"items": items}, headers=HDR).json()
    assert sorted(out["approved"]) == sorted(posts[i]["id"] for i in (0, 1, 3, 5))
    assert {x["post_id"] for x in out["not_approved"]} == {posts[i]["id"] for i in (2, 4, 6)}       # the placeholders
    assert all("placeholder" in x["why"] for x in out["not_approved"])


def test_overview_shows_blockers_and_hides_file_paths(signed_in, db, week):
    o = signed_in.get("/api/marketing").json()
    assert o["on"] and o["buffer_on"] is False and o["batch"]["label"] == "Posts for Dec 14–20"
    mon = o["batch"]["posts"][0]
    assert not mon["blockers"] and "path" not in mon["media"][0]
    assert signed_in.post("/api/marketing/live/marketing", json={"ticked": False}, headers=HDR).status_code == 200
    mon = signed_in.get("/api/marketing").json()["batch"]["posts"][0]
    assert any("live list" in x for x in mon["blockers"])
    assert "BREA_UNREAL" not in json.dumps(o)
