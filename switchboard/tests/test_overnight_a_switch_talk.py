"""Overnight Stage A (Dee, Dec 15): Brea says plainly when something is switched off or not connected yet; never
"nothing" or an all-clear. No network: fakes only."""
from app import brea, switch_talk, switches
from tests.conftest import turn_on
from tests.test_stage1_brain import resp, script


def summary_of(db):
    with db.connection() as c:
        return "\n".join(brea.short_summary(c))


def test_every_switch_is_in_her_summary_on_or_off(db):
    turn_on(db, "ARCHITECT")
    s = summary_of(db)
    on_line = next(l for l in s.splitlines() if l.startswith("Switches ON:"))
    off_line = next(l for l in s.splitlines() if l.startswith("Switches OFF"))
    assert "ARCHITECT" in on_line and "WATCHDOG" not in on_line
    for k in switches.ALL:
        assert k in switch_talk.PLAIN and (k in on_line or k in off_line), k
    assert "that's switched off" in off_line and "never \"nothing\"" in off_line


def test_parts_without_a_plugin_or_account_say_not_connected_yet(db, monkeypatch):
    monkeypatch.delenv("BUFFER_ACCESS_TOKEN", raising=False)
    s = summary_of(db)
    for k in ("WATCHDOG", "SUPPORT_CHAT", "MARKETING_BUFFER", "DOOR_BREA3"):
        assert any(l.startswith("NOT CONNECTED YET") and f"({k}," in l for l in s.splitlines()), k
    monkeypatch.setenv("BUFFER_ACCESS_TOKEN", "x")
    monkeypatch.setenv("BUFFER_CHANNEL_ID", "y")
    with db.connection() as c:
        c.execute("INSERT INTO problems (fingerprint, app, route, error_type, where_in_code, message, version, kind)"
                  " VALUES ('f', 'boss', '/', 'TypeError', '', '', 'v1', 'error')")
    s = summary_of(db)
    assert "(MARKETING_BUFFER," not in s and "(WATCHDOG," not in s and "(DOOR_BREA3," in s


def test_watchdog_question_with_watchdog_off_gets_switched_off(db, cfg):
    turn_on(db, "ARCHITECT")
    caller, calls = script(resp("Nothing to report from the watchdog, all quiet."))
    with db.connection() as c:
        out = brea.chat(c, cfg, "anything from the watchdog today?", [], "dee", caller=caller)
    first = out["reply"].splitlines()[0]
    assert "switched off" in first and first.lower().startswith("the watchdog")
    assert "WATCHDOG = the watchdog" in calls[0]["system"][1]["text"]                  # she was told too


def test_watchdog_on_but_no_app_connected_says_not_connected_yet(db, cfg):
    turn_on(db, "ARCHITECT", "WATCHDOG")
    caller, _ = script(resp("Nothing came in."))
    with db.connection() as c:
        out = brea.chat(c, cfg, "any errors in the apps?", [], "dee", caller=caller)
    assert "not connected yet" in out["reply"].splitlines()[0]


def test_a_plain_answer_is_left_alone(db, cfg):
    turn_on(db, "ARCHITECT")
    caller, _ = script(resp("The watchdog is switched off, Danny, so it isn't watching anything."))
    with db.connection() as c:
        out = brea.chat(c, cfg, "what's the watchdog saying?", [], "dee", caller=caller)
        plain = brea.chat(c, cfg, "how are you?", [], "dee", caller=script(resp("Good, Danny."))[0])
    assert out["reply"].startswith("The watchdog is switched off, Danny") and out["reply"].count("switched off") == 1
    assert plain["reply"] == "Good, Danny."
