"""Overnight Stage B (Dee, Dec 15): video posts from the online Factory. The Aurora agent uploads the WHOLE pinned file
(checked by SHA-256) to the media volume; the preview plays it from there; a file that no longer matches = held, never
sent. No network: fakes only."""
import base64
import hashlib
from datetime import datetime, timezone

import httpx
import pytest

from app import buffer, marketing, media_store
from app.marketing_content import VIDEOS
from tests.conftest import make_cfg, turn_on
from tests.test_marketing import TUESDAY, show_and_approve, tick_all


@pytest.fixture
def aurora_only(db, tmp_path, monkeypatch):
    """Videos exist only 'on the Aurora' (moved away after pinning), like the online Factory sees them."""
    away = {}
    for k in list(VIDEOS):
        p = tmp_path / "aurora" / f"{k}.mp4"
        p.parent.mkdir(exist_ok=True)
        body = (k.encode() * 300_000)[: 1_500_000 + len(k)]           # > 1 MB: more than one piece
        p.write_bytes(body)
        monkeypatch.setitem(VIDEOS, k, {**VIDEOS[k], "path": str(p), "sha256": hashlib.sha256(body).hexdigest()})
        away[k] = body
    turn_on(db, "MARKETING")
    with db.connection() as c:
        b = marketing.draft_week(c, make_cfg(db.url), "dee", today=TUESDAY)
        posts = c.execute("SELECT * FROM mkt_posts WHERE batch_id = %s ORDER BY slot", (b["batch_id"],)).fetchall()
    for k in VIDEOS:
        (tmp_path / "aurora" / f"{k}.mp4").unlink()                      # not on this machine any more
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "volume"))
    return posts, away


def upload(c, intake, frame, body: bytes, piece=1024 * 1024):
    sha = frame["sha256"]
    for i in range(0, max(1, -(-len(body) // piece))):
        assert intake.chunk(c, {"sha256": sha, "i": i, "data": base64.b64encode(body[i * piece:(i + 1) * piece]).decode()})["ok"]
    return intake.done(c, {"sha256": sha, "bytes": len(body)})


def test_without_the_file_a_video_post_says_why_and_the_factory_asks_for_it(db, aurora_only, monkeypatch):
    posts, _ = aurora_only
    with db.connection() as c:
        ver = c.execute("SELECT media FROM mkt_versions WHERE post_id = %s", (posts[0]["id"],)).fetchone()
        assert "isn't on the Factory yet" in marketing.media_problems(ver["media"], c)[0]
        f = media_store.next_ask(c)
        assert f["t"] == "media_want" and f["sha256"] == VIDEOS["V1"]["sha256"] and f["path"] == VIDEOS["V1"]["path"]
        nxt = media_store.next_ask(c)
        assert nxt is None or nxt["sha256"] != f["sha256"]                    # not asked twice within 10 minutes
        c.execute("UPDATE switches SET is_on = false WHERE key = 'MARKETING'")
        c.execute("DELETE FROM media_store")
        assert media_store.next_ask(c) is None                                # MARKETING off: never asks
    monkeypatch.delenv("MEDIA_DIR")
    turn_on(db, "MARKETING")
    with db.connection() as c:
        assert media_store.next_ask(c) is None                                # no volume: never asks


def test_whole_file_upload_is_kept_and_the_preview_serves_it(db, aurora_only):
    posts, away = aurora_only
    intake = media_store.Intake()
    with db.connection() as c:
        f = media_store.next_ask(c)
        assert upload(c, intake, f, away["V1"])["stored"]
        ver = c.execute("SELECT media FROM mkt_versions WHERE post_id = %s", (posts[0]["id"],)).fetchone()
        assert marketing.media_problems(ver["media"], c) == []
        path = marketing.media_path(c, f["sha256"])
        row = c.execute("SELECT state, bytes FROM media_store WHERE sha256 = %s", (f["sha256"],)).fetchone()
    assert path.endswith(f["sha256"] + ".mp4") and open(path, "rb").read() == away["V1"]
    assert row["state"] == "uploaded" and row["bytes"] == len(away["V1"])


def test_a_damaged_or_unasked_upload_is_never_kept(db, aurora_only, tmp_path):
    _, away = aurora_only
    intake = media_store.Intake()
    with db.connection() as c:
        assert not intake.chunk(c, {"sha256": "a" * 64, "i": 0, "data": "AAAA"})["ok"]          # never asked for
        f = media_store.next_ask(c)
        bad = upload(c, intake, f, away["V1"][:-1] + b"X")                                     # one byte changed
        row = c.execute("SELECT state, why FROM media_store WHERE sha256 = %s", (f["sha256"],)).fetchone()
    assert not bad["ok"] and row["state"] == "refused" and "damaged" in row["why"]
    assert not any((tmp_path / "volume").glob("*.mp4")) and not any((tmp_path / "volume").glob("*.part"))


def test_aurora_copy_changed_means_held_with_the_reason(db, aurora_only):
    posts, _ = aurora_only
    intake = media_store.Intake()
    with db.connection() as c:
        f = media_store.next_ask(c)
        intake.refused(c, {"sha256": f["sha256"], "why": "changed"})
        ver = c.execute("SELECT media FROM mkt_versions WHERE post_id = %s", (posts[0]["id"],)).fetchone()
        assert "no longer matches its pinned fingerprint" in marketing.media_problems(ver["media"], c)[0]
        n = media_store.next_ask(c)
        assert n is None or n["sha256"] != f["sha256"]                    # not asked again for an hour


def test_stored_copy_that_stops_matching_is_held_not_sent(db, aurora_only, monkeypatch):
    posts, away = aurora_only
    monkeypatch.setenv("BUFFER_ACCESS_TOKEN", "buf-test")
    monkeypatch.setenv("BUFFER_CHANNEL_ID", "chan-1")
    monkeypatch.setenv("BUFFER_ORGANIZATION_ID", "org-1")
    cfg = make_cfg(db.url, public_url="https://factory.example")
    intake = media_store.Intake()
    with db.connection() as c:
        upload(c, intake, media_store.next_ask(c), away["V1"])
        tick_all(c)
        show_and_approve(c, posts[0]["id"])                                  # the reel, approved from the online copy
        path = marketing.media_path(c, VIDEOS["V1"]["sha256"])
    turn_on(db, "MARKETING_BUFFER")
    with open(path, "r+b") as fh:                                           # the stored copy no longer matches
        fh.write(b"Z")
    never = httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("must not send")))
    out = buffer.send_due(db, cfg, never, datetime(2026, 12, 20, tzinfo=timezone.utc))
    assert out and out[0]["state"] == "held" and "video" in out[0]["why"]


def test_the_preview_streams_the_stored_video_in_pieces(db, aurora_only, signed_in):
    """Phones play video with Range requests; the stored copy answers 206 with exactly the asked bytes."""

    _, away = aurora_only
    with db.connection() as c:
        f = media_store.next_ask(c)
        upload(c, media_store.Intake(), f, away["V1"])
    client = signed_in
    r = client.get(f"/api/marketing/media/{f['sha256']}", headers={"Range": "bytes=0-99"})
    assert r.status_code == 206 and r.content == away["V1"][:100] and r.headers["content-type"] == "video/mp4"
    assert client.get(f"/api/marketing/media/{'0' * 64}").status_code == 404
