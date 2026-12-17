"""Brea sees what Dee sees (Dee, Dec 17): switch BREA_SEES_ALL (born OFF). Dee's Brea READS the Review room (full
content), status board, calendar, switches and marketing queue; she never approves or changes anything; when she
can't see something she says so and it goes on Brea's gaps; the customer support Brea gets none of it.
No network: stand-in model only."""
import json
from types import SimpleNamespace

import pytest

from app import approvals, brea, brea_sight, checklist_review, support_chat, switches
from tests.conftest import make_cfg, turn_on
from tests.test_overnight_c_checklists import FIVE

HDR = {"X-Requested-With": "switchboard"}


def draft_text(lane, extra=""):
    return (f"# {lane} — checklist DRAFT\n\n## Built\n- [x] **built** · {lane} booking page\n"
            f"- [x] **proven live** · {lane} sign-in\n- [ ] **specced** · {lane} reminders\n{extra}"
            f"\n## Questions for Dee\n1. Should {lane} reminders go by text or email?\n\n## Sources\n- the map\n")


def five_drafts(db, extra=""):
    turn_on(db, "REVIEW")
    with db.connection() as c:
        kept = checklist_review.receive(c, {"files": [
            {"name": n, "text": draft_text(n.replace("_CHECKLIST_DRAFT.md", ""), extra)} for n in FIVE]})
    return kept["item"]


def scripted(*steps):
    """A stand-in model: each step is a list of (tool, args) to call, or a function(tool_results_text) -> reply."""
    calls = []

    def caller(key, system, messages, **kw):
        calls.append({"system": system, "messages": messages, **kw})
        step = steps[min(len(calls) - 1, len(steps) - 1)]
        if callable(step):
            seen = "\n".join(b["content"] for m in messages if m["role"] == "user" and isinstance(m["content"], list)
                             for b in m["content"] if b.get("type") == "tool_result")
            return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=step(seen))],
                                   usage=SimpleNamespace(input_tokens=800, output_tokens=80))
        return SimpleNamespace(stop_reason="tool_use", usage=SimpleNamespace(input_tokens=800, output_tokens=40),
                               content=[SimpleNamespace(type="tool_use", id=f"t{len(calls)}{i}", name=n, input=a)
                                        for i, (n, a) in enumerate(step)])
    return caller, calls


def cfg_for(db):
    return make_cfg(db.url, anthropic_api_key="")


def names(tools):
    return {t["name"] for t in tools or []}


def test_born_off_and_off_means_no_new_tools(db):
    with db.connection() as c:
        assert "BREA_SEES_ALL" in switches.ALL and switches.is_on(c, "BREA_SEES_ALL") is False
        assert brea_sight.tools(c) == [] and "CAN'T SEE" in brea_sight.run(c, "read_switches", {})
    turn_on(db, "ARCHITECT")
    five_drafts(db)
    caller, calls = scripted(lambda seen: "I can only see the activity log line, Danny.")
    with db.connection() as c:
        brea.chat(c, cfg_for(db), "explain the 5 checklist drafts in review", [], "dee", caller=caller)
    assert not names(calls[0]["tools"]) & brea_sight.NAMES and "reminders go by text" not in json.dumps(calls[0]["system"])


def test_explain_the_5_checklist_drafts_from_the_real_content(db):
    item = five_drafts(db)
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL")

    def answer(seen):
        assert "5 checklist drafts to review" in seen                       # she found the item in the list
        assert seen.count("Questions for Dee") >= 5                         # and read every draft in full
        return ("Five drafts, Danny. The avatar one asks: " +
                next(l for l in seen.splitlines() if "AVATAR reminders go by" in l).strip())
    caller, calls = scripted([("read_review_room", {"which": "waiting"})], [("read_review_item", {"id": item})], answer)
    with db.connection() as c:
        out = brea.chat(c, cfg_for(db), "explain the 5 checklist drafts in review", [], "dee", caller=caller)
        st = c.execute("SELECT status FROM approvals WHERE id = %s", (item,)).fetchone()["status"]
    assert "Should AVATAR reminders go by text or email?" in out["reply"]
    assert brea_sight.NAMES <= names(calls[0]["tools"]) and "never approve" in json.dumps(calls[0]["system"])
    assert st == "pending"                                                  # read only: still waiting for Dee


def test_long_item_comes_as_an_outline_then_one_part_in_full(db):
    item = five_drafts(db, extra="- [ ] **specced** · a long line of planning words that goes on\n" * 120)
    turn_on(db, "BREA_SEES_ALL")
    with db.connection() as c:
        whole = brea_sight.review_item(c, item)
        part = brea_sight.review_item(c, item, 3)
        none = brea_sight.review_item(c, item, 9)
    assert "outline" in whole and len(whole) < brea_sight.FULL_CAP and whole.count("Questions for Danny") == 5
    assert "121 specced, 1 built, 1 proven live" in whole
    assert part.startswith(f"Item {item}, part 3 of 5") and part.count("a long line of planning words") == 120
    assert "no part 9" in none


