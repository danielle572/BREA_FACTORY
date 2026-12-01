"""Brea's avatar levers (pinned fingerprints, restart cap, plain-word results) and briefings / alert levels."""
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from psycopg.types.json import Jsonb

from app import alerts, approvals, launchers
from tests.conftest import HDR, turn_on

START = "ab9106520ce1fd127094779807b359179f9bdc2d648b0ad534d478d226e9f422"
STOP = "e59bc6622d0c9d5294b8c43a48987bcb0248231d58d4b72fce597a7daac6150a"


def report(db, data):
    with db.connection() as c:
        c.execute("INSERT INTO aurora_status (id, at, data) VALUES (1, now(), %s) ON CONFLICT (id) DO UPDATE"
                  " SET data = excluded.data", (Jsonb(data),))


def tap(db, aid, note=None):
    with db.connection() as c:
        return approvals.decide(c, aid, "approve", "screen", "dee", note=note)


# ── levers ─────────────────────────────────────────────────────────────────────────────────────────────────────
def test_pins_seeded_and_three_levers_listed(db):
    with db.connection() as c:
        assert launchers.pins(c) == {"brea_start.ps1": START, "brea_stop.ps1": STOP}
    names = [l["name"] for l in launchers.listing() if l["kind"] == "avatar"]
    assert names == ["Start Brea", "Stop Brea", "Restart Brea"]


def test_lever_needs_approval_and_tap_then_sends_fixed_frame(db):
    turn_on(db, "LAUNCHERS")
    with db.connection() as c:
        out = launchers.request_run(c, "avatar_start", "dee")
        a = approvals.get(c, out["approval_id"])
        assert a["changes_code"] is True and "clears the watchdog's restart limits and GAVE_UP" in a["summary"]
        assert launchers.ready_to_send(c) == []
    tap(db, out["approval_id"])
    with db.connection() as c:
        frames = launchers.ready_to_send(c)
    assert frames == [{"t": "avatar", "run_id": out["run_id"], "action": "start", "pins": {"brea_start.ps1": START}}]


def test_fingerprint_change_refused_until_dee_approves(db):
    turn_on(db, "LAUNCHERS")
    report(db, {"avatar_watch": {"scripts": {"brea_start.ps1": "f" * 64, "brea_stop.ps1": STOP}}})
    with pytest.raises(launchers.LaunchError) as e:
        with db.connection() as c:
            launchers.request_run(c, "avatar_start", "dee")
    assert e.value.code == 409 and "changed since Dee approved it" in e.value.message
    with db.connection() as c:
        launchers.request_run(c, "avatar_stop", "dee")             # stop's script didn't change: fine
        aid = launchers.request_new_pins(c, "dee")["approval_id"]
        assert approvals.get(c, aid)["kind"] == "critical"
    with pytest.raises(approvals.Refused):
        tap(db, aid)                                                # critical: needs a written note
    tap(db, aid, note="The avatar lane told me they changed brea_start.ps1 today.")
    with db.connection() as c:
        assert launchers.pins(c)["brea_start.ps1"] == "f" * 64
        assert launchers.request_run(c, "avatar_start", "dee")["approval_id"]


def test_restart_at_most_once_per_15_minutes(db):
    turn_on(db, "LAUNCHERS")
    with db.connection() as c:
        first = launchers.request_run(c, "avatar_restart", "dee")
    with pytest.raises(launchers.LaunchError) as e:
        with db.connection() as c:
            launchers.request_run(c, "avatar_restart", "dee")
    assert e.value.code == 429
    with db.connection() as c:
        approvals.decide(c, first["approval_id"], "reject", "screen", "dee")   # a rejected ask doesn't count
        assert launchers.request_run(c, "avatar_restart", "dee")
        c.execute("UPDATE launcher_runs SET created_at = now() - interval '16 minutes'")
        assert launchers.request_run(c, "avatar_restart", "dee")


def test_result_in_plain_words_with_watchdog_lines(db):
    turn_on(db, "LAUNCHERS")
    with db.connection() as c:
        out = launchers.request_run(c, "avatar_start", "dee")
        launchers.on_result(c, {"run_id": out["run_id"], "ok": False, "code": 8,
                                "message": "BLOCKED by Smart App Control - NOT retried.",
                                "watchdog": ["2026-12-01 00:00:01  WATCHDOG: OK"]})
        row = c.execute("SELECT * FROM launcher_runs WHERE id = %s", (out["run_id"],)).fetchone()
    assert row["status"] == "failed" and "NOT retried" in row["result"] and "WATCHDOG: OK" in row["result"]


@pytest.mark.parametrize("f", ["FULL_ROLLBACK.bat", "go_to_production.bat", "move_live.ps1"])
def test_one_time_move_tools_stay_off_the_wall(db, f):
    turn_on(db, "LAUNCHERS")
    with pytest.raises(launchers.LaunchError) as e:
        with db.connection() as c:
            launchers.request_run(c, f, "dee")
    assert e.value.code == 403 and "off the Launcher Room wall" in e.value.message


