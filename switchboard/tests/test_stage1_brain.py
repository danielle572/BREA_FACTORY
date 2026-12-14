"""Stage 1 (Dee, Dec 13): Brea's brain (Sonnet everyday, Opus on request), her read-only tools and one write tool,
the $40 cap with $10 held for support, the two personas, the free idea pad, one Review room inbox with item links,
signed lane doors in and answers back, and voice (Deepgram Flux in, Fish out). No network: fakes only."""
import asyncio
import json
import time
from types import SimpleNamespace

import httpx
import pytest

from app import architect, brea, doors, inbox, signing, switches, voice
from tests.conftest import HDR, make_cfg, turn_on

NEW = ("BREA_VOICE", "STATUS_BOARD", "DOOR_BREA3", "DOOR_BOSS_REBUILD", "DOOR_BREA_EXECUTIVE")


def resp(text="", tools=(), stop=None, n_in=1000, n_out=100):
    content = [SimpleNamespace(type="text", text=text)] if text else []
    content += [SimpleNamespace(type="tool_use", id=f"t{i}", name=n, input=a) for i, (n, a) in enumerate(tools)]
    return SimpleNamespace(stop_reason=stop or ("tool_use" if tools else "end_turn"), content=content,
                           usage=SimpleNamespace(input_tokens=n_in, output_tokens=n_out, cache_read_input_tokens=0,
                                                 cache_creation_input_tokens=0))


def script(*replies):
    calls = []

    def caller(key, system, messages, **kw):
        calls.append({"system": system, "messages": messages, **kw})
        return replies[min(len(calls) - 1, len(replies) - 1)]
    return caller, calls


def test_new_switches_are_born_off(db):
    with db.connection() as c:
        states = switches.all_states(c)
    for k in NEW:
        assert k in switches.ALL and states[k]["on"] is False


def test_sonnet_everyday_opus_only_when_asked_and_she_says_so(db, cfg):
    turn_on(db, "ARCHITECT")
    caller, calls = script(resp("Here's the real answer."))
    with db.connection() as c:
        a = brea.chat(c, cfg, "where are we on the BOSS?", [], "dee", caller=caller)
        b = brea.chat(c, cfg, "ok, think it through properly: should we move launch?", [], "dee", caller=caller)
        d = brea.chat(c, cfg, "and the price?", [], "dee", caller=caller, deep=True)
        e = brea.chat(c, cfg, "back to normal now", [], "dee", caller=caller, deep=True)
    assert a["model"] == "claude-sonnet-5-5" and not a["deep"] and not a["reply"].startswith("Switching")
    assert b["model"] == "claude-opus-5-5" and b["deep"] and b["reply"].startswith("Switching to Opus")
    assert d["model"] == "claude-opus-5-5" and not d["reply"].startswith("Switching")       # stays until she says
    assert e["model"] == "claude-sonnet-5-5" and e["reply"].startswith("Back to everyday")
    assert [x["model"] for x in calls] == ["claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5-5", "claude-sonnet-5-5"]
    assert calls[0]["system"][0]["cache_control"] == {"type": "ephemeral"}                  # persona is cached


def test_her_only_write_tool_is_the_review_room(db, cfg):
    turn_on(db, "ARCHITECT")
    asked = []
    caller, calls = script(
        resp(tools=[("read_activity", {"limit": 5}), ("read_file", {"lane": "EMPIRE_COMMAND", "path": "STATUS.md"}),
                    ("read_file", {"lane": "BREA3", "path": ".env"})]),
        resp(tools=[("send_to_review_room", {"title": "Post idea", "summary": "A draft post", "draft": "Hello"})]),
        resp("Done looking. It's in the Review room for your tap, Danny."))
    with db.connection() as c:
        out = brea.chat(c, cfg, "draft me a post", [], "dee", caller=caller,
                        read_file=lambda lane, path: asked.append((lane, path)) or "the file text")
        item = c.execute("SELECT * FROM approvals WHERE subject_type = 'brea_draft'").fetchone()
        logged = str(c.execute("SELECT kind, detail FROM activity_log").fetchall())
    assert out["review_items"] == [item["id"]] and item["status"] == "pending" and item["created_by"] == "brea"
    assert item["details"] == {"draft": "Hello"} and not item["changes_code"]
    assert asked == [("EMPIRE_COMMAND", "STATUS.md")]                       # the .env ask never reached the file room
    results = calls[1]["messages"][-1]["content"]
    assert "Refused" in results[2]["content"] and results[1]["content"] == "the file text"
    assert {t["name"] for t in brea.TOOLS} == {"read_activity", "read_file", "search_ideas", "send_to_review_room"}
    assert "draft me a post" not in logged and "Hello" not in logged


