import psycopg
import pytest

from app import activity, switches
from tests.conftest import HDR, PASSWORD


def test_every_switch_starts_off(db):
    with db.connection() as c:
        states = switches.all_states(c)
    assert set(states) == set(switches.ALL)
    assert not any(v["on"] for v in states.values())


def test_activity_log_is_append_only(db):
    with db.connection() as c:
        activity.log(c, "dee", "test.line", "t:1", password="never", note="ok")
    with db.connection() as c:
        row = c.execute("SELECT * FROM activity_log WHERE kind = 'test.line'").fetchone()
        assert row["detail"]["password"] == "[not logged]" and row["detail"]["note"] == "ok"
    for sql in ("UPDATE activity_log SET kind = 'x'", "DELETE FROM activity_log", "TRUNCATE activity_log"):
        with pytest.raises(psycopg.errors.RaiseException):
            with db.connection() as c:
                c.execute(sql)


def test_owner_only(client):
    assert client.get("/api/state").status_code == 401
    assert client.post("/api/login", json={"password": "wrong"}).status_code == 401
    assert client.post("/api/login", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/state").status_code == 200


def test_changes_need_the_switchboard_header(signed_in):
    assert signed_in.post("/api/switches/INTAKE", json={"on": True}).status_code == 403
    assert signed_in.post("/api/switches/INTAKE", json={"on": True}, headers=HDR).status_code == 200
    assert signed_in.get("/api/state").json()["switches"]["INTAKE"]["on"] is True


def test_switch_toggle_is_logged(signed_in, db):
    signed_in.post("/api/switches/VAULT", json={"on": True}, headers=HDR)
    signed_in.post("/api/switches/VAULT", json={"on": False}, headers=HDR)
    with db.connection() as c:
        kinds = [r["kind"] for r in c.execute("SELECT kind FROM activity_log WHERE subject = 'switch:VAULT' ORDER BY id")]
    assert kinds == ["switch.on", "switch.off"]


def test_page_served_with_security_headers(client):
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/static/index.html"
    page = client.get("/static/index.html")
    assert page.status_code == 200 and "app.js" in page.text
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-frame-options"] == "DENY"
    for asset in ("app.js", "demo.js", "app.css", "rooms/review.webp", "rooms/vault.webp", "fonts/DMSans.woff2",
                  "brand/brea-wordmark.webp"):
        assert client.get("/static/" + asset).status_code == 200, asset