def test_levers_off_with_the_switch(signed_in):
    r = signed_in.post("/api/launchers/run", json={"file": "avatar_restart"}, headers=HDR)
    assert r.status_code == 409 and r.json()["message"] == "Switch off"
    fp = signed_in.get("/api/launchers").json()["fingerprints"]
    assert fp["brea_start.ps1"]["pinned"] == START and fp["brea_start.ps1"]["match"] is None   # no agent report yet


# ── alert levels + briefings ───────────────────────────────────────────────────────────────────────────────────
def outbox(db):
    with db.connection() as c:
        return c.execute("SELECT event_id, level, payload FROM outbox ORDER BY id").fetchall()


def test_switch_off_queues_nothing(db):
    with db.connection() as c:
        approvals.create(c, "approve", "test", 1, "t", "s")
        alerts.check_status_urgent(c, {"night": {"backup": {"ran": True, "result": "PROBLEMS", "last_run": "x"}}})
        assert alerts.maybe_send_daily(c, datetime(2026, 12, 1, 23, tzinfo=timezone.utc)) is False
    assert outbox(db) == []


def test_approvals_are_needs_you(db):
    turn_on(db, "ALERTS_TO_BREA")
    with db.connection() as c:
        approvals.create(c, "approve", "test", 1, "Send it", "Brea reads this.")
    row = outbox(db)[0]
    assert row["level"] == "needs_you" and row["payload"]["push"] is False and row["payload"]["briefing"] is True


def test_failed_backup_is_urgent_once(db):
    turn_on(db, "ALERTS_TO_BREA")
    bad = {"night": {"backup": {"ran": True, "result": "PROBLEMS", "last_run": "2026-12-01T03:41:00",
                                "errors": ["7-Zip missing - secrets NOT backed up"]}}}
    with db.connection() as c:
        alerts.check_status_urgent(c, bad)
        alerts.check_status_urgent(c, bad)
        alerts.check_status_urgent(c, {"night": {"backup": {"ran": True, "result": "OK", "last_run": "y"}}})
    rows = outbox(db)
    assert len(rows) == 1 and rows[0]["level"] == "urgent" and rows[0]["payload"]["push"] is True
    assert "7-Zip missing" in rows[0]["payload"]["summary"]


def test_agent_down_is_urgent_once_per_outage(db):
    from app.main import check_agent_down
    turn_on(db, "ALERTS_TO_BREA")
    link = SimpleNamespace(online=lambda: False, ever_online=True, down_since=None, down_alerted=False)
    app = SimpleNamespace(state=SimpleNamespace(agent=link, db=db))
    t0 = time.monotonic()
    assert check_agent_down(app, t0) is False                       # starts the clock
    assert check_agent_down(app, t0 + 5 * 60) is False
    assert check_agent_down(app, t0 + 11 * 60) is True
    assert check_agent_down(app, t0 + 20 * 60) is False             # once per outage
    assert [r["level"] for r in outbox(db)] == ["urgent"]


def test_daily_summary_once_a_day_after_the_hour(db):
    turn_on(db, "ALERTS_TO_BREA")
    report(db, {"night": {"backup": {"ran": True, "result": "OK", "last_run": "2026-12-01T03:00:00",
                                     "summary": "3 new, 1 changed, 0 removed at the source; 0.2 GB; 4 min", "d_free_gb": 1800}},
                "avatar": {"running": True, "private_gb": 6.4}, "avatar_watch": {"restarts_24h": 1}})
    with db.connection() as c:
        c.execute("INSERT INTO leads (source, ref, name) VALUES ('boss_hq', 'r1', 'Sample')")
        assert alerts.maybe_send_daily(c, datetime(2026, 12, 1, 9, tzinfo=timezone.utc)) is False   # before 11 UTC
        assert alerts.maybe_send_daily(c, datetime(2026, 12, 1, 11, 5, tzinfo=timezone.utc)) is True
        assert alerts.maybe_send_daily(c, datetime(2026, 12, 1, 18, tzinfo=timezone.utc)) is False  # once a day
    row = outbox(db)[0]
    assert row["level"] == "fyi" and row["payload"]["push"] is False and row["payload"]["type"] == "factory.daily_summary"
    text = " ".join(row["payload"]["details"]["lines"])
    for word in ("Backup: OK", "Cleanups waiting", "memory 6.4 GB", "restarts in 24 h: 1", "Builds finished",
                 "New sign-ups: 1 from boss_hq", "Support:"):
        assert word in text, word


def test_night_shows_backup_report_only_with_switch(signed_in, db):
    report(db, {"night": {"backup": {"ran": False, "result": "no run yet"}}})
    assert signed_in.get("/api/night").json()["backup_report"] is None
    turn_on(db, "NIGHT_BACKUP")
    assert signed_in.get("/api/night").json()["backup_report"]["result"] == "no run yet"
    assert signed_in.get("/api/briefing").json()["on"] is False
