"""Brea knows everything (Dee, Dec 17), all behind BREA_SEES_ALL: Dee's real questions answered from real records;
"what Brea already knows" built by code and loaded every chat; the screen she has open; plain English for every
switch and Review room item; every message to Brea 3 explained; a signed read-only door for Brea 3 to ask for one
item. Read-only, never approves, support Brea gets none of it. No network: stand-ins only."""
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import (activity, alerts, approvals, brea, brea_explain, brea_knows, brea_sight, support_chat, switches)
from tests.conftest import make_cfg, turn_on
from tests.test_brea_sees_all import cfg_for, five_drafts, names, scripted

HDR = {"X-Switchboard": "1"}
B3KEY = "b3-to-factory-test-key-0123456789abcdef"
MAP = ("# EMPIRE MAP\n## Lanes\n### Factory\n- **Folder:** `Desktop\\BREA_FACTORY`.\n- **What it is:** Dee's build "
       "system: switches, rooms, the Review room.\n\n### Brea 3\n- **Folder:** `Desktop\\BREA3`.\n")
LOG = ("# DECISION LOG\n\n---\n\n## Cross-lane — 2026-12-16\n\n1. **THE BOSS STUDIO** is Dee's design site.\n"
       "2. **One bill per client** through Ask Brea.\n\n## Cross-lane — 2026-12-15\n\n- **New look** in every video.\n")
CATCHUP = ("# Master Chat catch-up\n## What's waiting on Dee\n1. Connect Buffer.\n2. The five checklist drafts.\n"
           "## Next prompts, in order\n1. Brea's new look in every video.\n")
NEXT = "# Factory\n## Next (in order)\n1. Buffer draft test with Dee.\n"
FILES = {"map": MAP, "decisions": LOG, "catchup": CATCHUP, "factory_next": NEXT}
PROGRESS = ("# Build progress\n## Stage 0\nnothing here\n\n" + "\n".join(f"filler line {i}" for i in range(40)) +
            "\n## Buffer upload fix (Dee, Dec 17)\n- [x] built · upload first, then post by id\n"
            "- [ ] specced · Proved by the draft test with Dee\n")


def ask(db, question, steps, **kw):
    caller, calls = scripted(*steps)
    with db.connection() as c:
        out = brea.chat(c, cfg_for(db), question, [], "dee", caller=caller, **kw)
    return out, calls