def test_cap_stops_talk_at_cap_less_reserve_and_warns_once(db, cfg):
    turn_on(db, "ARCHITECT")
    caller, calls = script(resp("Sure."))
    with db.connection() as c:
        assert architect.talk_limit_usd(c) == 30
        architect.add_spend(c, 24.5, "talk")                               # past 80% of the $30 she can use
        first = brea.chat(c, cfg, "hi", [], "dee", caller=caller)
        second = brea.chat(c, cfg, "hi again", [], "dee", caller=caller)
        architect.add_spend(c, 6, "talk")                                  # now past $30
        capped = brea.chat(c, cfg, "one more", [], "dee", caller=lambda *a, **k: pytest.fail("must not call"))
        assert architect.by_kind(c)["talk"] > 30
    assert "Heads up" in first["reply"] and "Heads up" not in second["reply"]
    assert capped["capped"] and "cap" in capped["reply"] and "$10" in capped["reply"] and "idea pad" in capped["reply"]


def test_cost_counts_cache_reads_and_writes_per_model():
    r = SimpleNamespace(usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=0, cache_read_input_tokens=1_000_000,
                                              cache_creation_input_tokens=1_000_000))
    assert architect.model_cost(r, "claude-sonnet-5-5") == pytest.approx(2 + 0.10 + 2.50)
    assert architect.model_cost(r, "claude-opus-5-5") == pytest.approx(4 + 0.20 + 5)


def test_two_personas_never_mix():
    dee, support = brea.persona(), brea.support_persona()
    assert "Danny" in dee and "bullshit" in dee and "Review room" in dee and "reporting center" in dee
    assert "Approval desk" not in dee and "Clean language here" not in dee
    assert "Danny" not in support and "Danielle" not in support and "Dee" not in support
    assert "No swearing" in support and "owner's own name" in support
    assert not set(dee.splitlines()) & {l for l in support.splitlines() if len(l) > 30}


def test_idea_pad_is_free_instant_searchable_and_never_logs_words(db, signed_in):
    assert signed_in.post("/api/ideas", json={"text": "x"}, headers=HDR).status_code == 409      # STATUS_BOARD off
    turn_on(db, "STATUS_BOARD")
    for t in ("Brea reads bedtime stories", "Second idea about pricing", "Pricing page in CAD and USD"):
        assert signed_in.post("/api/ideas", json={"text": t, "source": "dictated"}, headers=HDR).status_code == 200
    all_ = signed_in.get("/api/ideas").json()
    assert [i["text"] for i in all_][0] == "Pricing page in CAD and USD" and all_[0]["source"] == "dictated"
    assert len(signed_in.get("/api/ideas?q=pricing").json()) == 2
    assert signed_in.post("/api/ideas", json={"text": "my api_key is abc"}, headers=HDR).status_code == 403
    assert signed_in.post(f"/api/ideas/{all_[0]['id']}/handed", headers=HDR).json()["handed_at"]
    with db.connection() as c:
        logged = str(c.execute("SELECT detail FROM activity_log").fetchall())
        assert c.execute("SELECT count(*) AS n FROM architect_spend").fetchone()["n"] == 0      # no AI, $0
    assert "bedtime" not in logged and "Pricing" not in logged


