import json
import time

from app import signing
from tests.conftest import HDR, turn_on


def post(client, ev, source="boss_hq", key="boss-test", t=None):
    body = json.dumps(ev).encode()
    t = t or int(time.time())
    return client.post("/intake/v1/events", content=body,
                       headers={"Factory-Source": source, "Factory-Event-Id": ev.get("id", ""),
                                "Factory-Signature": signing.header(t, body, key), "Content-Type": "application/json"})


LEAD = {"id": "ev-1", "type": "lead.created", "lead": {"ref": "rid-7", "business": "The BOSS", "kind": "contact",
                                                         "name": "Sample Person", "email": "sample@example.test"}}


def count(db, table):
    with db.connection() as c:
        return c.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"]


def test_switch_off_stores_nothing(client, db):
    r = post(client, LEAD)
    assert r.status_code == 409 and r.json()["message"] == "Switch off"
    assert count(db, "leads") == 0 and count(db, "seen_events") == 0


def test_signed_lead_lands_on_the_dock_once(client, db, signed_in):
    turn_on(db, "INTAKE")
    assert post(client, LEAD).json()["ok"] is True
    again = post(client, LEAD).json()
    assert again["duplicate"] is True
    assert count(db, "leads") == 1
    board = signed_in.get("/api/leads").json()
    assert board[0]["stage"] == "new" and board[0]["history"][0]["stage"] == "new"


def test_bad_or_old_signature_refused(client, db):
    turn_on(db, "INTAKE")
    assert post(client, LEAD, key="wrong").status_code == 401
    assert post(client, LEAD, t=int(time.time()) - 900).status_code == 401
    assert post(client, LEAD, source="brea_hq", key="boss-test").status_code == 401      # each source its own secret
    assert post(client, LEAD, source="nobody").status_code == 400
    assert count(db, "leads") == 0


def test_stage_moves_keep_full_history(client, db, signed_in):
    turn_on(db, "INTAKE")
    lead_id = post(client, LEAD).json()["lead_id"]
    post(client, {"id": "ev-2", "type": "lead.stage", "lead": {"ref": "rid-7", "stage": "replied"}})
    signed_in.post(f"/api/leads/{lead_id}/stage", json={"stage": "onboarding"}, headers=HDR)
    signed_in.post(f"/api/leads/{lead_id}/stage", json={"stage": "live"}, headers=HDR)
    lead = signed_in.get("/api/leads").json()[0]
    assert lead["stage"] == "live"
    assert [h["stage"] for h in lead["history"]] == ["new", "replied", "onboarding", "live"]


def test_email_is_masked_in_the_activity_log(client, db):
    turn_on(db, "INTAKE")
    post(client, LEAD)
    with db.connection() as c:
        row = c.execute("SELECT detail FROM activity_log WHERE kind = 'lead.arrived'").fetchone()
    assert row["detail"]["email"] == "s***@example.test"
