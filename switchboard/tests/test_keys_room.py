"""Keys and connections (Dee, Dec 19: outside keys go into the app, never Railway). Switch KEYS_ROOM, born OFF.
Paste once, sealed (AES-256-GCM), then only "connected"; a PIN for every change; 5 wrong = locked 15 minutes;
no value ever comes back out; the Buffer sender reads it; Brea can't reach it. No network."""
import base64
import json
import os

import pytest

from app import brea_sight, buffer, keys_room, switches
from tests.conftest import turn_on

HDR = {"X-Switchboard": "1"}
SECRET = "buf_live_" + "Q" * 40


@pytest.fixture
def master(monkeypatch):
    monkeypatch.setenv("KEYS_MASTER_KEY", base64.b64encode(os.urandom(32)).decode())
    for k in ("BUFFER_ACCESS_TOKEN", "BUFFER_ORGANIZATION_ID", "BUFFER_CHANNEL_ID"):
        monkeypatch.delenv(k, raising=False)


def test_born_off_and_off_means_nothing(db, signed_in, master):
    with db.connection() as c:
        assert switches.is_on(c, "KEYS_ROOM") is False
    assert signed_in.get("/api/keys", headers=HDR).json()["on"] is False
    assert signed_in.post("/api/keys/pin", json={"pin": "123456"}, headers=HDR).status_code == 409


def test_paste_once_then_only_connected_and_the_sender_reads_it(db, signed_in, master):
    turn_on(db, "KEYS_ROOM")
    assert signed_in.post("/api/keys/BUFFER_ACCESS_TOKEN", json={"value": SECRET, "pin": "123456"}, headers=HDR).status_code == 409
    assert signed_in.post("/api/keys/pin", json={"pin": "12"}, headers=HDR).status_code == 400
    assert signed_in.post("/api/keys/pin", json={"pin": "123456"}, headers=HDR).status_code == 200
    assert signed_in.post("/api/keys/pin", json={"pin": "999999"}, headers=HDR).status_code == 409      # set once
    r = signed_in.post("/api/keys/BUFFER_ACCESS_TOKEN", json={"value": SECRET, "pin": "123456"}, headers=HDR)
    assert r.status_code == 200 and SECRET not in r.text
    page = signed_in.get("/api/keys", headers=HDR)
    slot = [s for s in page.json()["slots"] if s["name"] == "BUFFER_ACCESS_TOKEN"][0]
    assert slot["connected"] is True and SECRET not in page.text and SECRET[-4:] not in page.text
    with db.connection() as c:
        stored = c.execute("SELECT sealed FROM app_keys WHERE name = 'BUFFER_ACCESS_TOKEN'").fetchone()["sealed"]
        assert SECRET not in stored and SECRET not in base64.b64decode(stored).decode("latin-1")
        assert buffer.keys(c)["token"] == SECRET                              # the sender gets it
        everything = json.dumps([dict(r) for r in c.execute("SELECT * FROM activity_log").fetchall()], default=str)
        everything += json.dumps([dict(r) for r in c.execute("SELECT * FROM keys_log").fetchall()], default=str)
    assert SECRET not in everything


def test_a_seal_only_opens_for_its_own_slot_and_key(db, master, monkeypatch):
    s = keys_room.seal("BUFFER_ACCESS_TOKEN", SECRET)
    assert keys_room._open("BUFFER_ACCESS_TOKEN", s) == SECRET
    assert keys_room._open("BUFFER_CHANNEL_ID", s) is None                   # moved to another slot: refused
    monkeypatch.setenv("KEYS_MASTER_KEY", base64.b64encode(os.urandom(32)).decode())
    assert keys_room._open("BUFFER_ACCESS_TOKEN", s) is None                 # another lock key: refused


def test_wrong_pins_lock_changes_for_15_minutes(db, signed_in, master):
    turn_on(db, "KEYS_ROOM")
    signed_in.post("/api/keys/pin", json={"pin": "123456"}, headers=HDR)
    for _ in range(keys_room.MAX_WRONG):
        assert signed_in.post("/api/keys/BUFFER_ACCESS_TOKEN", json={"value": SECRET, "pin": "000000"}, headers=HDR).status_code == 403
    locked = signed_in.post("/api/keys/BUFFER_ACCESS_TOKEN", json={"value": SECRET, "pin": "123456"}, headers=HDR)
    assert locked.status_code == 423 and "15 minutes" in locked.json()["message"]
    assert signed_in.get("/api/keys", headers=HDR).json()["locked"] is True
    with db.connection() as c:
        assert not c.execute("SELECT 1 FROM app_keys").fetchone()


def test_remove_needs_the_pin_and_secrets_never_come_from_setup_tools(db, signed_in, master):
    turn_on(db, "KEYS_ROOM")
    signed_in.post("/api/keys/pin", json={"pin": "123456"}, headers=HDR)
    signed_in.post("/api/keys/BUFFER_ACCESS_TOKEN", json={"value": SECRET, "pin": "123456"}, headers=HDR)
    assert signed_in.post("/api/keys/BUFFER_ACCESS_TOKEN/remove", json={"pin": "111111"}, headers=HDR).status_code == 403
    assert signed_in.post("/api/keys/BUFFER_ACCESS_TOKEN/remove", json={"pin": "123456"}, headers=HDR).status_code == 200
    with db.connection() as c:
        assert buffer.keys(c)["token"] == ""
        with pytest.raises(keys_room.KeysError):
            keys_room.put_by_setup(c, "BUFFER_ACCESS_TOKEN", "x")            # a tool can't save a secret
        keys_room.put_by_setup(c, "BUFFER_CHANNEL_ID", "chan-9")              # ids, yes
        assert buffer.keys(c)["channel"] == "chan-9"
    assert signed_in.post("/api/keys/NOT_A_SLOT", json={"value": "x", "pin": "123456"}, headers=HDR).status_code == 404


def test_old_railway_names_still_work_and_brea_cant_reach_keys(db, master, monkeypatch):
    monkeypatch.setenv("BUFFER_ACCESS_TOKEN", "from-railway")
    with db.connection() as c:
        assert buffer.keys(c)["token"] == "from-railway"
        st = keys_room.status(c)
    assert [s for s in st["slots"] if s["name"] == "BUFFER_ACCESS_TOKEN"][0]["on_railway_for_now"] is True
    assert not any("key" in t["name"] for t in brea_sight.TOOLS)
    src = open(brea_sight.__file__, encoding="utf-8").read() + open(os.path.join(os.path.dirname(brea_sight.__file__), "brea.py"), encoding="utf-8").read()
    assert "app_keys" not in src and "keys_room" not in src
