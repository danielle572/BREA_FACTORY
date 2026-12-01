import json
import time

import httpx
import pytest

from app import alerts, approvals, signing
from app.db import Database
from tests.conftest import HDR, make_cfg, turn_on


def new(db, kind="approve", changes_code=False, title="Send a welcome email"):
    with db.connection() as c:
        return approvals.create(c, kind, "test", 1, title, "Plain English summary.", {"x": 1}, changes_code, "factory")


def test_approvals_survive_a_restart(db_url):
    first = Database(db_url)
    first.open()
    aid = new(first)
    first.close()                                          # the "restart"
    second = Database(db_url)
    second.open()
    try:
        with second.connection() as c:
            assert [a["id"] for a in approvals.pending(c)] == [aid]
            row = approvals.decide(c, aid, "approve", "screen", "dee")
        assert row["status"] == "approved" and row["channel"] == "screen"
    finally:
        second.close()


def test_critical_needs_a_20_character_note(db):
    aid = new(db, kind="critical")
    with pytest.raises(approvals.Refused, match="20 characters"):
        with db.connection() as c:
            approvals.decide(c, aid, "approve", "screen", "dee", note="too short")
    with db.connection() as c:
        row = approvals.decide(c, aid, "approve", "screen", "dee", note="I checked the copy and it is right.")
    assert row["status"] == "approved"


def test_reject_and_no_second_decision(db):
    aid = new(db)
    with db.connection() as c:
        assert approvals.decide(c, aid, "reject", "screen", "dee")["status"] == "rejected"
    with pytest.raises(approvals.Refused) as e:
        with db.connection() as c:
            approvals.decide(c, aid, "approve", "screen", "dee")
    assert e.value.code == 409


def test_unknown_kind_is_held_not_run(db):
    with db.connection() as c:
        aid = approvals.create(c, "auto", "test", 1, "t", "s")
        assert approvals.get(c, aid)["kind"] == "approve" and approvals.get(c, aid)["status"] == "pending"


def test_voice_needs_exact_readback_and_words(db):
    aid = new(db)
    with db.connection() as c:
        rb = approvals.get(c, aid)["readback"]
    for kw in ({"readback": "something else", "confirmation_text": "yes"}, {"readback": rb, "confirmation_text": ""}):
        with pytest.raises(approvals.Refused):
            with db.connection() as c:
                approvals.decide(c, aid, "approve", "voice", "brea3", **kw)
    with db.connection() as c:
        row = approvals.decide(c, aid, "approve", "voice", "brea3", readback=rb, confirmation_text="Yes, send it.")
    assert row["status"] == "approved" and row["channel"] == "voice" and row["confirmation_text"] == "Yes, send it."


def test_code_change_needs_a_tap_after_voice(db):
    aid = new(db, changes_code=True)
    with db.connection() as c:
        rb = approvals.get(c, aid)["readback"]
        row = approvals.decide(c, aid, "approve", "voice", "brea3", readback=rb, confirmation_text="Yes")
    assert row["status"] == "waiting_tap"
    with db.connection() as c:
        row = approvals.decide(c, aid, "approve", "screen", "dee")
    assert row["status"] == "approved" and row["channel"] == "voice" and row["screen_tapped"]
    assert row["confirmation_text"] == "Yes"


def test_hard_rule_rechecked_before_release(db):
    aid = new(db, title="copy the .env file over")
    with pytest.raises(approvals.Refused) as e:
        with db.connection() as c:
            approvals.decide(c, aid, "approve", "screen", "dee")
    assert e.value.code == 403


def test_alerts_only_with_switch_on_and_signed(db):
    new(db)
    with db.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM outbox").fetchone()["n"] == 0
    turn_on(db, "ALERTS_TO_BREA")
    aid = new(db)
    seen = []

    def handler(request: httpx.Request):
        signing.check(request.headers["Factory-Door-Signature"], request.content, ["f2b-test"])
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True})

    cfg = make_cfg(db.url, brea3_alert_url="https://brea3.example.test/api/inbound/factory/v1/events")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert alerts.send_pending(db, cfg, client) == 1
    assert seen[0]["approval_id"] == aid and seen[0]["summary"] and seen[0]["readback"].startswith(f"Approval {aid}")
    with db.connection() as c:
        assert c.execute("SELECT status FROM outbox").fetchone()["status"] == "sent"


def test_brea3_decision_door(client, db):
    aid = new(db)
    with db.connection() as c:
        rb = approvals.get(c, aid)["readback"]
    ev = {"id": "d-1", "approval_id": aid, "decision": "approve", "channel": "voice", "readback": rb,
          "confirmation_text": "Yes please"}
    body = json.dumps(ev).encode()
    hdr = lambda key: {"Factory-Door-Signature": signing.header(int(time.time()), body, key)}
    assert client.post("/brea/v1/decisions", content=body, headers=hdr("b2f-test")).status_code == 409   # switch off
    turn_on(db, "ALERTS_TO_BREA")
    assert client.post("/brea/v1/decisions", content=body, headers=hdr("wrong")).status_code == 401
    r = client.post("/brea/v1/decisions", content=body, headers=hdr("b2f-test"))
    assert r.json()["status"] == "approved"
    assert client.post("/brea/v1/decisions", content=body, headers=hdr("b2f-test")).json()["duplicate"] is True


def test_screen_decision_route(signed_in, db):
    aid = new(db)
    r = signed_in.post(f"/api/approvals/{aid}/decide", json={"decision": "approve"}, headers=HDR)
    assert r.json()["status"] == "approved"
