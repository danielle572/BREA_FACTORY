"""Brea's avatar levers, with FAKE scripts in temp folders (the real brea_start.ps1 / brea_stop.ps1 are never run)."""
import hashlib
from pathlib import Path

import pytest

import avatar
import rooms


@pytest.fixture
def ctl(tmp_path):
    d = tmp_path / "BreaControl"
    d.mkdir()
    (d / "watchdog.log").write_text("2026-12-01 00:00:01  WATCHDOG: OK - Brea PID 1 up and connected\n"
                                   "2026-12-01 00:00:11  WATCHDOG: RESTART 1 of 3 in 15 min - Brea not running\n")
    return d


def fake(d: Path, name: str, code: int, extra: str = "") -> str:
    (d / name).write_text(f"# fake {name} for tests\n{extra}\nexit {code}\n", encoding="utf-8")
    return hashlib.sha256((d / name).read_bytes()).hexdigest()


def cfg_for(d: Path) -> dict:
    return {"avatar_control_dir": str(d), "powershell": "powershell.exe", "avatar_exe_fallback": "no_such_avatar.exe",
            "avatar_config_ps1": ""}


@pytest.fixture(autouse=True)
def reset_restart_gap():
    avatar._last_restart["at"] = 0.0


@pytest.mark.parametrize("code,word", [(0, "OK"), (2, "busy"), (3, "PAUSE"), (4, "port"), (5, "Failed"),
                                       (6, "Failed"), (7, "Failed"), (8, "Smart App Control")])
def test_start_exit_code_messages(ctl, code, word):
    pins = {"brea_start.ps1": fake(ctl, "brea_start.ps1", code)}
    out = avatar.run(cfg_for(ctl), "start", pins)
    assert out["code"] == code and word in out["message"] and out["ok"] == (code == 0)
    assert out["watchdog"][-1].startswith("2026-12-01 00:00:11")             # the latest watchdog.log lines
    if code == 8:
        assert "NOT retried" in out["message"]


def test_stop_messages(ctl):
    pins = {"brea_stop.ps1": fake(ctl, "brea_stop.ps1", 0)}
    assert "PAUSE is set" in avatar.run(cfg_for(ctl), "stop", pins)["message"]
    pins = {"brea_stop.ps1": fake(ctl, "brea_stop.ps1", 1)}
    assert "Not fully stopped" in avatar.run(cfg_for(ctl), "stop", pins)["message"]


def test_fingerprint_mismatch_refused_and_nothing_runs(ctl):
    fake(ctl, "brea_start.ps1", 0, extra=f'Set-Content "{ctl / "RAN"}" x')
    out = avatar.run(cfg_for(ctl), "start", {"brea_start.ps1": "0" * 64})
    assert not out["ok"] and "changed since Dee approved it" in out["message"] and out["code"] is None
    assert not (ctl / "RAN").exists()
    assert "No approved fingerprint" in avatar.run(cfg_for(ctl), "start", {})["message"]


def test_kill_by_name_inside_a_lever_script_is_refused(ctl):
    pins = {"brea_stop.ps1": fake(ctl, "brea_stop.ps1", 0, extra="Stop-Process -Name THE_BREA_PROJECT -Force")}
    out = avatar.run(cfg_for(ctl), "stop", pins)
    assert not out["ok"] and "Stop-Process -Name" in out["message"]


def test_restart_stops_then_starts_and_is_capped(ctl):
    pins = {"brea_stop.ps1": fake(ctl, "brea_stop.ps1", 0), "brea_start.ps1": fake(ctl, "brea_start.ps1", 0)}
    out = avatar.run(cfg_for(ctl), "restart", pins)
    assert out["ok"] and out["message"].startswith("Restarted. OK")
    again = avatar.run(cfg_for(ctl), "restart", pins)
    assert not again["ok"] and "once every 15 minutes" in again["message"]


def test_restart_does_not_start_if_stop_fails(ctl):
    pins = {"brea_stop.ps1": fake(ctl, "brea_stop.ps1", 1),
            "brea_start.ps1": fake(ctl, "brea_start.ps1", 0, extra=f'Set-Content "{ctl / "STARTED"}" x')}
    out = avatar.run(cfg_for(ctl), "restart", pins)
    assert not out["ok"] and "NOT started" in out["message"] and not (ctl / "STARTED").exists()


@pytest.mark.parametrize("text,banned", [
    ("taskkill /f /im ngrok.exe", True),
    ('taskkill /f /fi "WINDOWTITLE eq X*"', True),
    ("Stop-Process -Name python -Force", True),
    ("spps -ProcessName ngrok", True),
    ("Get-Process ngrok | Stop-Process -Force", True),
    ("Get-Process -Name 'python' | Where-Object {$_.Id -ne 1} | Stop-Process", True),
    ("taskkill /f /pid 1234", False),
    ("Stop-Process -Id $b.ProcessId -Force", False),
    ("Get-Process -Id $pid -ErrorAction SilentlyContinue", False),
    ("Get-Process -Id 5 | Stop-Process", False),
])
def test_widened_kill_by_name_ban(text, banned):
    assert (rooms.kill_by_name(text) is not None) == banned


def test_real_avatar_scripts_pass_the_ban_without_running():
    """Read-only: the avatar lane's real start/stop scripts stop by PID only, so the ban lets them through."""
    for name in ("brea_start.ps1", "brea_stop.ps1"):
        p = Path(r"C:\BREA_UNREAL\BreaControl") / name
        if p.exists():
            assert rooms.kill_by_name(p.read_text(encoding="utf-8", errors="replace")) is None, name