def test_one_review_inbox_and_links_to_one_item(db, signed_in):
    from app import approvals
    assert signed_in.get("/api/review").status_code == 409                              # REVIEW off
    with db.connection() as c:
        aid = approvals.create(c, "approve", "launcher", 1, "Run Start Brea", "Start the avatar", changes_code=False)
    turn_on(db, "REVIEW")
    d = signed_in.get("/api/review").json()
    assert [(i["kind"], i["id"], i["link"]) for i in d["items"]] == [("approval", aid, f"/r/a{aid}")]
    r = signed_in.get(f"/r/a{aid}", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == f"/static/index.html#review/a{aid}"
    assert signed_in.get("/r/x1", follow_redirects=False).status_code == 404
    assert signed_in.get("/api/state").json()["review_waiting"] == 1


def door_cfg(url, **over):
    return make_cfg(url, door_secrets={"BOSS_REBUILD": ["boss-door-test"]},
                    door_answer_urls={"BOSS_REBUILD": "https://boss.example.invalid/factory/answers"}, **over)


def post_door(client, lane, ev, key="boss-door-test", sign=True):
    body = json.dumps(ev).encode()
    h = {"Content-Type": "application/json"}
    if sign:
        h["Factory-Door-Signature"] = signing.header(str(int(time.time())), body, key)
    return client.post(f"/doors/v1/{lane}/items", content=body, headers=h)


def test_signed_door_in_allow_list_and_signed_answer_back(db, db_url):
    from fastapi.testclient import TestClient
    from app import approvals
    from app.main import create_app
    cfg = door_cfg(db_url)
    ev = {"id": "boss-42", "type": "code_change", "title": "Fix the calendar", "summary": "Two-line fix"}
    with TestClient(create_app(cfg, db)) as client:
        assert post_door(client, "BOSS_REBUILD", ev).status_code == 409                  # door switch off
        turn_on(db, "DOOR_BOSS_REBUILD")
        assert post_door(client, "BOSS_REBUILD", ev, sign=False).status_code == 401
        assert post_door(client, "BOSS_REBUILD", ev, key="wrong").status_code == 401
        assert post_door(client, "BOSS_REBUILD", {**ev, "type": "deploy"}).status_code == 403   # not on its list
        assert post_door(client, "NOPE", ev).status_code == 404
        first = post_door(client, "BOSS_REBUILD", ev).json()
        again = post_door(client, "BOSS_REBUILD", ev).json()
    assert again["duplicate"] and again["review_item"] == first["review_item"]
    aid = first["review_item"]
    with db.connection() as c:
        row = approvals.get(c, aid)
        assert row["from_lane"] == "BOSS_REBUILD" and row["changes_code"] and row["title"] == "The BOSS: Fix the calendar"
        approvals.decide(c, aid, "approve", "voice", "brea3", confirmation_text="yes",
                         readback=row["readback"])                                       # code: a voice yes waits
        assert approvals.get(c, aid)["status"] == "waiting_tap"
        assert not c.execute("SELECT 1 FROM door_outbox").fetchone()
        approvals.decide(c, aid, "approve", "screen", "dee")
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200 if len(seen) > 1 else 503)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert doors.send_pending(db, cfg, client) == 0                                     # 503: retried later
    with db.connection() as c:
        c.execute("UPDATE door_outbox SET next_try_at = now()")
    assert doors.send_pending(db, cfg, client) == 1
    body = seen[-1].content
    signing.check(seen[-1].headers["factory-door-signature"], body, ["boss-door-test"])
    assert json.loads(body)["item_id"] == "boss-42" and json.loads(body)["decision"] == "approved"
    assert str(seen[-1].url) == "https://boss.example.invalid/factory/answers"


