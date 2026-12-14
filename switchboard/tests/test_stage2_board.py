"""Stage 2 (Dee, Dec 13): status board, Command room, calendar, nudges, and the prepared summary for Brea 3. Free."""
from datetime import date, datetime, timezone

from app import board, brea
from tests.conftest import HDR, turn_on

TODAY = date(2026, 12, 18)


def reading(**over):
    r = {"at": "2026-12-18T09:00:00", "chats_not_tied": 2, "lanes": [
        {"key": "BOSS_REBUILD", "name": "BOSS rebuild (core)", "bars": [{"proven": 3, "live_waiting": 7, "total": 12,
                                                                         "file": "GAP_BUILD_PROGRESS.md", "stale": False}],
         "waiting_on_dee": [{"line": "Areas 0-9: click-through pending (Dee)", "file": "GAP_BUILD_PROGRESS.md"}],
         "unconfirmed": [{"title": "Remove coming soon", "file": "NOTE_FOR_BOSS_REBUILD_X_2026-12-13.md",
                          "date": "2026-12-13"}],
         "commits": [{"sha": "abc1234", "subject": "fix with sk_live_abcdefghijklmnop inside", "at": "x"}],
         "chats": [], "no_checklist": False},
        {"key": "WEBSITE_DESIGN", "name": "Website design", "bars": [], "waiting_on_dee": [], "unconfirmed": [],
         "commits": [], "chats": [], "no_checklist": True}],
        "dates": [
            {"date": "2026-12-20", "what": "BOSS go/no-go", "owner": "", "source": "EMPIRE_MAP.md · Key dates",
             "lane": "Empire", "kind": "key_date", "done": False},
            {"date": "2026-12-18", "what": "Factory Step 1: Watching", "owner": "Factory", "lane": "Factory",
             "source": "EMPIRE_MAP.md · go-live steps", "kind": "go_live", "done": False},
            {"date": "2026-12-16", "what": "Amazon account made", "owner": "Dee", "lane": "BOSS rebuild (core)",
             "source": "EMPIRE_MAP.md · BOSS rebuild (core)", "kind": "lane_date", "done": False},
            {"date": "2026-12-17", "what": "Health check per business", "owner": "Lane", "lane": "BOSS rebuild (core)",
             "source": "EMPIRE_MAP.md · BOSS rebuild (core)", "kind": "lane_date", "done": False},
            {"date": "2026-12-28", "what": "Later thing", "owner": "Dee", "lane": "BOSS rebuild (core)",
             "source": "GAP_LIST.md", "kind": "checklist", "done": False}]}
    r.update(over)
    return r


def put(db, data=None):
    with db.connection() as c:
        board.store(c, data or reading())


def test_switch_off_means_no_board_and_readings_are_dropped(db, signed_in):
    for path in ("/api/board", "/api/command", "/api/calendar"):
        assert signed_in.get(path).status_code == 409
    from app import agent_link
    agent_link._store_board(db, reading())
    with db.connection() as c:
        assert not c.execute("SELECT 1 FROM board_readings").fetchone()


def test_cards_are_cleaned_again_and_show_bars_waiting_and_notes(db, signed_in):
    turn_on(db, "STATUS_BOARD")
    put(db)
    put(db, reading(lanes=[{**reading()["lanes"][0], "bars": [{"proven": 5, "live_waiting": 5, "total": 12}]}]))
    d = signed_in.get("/api/board").json()
    card = d["lanes"][0]
    assert card["commits"][0]["subject"] == "fix with [hidden] inside"
    assert card["flipped_since_last"] == 2 and card["unconfirmed"][0]["title"] == "Remove coming soon"
    lines = d["summary"]["briefing_lines"]
    assert lines[0] == "BOSS rebuild (core): 5 of 12 proven, 5 live waiting on your click-through."
    assert "1 handoff note(s) not confirmed yet" in lines[1] and d["summary"]["board_link"].endswith("/#status")
    assert d["stale"] is False and d["chats_not_tied"] == 2
    assert signed_in.post("/api/board/refresh", headers=HDR).status_code == 503          # agent offline in tests


