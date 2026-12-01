"""The agent's outbound link: key checked by SHA-256 only, one agent at a time, status -> online, jobs dispatched."""
import hashlib

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import create_app
from tests.conftest import HDR, PASSWORD, make_cfg, turn_on

KEY = "agent-test-key-not-real"


@pytest.fixture
def app_with_agent(db, db_url):
    cfg = make_cfg(db_url, agent_key_sha256=hashlib.sha256(KEY.encode()).hexdigest())
    return create_app(cfg, db)


def test_no_hash_refuses_every_agent(client):
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect("/agent", headers={"Authorization": "Bearer " + KEY}) as ws:
            ws.receive_text()
    assert e.value.code == 4401


def test_wrong_key_refused(app_with_agent):
    with TestClient(app_with_agent) as c:
        with pytest.raises(WebSocketDisconnect) as e:
            with c.websocket_connect("/agent", headers={"Authorization": "Bearer nope"}) as ws:
                ws.receive_text()
    assert e.value.code == 4401


def test_agent_online_gets_switches_and_bench_jobs(app_with_agent, db):
    turn_on(db, "BENCHES")
    with TestClient(app_with_agent) as c:
        assert c.post("/api/login", json={"password": PASSWORD}).status_code == 200
        c.post("/api/jobs", json={"lane": "FACTORY_SCRAP", "prompt": "write a.txt", "expected_artifact": "a.txt"},
               headers=HDR)
        with c.websocket_connect("/agent", headers={"Authorization": "Bearer " + KEY}) as ws:
            ws.send_json({"t": "hello", "v": 1, "agent": "aurora", "version": "test"})
            assert ws.receive_json()["t"] == "switches"
            ws.send_json({"t": "status", "data": {"ram": {"used_pct": 40}}})
            frames = [ws.receive_json(), ws.receive_json()]
            start = next(f for f in frames if f["t"] == "bench_start")
            assert start["lane"] == "FACTORY_SCRAP" and "EXPECTED_ARTIFACT: a.txt" in start["prompt"]
            assert c.get("/api/state").json()["agent_online"] is True
            ws.send_json({"t": "bench", "job_id": start["job_id"], "kind": "finished", "exit_code": 0,
                          "artifact_exists": False, "started_epoch": 0})
            ws.send_json({"t": "status", "data": {}})
            ws.receive_json()
        board = c.get("/api/benches").json()
        assert board["review"][0]["status"] == "unverified"