def test_ask_brea_about_this_loads_the_item(db, signed_in):
    item = five_drafts(db)
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL")
    caller, calls = scripted(lambda seen: "Here's what it is, Danny.")
    with db.connection() as c:
        brea.chat(c, cfg_for(db), f"Explain Review room item {item} for me.", [], "dee", caller=caller, item=item)
    system = json.dumps(calls[0]["system"])
    assert "Danny opened you from this Review room item" in system and "CUSTOMER_LANE reminders go by text" in system
    js = open("static/app.js", encoding="utf-8").read()
    assert 'data-act="askBreaItem"' in js and "item:item||null" in js and 'on("BREA_SEES_ALL")' in js


def test_brea_can_never_approve_or_change_a_switch(db):
    item = five_drafts(db)
    turn_on(db, "BREA_SEES_ALL", "STATUS_BOARD", "MARKETING")
    for t in brea_sight.TOOLS:
        assert not any(w in t["name"] for w in ("approve", "reject", "decide", "switch_on", "set_", "edit", "change"))
    with db.connection() as c:
        before_sw, before_ap = switches.all_states(c), c.execute("SELECT id, status FROM approvals").fetchall()
        for t in brea_sight.TOOLS:
            brea_sight.run(c, t["name"], {"id": item, "what": "x", "why": "y"})
        for bad in ("approve", "decide", "set_switch"):
            assert brea.run_tool(c, bad, {"id": item}, "dee")[0] == "No such tool."
        assert switches.all_states(c) == before_sw and c.execute("SELECT id, status FROM approvals").fetchall() == before_ap
        sw = brea_sight.switch_list(c)
    assert "BREA_SEES_ALL: ON" in sw and "MARKETING_BUFFER: off" in sw and "changed_by" not in sw


def test_cant_see_is_said_plainly_and_goes_on_the_gaps_list(db, signed_in):
    turn_on(db, "BREA_SEES_ALL", "REVIEW")
    with db.connection() as c:
        board = brea_sight.run(c, "read_status_board", {})
        cal = brea_sight.run(c, "read_calendar", {})
        missing = brea_sight.run(c, "read_review_item", {"id": 999})

        def no_file_room(lane, path):
            raise switches.SwitchOff("FILE_ROOM")
        f = brea.run_tool(c, "read_file", {"lane": "EMPIRE_COMMAND", "path": "checklists/X.md"}, "dee", no_file_room)[0]
        brea_sight.run(c, "read_status_board", {})                          # the same gap twice = one line
    assert board.startswith("CAN'T SEE: the status board") and "STATUS_BOARD switch is off" in board
    assert "CAN'T SEE" in cal and "no item with that number" in missing and "FILE_ROOM switch is off" in f
    gaps = signed_in.get("/api/brea/gaps", headers=HDR).json()
    whats = [g["what"] for g in gaps["gaps"]]
    assert gaps["on"] and sorted(whats) == sorted(["the status board", "the calendar", "Review room item 999",
                                                   "the file EMPIRE_COMMAND/checklists/X.md"])
    signed_in.cookies.clear()
    assert signed_in.get("/api/brea/gaps", headers=HDR).status_code in (401, 403)      # Dee only


def test_status_board_calendar_and_marketing_read_what_the_screens_show(db):
    turn_on(db, "BREA_SEES_ALL", "STATUS_BOARD", "MARKETING")
    from app import board
    with db.connection() as c:
        board.store(c, {"at": "2026-12-17T09:00:00", "lanes": [
            {"key": "factory", "name": "Factory", "folder": "C:\\Users\\x\\Desktop\\BREA_FACTORY",
             "bars": [{"file": "FACTORY_CHECKLIST.md", "proven": 2, "total": 9, "live_waiting": 4, "updated": "2026-12-16"}],
             "waiting_on_dee": [{"line": "Dee clicks through the Buffer draft", "file": "FACTORY_CHECKLIST.md"}]}],
            "dates": [{"date": "2027-01-11", "what": "Ask Brea Stripe activated", "lane": "Empire", "owner": "Dee"}]})
        sb = brea_sight.status_board(c)
        cal = brea_sight.calendar(c, 7, 60)
        mq = brea_sight.marketing_queue(c)
    assert "FACTORY_CHECKLIST.md: 2 of 9 proven, 4 live waiting" in sb and "Buffer draft" in sb
    assert "Ask Brea Stripe activated" in cal or "Nothing on the calendar" in cal
    assert mq == "No marketing posts yet."


def test_support_brea_gets_none_of_it(db):
    item = five_drafts(db)
    turn_on(db, "ARCHITECT", "BREA_SEES_ALL", "SUPPORT_CHAT", "SUPPORT")
    assert not names(support_chat.TOOLS) & brea_sight.NAMES
    caller, calls = scripted([("read_review_item", {"id": item})], lambda seen: "Let me help with that.")
    cfg = make_cfg(db.url, support_secrets={"boss": ["boss-support-test"]})
    with db.connection() as c:
        support_chat.chat(c, cfg, {"b": "Glow Studio", "n": "Maya", "a": "boss"}, "What's in your review room?",
                          caller=caller)
    everything = json.dumps([{"system": k["system"], "messages": k["messages"]} for k in calls], default=str)
    assert not names(calls[0]["tools"]) & brea_sight.NAMES
    assert "reminders go by text" not in everything and "checklist drafts" not in everything