def test_calendar_states_one_tap_new_date_and_done_are_logged(db):
    turn_on(db, "STATUS_BOARD")
    put(db)
    with db.connection() as c:
        its = {i["what"]: i for i in board.items(c, TODAY)}
        assert its["Amazon account made"]["state"] == "behind" and its["BOSS go/no-go"]["state"] == "on_track"
        moved = board.change(c, its["Amazon account made"]["id"], "dee", new_date="2026-12-21")
        done = board.change(c, its["Health check per business"]["id"], "dee", done=True)
        logged = [r["kind"] for r in c.execute("SELECT kind FROM activity_log WHERE kind LIKE 'date.%'").fetchall()]
    assert moved["date"] == "2026-12-21" and moved["was"] == "2026-12-16" and done["state"] == "done"
    assert logged == ["date.moved", "date.done"]


def test_command_room_columns(db):
    turn_on(db, "STATUS_BOARD")
    put(db)
    with db.connection() as c:
        cols = {col["lane"]: col for col in board.command(c, TODAY)["columns"]}
    boss = cols["BOSS rebuild (core)"]
    assert [i["what"] for i in boss["late"]] == ["Amazon account made", "Health check per business"]
    assert [i["what"] for i in boss["coming_up"]] == ["Later thing"]
    assert "click-through pending (Dee)" in boss["waiting_on_dee"][0]
    assert boss["waiting_on_dee"][-1] == "Waiting for BOSS rebuild (core): Remove coming soon"
    assert [i["what"] for i in cols["Factory"]["due_today"]] == ["Factory Step 1: Watching"]
    assert [i["what"] for i in cols["Empire"]["coming_up"]] == ["BOSS go/no-go"]


def test_nudges_two_days_morning_and_once_if_late(db):
    turn_on(db, "STATUS_BOARD")
    put(db)
    early = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)        # 5 AM Toronto: not morning yet
    later = datetime(2026, 12, 18, 14, 0, tzinfo=timezone.utc)        # 9 AM Toronto
    with db.connection() as c:
        first = {(n["kind"], n["what"]) for n in board.make_nudges(c, early)}
        second = {(n["kind"], n["what"]) for n in board.make_nudges(c, later)}
        third = board.make_nudges(c, later)
        assert not c.execute("SELECT 1 FROM outbox").fetchone()                     # ALERTS_TO_BREA off: kept here
    assert first == {("two_days", "BOSS go/no-go"), ("late", "Amazon account made")}
    assert second == {("morning", "Factory Step 1: Watching")} and third == []
    assert ("late", "Health check per business") not in first                       # lane-owned: no nudge


def test_brea_reads_the_board_in_her_short_summary(db):
    with db.connection() as c:
        assert not any(l.startswith("Status board") for l in brea.short_summary(c))  # off: nothing
    turn_on(db, "STATUS_BOARD")
    put(db)
    with db.connection() as c:
        lines = brea.short_summary(c)
    assert any(l.startswith("Status board: BOSS rebuild (core): 3 of 12 proven") for l in lines)
    assert not any("sk_live" in l or "fix with" in l for l in lines)                 # never commit or chat text


def test_summary_and_dates_for_brea3_only_with_alerts_on_and_only_when_changed(db):
    turn_on(db, "STATUS_BOARD")
    put(db)
    now = datetime(2026, 12, 18, 14, 0, tzinfo=timezone.utc)
    with db.connection() as c:
        assert board.maybe_send(c, "https://f.example", now) == []
    turn_on(db, "ALERTS_TO_BREA")
    with db.connection() as c:
        assert board.maybe_send(c, "https://f.example", now) == ["status.summary", "calendar.dates"]
        assert board.maybe_send(c, "https://f.example", now.replace(hour=15)) == []           # nothing changed
        rows = c.execute("SELECT kind, payload FROM outbox ORDER BY id").fetchall()
    assert [r["kind"] for r in rows] == ["status.summary", "calendar.dates"]
    s = rows[0]["payload"]
    assert s["board_link"] == "https://f.example/#status" and "commits" not in str(s) and "chats" not in str(s)
    assert {d["what"] for d in rows[1]["payload"]["dates"]} == {"BOSS go/no-go", "Factory Step 1: Watching",
                                                               "Amazon account made", "Later thing"}
