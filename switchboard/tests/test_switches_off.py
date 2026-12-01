"""With every switch OFF, every gated feature answers "Switch off" and stores nothing."""
import pytest

from tests.conftest import HDR, envelope

GATED = [
    ("get", "/api/leads", None),
    ("post", "/api/leads/1/stage", {"stage": "live"}),
    ("get", "/api/support/businesses", None),
    ("get", "/api/support/cases?business=x", None),
    ("post", "/api/support/cases", {"business": "b", "platform": "p", "reporter": "r", "title": "t"}),
    ("get", "/api/benches", None),
    ("post", "/api/jobs", {"lane": "FACTORY_SCRAP", "prompt": "x", "expected_artifact": "a.txt"}),
    ("post", "/api/jobs/1/changes", {"text": "x"}),
    ("post", "/api/jobs/1/control", {"action": "stop"}),
    ("post", "/api/jobs/1/review", {"decision": "approve"}),
    ("post", "/api/architect/plan", {"spec": "x"}),
    ("get", "/api/files?root=FACTORY_SCRAP", None),
    ("get", "/api/files/get?root=FACTORY_SCRAP&path=a.txt", None),
    ("post", "/api/launchers/run", {"file": "restart_brea3.bat"}),
    ("get", "/api/vault", None),
    ("post", "/api/vault", {"envelope": envelope()}),
]

TABLES = ("leads", "cases", "jobs", "launcher_runs", "vault_items", "approvals", "outbox", "seen_events")


@pytest.mark.parametrize("method,url,body", GATED)
def test_switch_off_blocks(signed_in, db, method, url, body):
    r = getattr(signed_in, method)(url, **({"json": body, "headers": HDR} if body is not None else {}))
    assert r.status_code == 409, (url, r.status_code, r.text)
    assert r.json()["message"] == "Switch off"
    with db.connection() as c:
        for t in TABLES:
            assert c.execute(f"SELECT count(*) AS n FROM {t}").fetchone()["n"] == 0, t


def test_intake_door_off(client):
    r = client.post("/intake/v1/events", content=b"{}", headers={"Factory-Source": "boss_hq"})
    assert r.status_code == 409


def test_marketing_and_night_report_off(signed_in):
    assert signed_in.get("/api/marketing").json() == {"on": False, "reserved": ["post_queue", "approvals", "results"],
                                                      "items": []}
    n = signed_in.get("/api/night").json()
    assert n["backup_on"] is False and n["cleanup_on"] is False and n["cleanup_report"] is None