def test_every_switch_and_item_kind_has_plain_english(db, monkeypatch):
    assert set(brea_explain.SWITCHES) == set(switches.ALL)
    for k in ("BREA3_ALERT_URL", "FACTORY_TO_BREA3_SECRET", "BUFFER_ACCESS_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    with db.connection() as c:
        a2b = brea_explain.switch(c, "ALERTS_TO_BREA")
        monkeypatch.setenv("BREA3_ALERT_URL", "https://brea3.example/factory/v1/door")
        monkeypatch.setenv("FACTORY_TO_BREA3_SECRET", "x" * 40)
        ready = brea_explain.switch(c, "alerts_to_brea")
        turn_on(db, "ALERTS_TO_BREA")
        on_now = brea_explain.switch(c, "ALERTS_TO_BREA")
        nope = brea_explain.switch(c, "MAKE_COFFEE")
    assert "Sends the Factory's messages to your Brea 3" in a2b and "Not ready" in a2b and "door address" in a2b
    assert "safe to turn on" in ready and "ON now" in on_now and "no switch called MAKE_COFFEE" in nope
    assert "x" * 40 not in ready + on_now                                    # names only, never a value
    e = brea_explain.item({"subject_type": "checklist_drafts", "changes_code": False})
    assert e["approve"].startswith("They become those lanes' checklists") and "nothing changes" in e["not_now"]


def test_what_does_alerts_to_brea_do(db, monkeypatch):
    monkeypatch.delenv("BREA3_ALERT_URL", raising=False)
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL")
    out, calls = ask(db, "what does ALERTS_TO_BREA do?", [
        [("explain_switch", {"name": "ALERTS_TO_BREA"})],
        lambda seen: "It " + seen.split("ALERTS_TO_BREA: ")[1].split(". ")[0].lower() + ", Danny."])
    assert out["reply"].startswith("It sends the factory's messages to your brea 3")
    assert "explain_switch" in names(calls[0]["tools"])


def test_whats_waiting_on_me_and_why(db):
    item = five_drafts(db)
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL")
    out, _ = ask(db, "what's waiting on me and why?", [
        [("read_review_room", {"which": "waiting"})],
        lambda seen: seen.splitlines()[1].strip().replace("why it needs Danny: ", "Item " + str(item) + " needs you: ")])
    assert out["reply"] == f"Item {item} needs you: Only you can say a checklist is right: it decides what the status " \
                           "board counts."


def test_what_happened_overnight(db):
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL")
    with db.connection() as c:
        activity.log(c, "factory", "marketing.posted", "post:3")
        activity.log(c, "agent", "agent.connected", "agent")
        activity.log(c, "agent", "agent.connected", "agent")
    out, _ = ask(db, "what happened overnight?", [
        [("read_overnight", {"hours": 14})],
        lambda seen: "Overnight: " + seen.split("Activity, by kind (count, latest): ")[1].split(" (")[0]])
    assert out["reply"] == "Overnight: agent.connected x2"


def test_where_is_buffer_at(db, monkeypatch):
    for k in ("BUFFER_ACCESS_TOKEN", "BUFFER_ORGANIZATION_ID", "BUFFER_CHANNEL_ID"):
        monkeypatch.delenv(k, raising=False)
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL", "MARKETING")
    asked = []

    def read_file(lane, path):
        asked.append((lane, path))
        return PROGRESS
    out, calls = ask(db, "where is Buffer at?", [
        [("explain_switch", {"name": "MARKETING_BUFFER"}),
         ("read_file", {"lane": "BREA_FACTORY", "path": "switchboard/BUILD_PROGRESS.md", "find": "Buffer"})],
        lambda seen: ("Buffer: " + ("not connected yet" if "missing the Buffer key" in seen else "?") + "; "
                      + ("draft test still to do" if "Proved by the draft test" in seen else "?")
                      + ("" if "## Stage 0" in seen else " (only the Buffer part read)"))], read_file=read_file)
    assert out["reply"] == "Buffer: not connected yet; draft test still to do (only the Buffer part read)"
    assert asked == [("BREA_FACTORY", "switchboard/BUILD_PROGRESS.md")]


def test_what_brea_already_knows_is_small_built_by_code_and_loaded_every_chat(db):
    item = five_drafts(db)
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL", "STATUS_BOARD")
    from app import board
    with db.connection() as c:
        board.store(c, {"at": "2026-12-17T09:00:00", "lanes": [
            {"key": "factory", "name": "Factory", "bars": [{"file": "F.md", "proven": 2, "total": 9, "live_waiting": 4}],
             "waiting_on_dee": [{"line": "Dee clicks through the Buffer draft", "file": "F.md"}],
             "commits": [{"sha": "abc", "subject": "x", "at": "2026-12-17"}]}], "dates": []})
        text = brea_knows.build(c, FILES, ["EMPIRE_COMMAND/STATUS.md"])
        brea_knows.save(c, text, "test", sorted(FILES))
    assert len(text) <= brea_knows.MAX_CHARS
    for must in (f"#{item} 5 checklist drafts to review: Only you can say", "Factory: Dee's build system",
                 "2/9 proven, 4 live waiting", "Dee clicks through the Buffer draft", "1 commit(s)",
                 "THE BOSS STUDIO", "One bill per client", "Connect Buffer.", "Brea's new look in every video",
                 "Buffer draft test with Dee", "Couldn't read just now (so not included): EMPIRE_COMMAND/STATUS.md",
                 "Switches ON:", "ARCHITECT"):
        assert must in text, must
    _, calls = ask(db, "hi", [lambda seen: "Hey Danny."])
    first = calls[0]["system"][0]
    assert "WHAT YOU ALREADY KNOW" in first["text"] and first.get("cache_control")          # loaded, and cached


def test_rebuilt_when_due_and_never_while_off(db):
    with db.connection() as c:
        assert brea_knows.due(c) is None                                     # BREA_SEES_ALL off: never
    turn_on(db, "BREA_SEES_ALL")
    with db.connection() as c:
        assert brea_knows.due(c) == "first"
        brea_knows.save(c, "x", "test", [])
        assert brea_knows.due(c) is None
        later = datetime.now(timezone.utc) + timedelta(hours=7)
        assert brea_knows.due(c, later) in ("stale", "nightly")
        approvals.create(c, "approve", "brea_draft", None, "A new draft", "s", {}, created_by="brea")
        c.execute("UPDATE brea_knowledge SET built_at = now() - interval '10 minutes'")
        c.execute("UPDATE approvals SET created_at = now()")
        assert brea_knows.due(c) == "new Review room item"


def test_refresh_through_the_app_names_what_it_couldnt_read(db, signed_in):
    turn_on(db, "BREA_SEES_ALL")
    r = signed_in.post("/api/brea/knows/refresh", json={}, headers=HDR)
    assert r.status_code == 200 and r.json()["ok"], (r.status_code, r.text[:300])
    k = signed_in.get("/api/brea/knows", headers=HDR).json()["knows"]
    assert "Couldn't read just now" in k["text"] and "EMPIRE_COMMAND/EMPIRE_MAP.md" in k["text"]   # FILE_ROOM off
    signed_in.cookies.clear()
    assert signed_in.get("/api/brea/knows", headers=HDR).status_code in (401, 403)


def test_brea_knows_which_screen_and_panel_is_open(db):
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL", "MARKETING")
    _, calls = ask(db, "what's this?", [lambda seen: "That's the marketing wing, Danny."],
                   screen={"room": "marketing", "name": "Marketing wing", "panel": "Tuesday's post"})
    system = json.dumps(calls[0]["system"])
    assert "Danny has the Marketing wing screen open, with the panel 'Tuesday's post' showing" in system
    assert "No marketing posts yet." in system
    js = open("static/app.js", encoding="utf-8").read()
    assert "screen:BREA.ctx||breaCtx()" in js and 'id="askBreaBtn"' in open("static/index.html", encoding="utf-8").read()


def test_list_files_and_a_saved_design_description(db):
    turn_on(db, "BREA_SEES_ALL")
    seen_models = []

    def fake_model(key, system, messages, **kw):
        seen_models.append(messages[0]["content"][0]["source"]["media_type"])
        from types import SimpleNamespace
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="A black and gold home page.")],
                               usage=SimpleNamespace(input_tokens=900, output_tokens=40))
    io = {"list": lambda lane, path: [{"name": "specs", "dir": True}, {"name": "home-mockup.png"}],
          "bytes": lambda lane, path: b"\x89PNG fake picture", "caller": fake_model, "cfg": cfg_for(db)}
    with db.connection() as c:
        listing = brea_sight.run(c, "list_files", {"lane": "RENUVA_SITE"}, io)
        first = brea_sight.run(c, "describe_design", {"lane": "RENUVA_SITE", "path": "home-mockup.png"}, io)
        again = brea_sight.run(c, "describe_design", {"lane": "RENUVA_SITE", "path": "home-mockup.png"}, io)
        page = brea_sight.run(c, "describe_design", {"lane": "RENUVA_SITE", "path": "index.html"}, io)
    assert listing == "[folder] specs\nhome-mockup.png" and first == "A black and gold home page."
    assert again == "(saved description) A black and gold home page." and seen_models == ["image/png"]  # made once
    assert "isn't a picture" in page