def test_answers_wait_while_a_door_is_off_or_not_set_up(db, db_url):
    from app import approvals
    with db.connection() as c:
        aid = approvals.create(c, "approve", "lane_item", None, "Brea 3: a note", "x", created_by="brea3")
        c.execute("UPDATE approvals SET from_lane = 'BREA3', lane_item_id = 'n1' WHERE id = %s", (aid,))
        approvals.decide(c, aid, "reject", "screen", "dee")
    never = httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("must not send")))
    assert doors.send_pending(db, make_cfg(db_url), never) == 0                         # DOOR_BREA3 off
    turn_on(db, "DOOR_BREA3")
    assert doors.send_pending(db, make_cfg(db_url), never) == 0                         # no address / secret yet
    with db.connection() as c:
        row = c.execute("SELECT status, last_error FROM door_outbox").fetchone()
    assert row["status"] == "held" and "DOOR_ANSWER_URL_BREA3" in row["last_error"]


def test_voice_speaks_only_with_both_switches_and_counts_the_cost(db, monkeypatch):
    monkeypatch.setenv("FISH_API_KEY", "fish-test")
    monkeypatch.setenv("FISH_REFERENCE_ID", "voice-test")
    got = []

    def fish(request):
        got.append(json.loads(request.content))
        assert request.headers["authorization"] == "Bearer fish-test" and request.headers["model"] == "s2.1-pro"
        return httpx.Response(200, content=b"ID3mp3")
    t = httpx.MockTransport(fish)
    with db.connection() as c:
        with pytest.raises(voice.VoiceError) as e:
            voice.speak(c, "Hi Danny.", t)
        assert e.value.kind == "voice_off"
    turn_on(db, "BREA_VOICE")
    with db.connection() as c:
        with pytest.raises(voice.VoiceError) as e:
            voice.speak(c, "Hi Danny.", t)
        assert e.value.kind == "brain_off"
    turn_on(db, "ARCHITECT")
    with db.connection() as c:
        assert voice.speak(c, "Hi Danny.", t) == b"ID3mp3"
        assert architect.by_kind(c)["voice"] == pytest.approx(round(9 * 15 / 1e6, 4))
        logged = str(c.execute("SELECT detail FROM activity_log WHERE kind = 'brea.spoke'").fetchall())
    assert got[0]["reference_id"] == "voice-test" and got[0]["format"] == "mp3" and "Hi Danny" not in logged


class FakeDeepgram:
    def __init__(self):
        self.sent, self.q = [], asyncio.Queue()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def send(self, data):
        self.sent.append(data)
        if isinstance(data, bytes):
            await self.q.put(json.dumps({"type": "TurnInfo", "event": "Update", "transcript": "where are"}))
        elif json.loads(data).get("type") == "ForceEndTurn":
            await self.q.put(json.dumps({"type": "TurnInfo", "event": "EndOfTurn", "transcript": "where are we"}))

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self.q.get()


def test_push_to_talk_relays_words_and_needs_owner_and_same_origin(db, signed_in, monkeypatch):
    monkeypatch.setenv("DEEPGRAM_API_KEY", "dg-test")
    fake = FakeDeepgram()
    signed_in.app.state.voice_connector = lambda key: (lambda: fake)
    same = {"origin": "http://testserver"}
    with signed_in.websocket_connect("/api/brea/listen", headers=same) as ws:       # switches off: told plainly
        assert ws.receive_json()["kind"] == "voice_off"
    turn_on(db, "BREA_VOICE", "ARCHITECT")
    with signed_in.websocket_connect("/api/brea/listen", headers=same) as ws:
        assert ws.receive_json() == {"type": "ready"}
        ws.send_bytes(b"\x00\x01" * 16000)                                        # half a second of sound
        assert ws.receive_json() == {"type": "heard", "transcript": "where are"}
        ws.send_text(json.dumps({"type": "finish"}))
        assert ws.receive_json() == {"type": "final", "transcript": "where are we"}
    with db.connection() as c:
        assert architect.by_kind(c)["listen"] > 0
        logged = str(c.execute("SELECT detail FROM activity_log WHERE kind = 'brea.listened'").fetchall())
    assert "where are" not in logged
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with signed_in.websocket_connect("/api/brea/listen", headers={"origin": "https://evil.example"}) as ws:
            ws.receive_json()