def test_every_message_to_brea3_is_explained_only_while_on(db):
    turn_on(db, "ALERTS_TO_BREA")
    with db.connection() as c:
        approvals.create(c, "approve", "brea_draft", None, "Before", "s", {}, created_by="brea")
        alerts.emit(c, "fyi-1", "status.note", "fyi", "Before")
    turn_on(db, "BREA_SEES_ALL")
    with db.connection() as c:
        a = approvals.create(c, "approve", "checklist_drafts", None, "5 checklist drafts to review", "s", {},
                             created_by="factory")
        alerts.emit(c, "urg-1", "agent.down", "urgent", "The Aurora agent is offline")
        rows = {r["event_id"]: r["payload"] for r in c.execute("SELECT event_id, payload FROM outbox").fetchall()}
    assert "explain" not in rows["fyi-1"] and not any("explain" in p for k, p in rows.items() if "Before" in str(p))
    e = rows[f"fsb-approval-{a}"]["explain"]
    assert e["why"].startswith("Only you can say") and e["choices"].startswith("Approve: They become")
    assert "Not now: nothing changes" in e["choices"]
    assert rows["urg-1"]["explain"]["why"].startswith("Something is broken")


@pytest.fixture
def b3client(db, db_url):
    from app.main import create_app
    cfg = make_cfg(db_url, brea3_to_factory_secret=[B3KEY])
    with TestClient(create_app(cfg, db)) as c:
        yield c


def signed(client, body: dict, key=B3KEY):
    raw = json.dumps(body).encode()
    t = str(int(time.time()))
    sig = hmac.new(key.encode(), t.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return client.post("/brea/v1/item", content=raw, headers={"Content-Type": "application/json",
                                                              "Factory-Door-Signature": f"t={t},v1={sig}"})


def test_brea3_can_read_one_item_signed_and_read_only(db, b3client):
    item = five_drafts(db)
    assert signed(b3client, {"item": item}).status_code in (403, 409, 423)            # switches off: refused
    turn_on(db, "ALERTS_TO_BREA", "BREA_SEES_ALL")
    assert signed(b3client, {"item": item}, key="wrong-key-" * 4).status_code == 401
    r = signed(b3client, {"item": f"a{item}"})
    assert r.status_code == 200
    d = r.json()
    assert d["title"] == "5 checklist drafts to review" and d["explain"]["why"].startswith("Only you can say")
    assert "Should AVATAR reminders go by text or email?" in d["content"] and d["link"] == f"/r/a{item}"
    assert signed(b3client, {"item": 99999}).status_code == 404
    with db.connection() as c:
        assert c.execute("SELECT status FROM approvals WHERE id = %s", (item,)).fetchone()["status"] == "pending"


def test_still_read_only_and_never_for_support_brea(db):
    for t in brea_sight.TOOLS:
        assert not any(w in t["name"] for w in ("approve", "reject", "decide", "set_", "edit", "change", "write"))
    assert not names(support_chat.TOOLS) & brea_sight.NAMES
    assert "explain_switch" in brea_sight.NAMES and "read_overnight" in brea_sight.NAMES
