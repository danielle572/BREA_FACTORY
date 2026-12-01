import asyncio
import base64
import json
import os
import sys
import time
from pathlib import Path

import pytest

import agent
import collect
import rooms
from bench_runner import BenchRunner, artifact_facts, readable, resolve_artifact_path

FAKE = [sys.executable, str(Path(__file__).parent / "fake_claude.py")]


@pytest.fixture
def desk(tmp_path):
    d = tmp_path / "Desktop"
    (d / "FACTORY_SCRAP" / "docs").mkdir(parents=True)
    (d / "FACTORY_SCRAP" / "docs" / "readme.md").write_text("hello")
    (d / "FACTORY_SCRAP" / ".env").write_text("NEVER")
    (d / "FACTORY_SCRAP" / "BOSS_TEST_KEYS.txt").write_text("NEVER")
    (d / "FACTORY_SCRAP" / "secrets").mkdir()
    (d / "FACTORY_SCRAP" / "secrets" / "plain.txt").write_text("NEVER")
    (d / "BREA3").mkdir()
    (d / "OUTSIDE").mkdir()
    (d / "OUTSIDE" / "x.txt").write_text("no")
    launch = d / "BREA_LAUNCHER"
    launch.mkdir()
    (launch / "restart_brea3.bat").write_text("@echo off\r\nfor /f %%a in (x) do taskkill /f /pid %%a\r\n")
    (launch / "restart_ngrok.bat").write_text("taskkill /f /im ngrok.exe\r\n")
    (launch / "sneaky.bat").write_text("call Start_Factory.bat\r\n")
    return d


@pytest.fixture
def cfg(desk, tmp_path):
    c = dict(agent.DEFAULTS)
    c.update(desktop=str(desk), control_dir=str(tmp_path), launcher_dir=str(desk / "BREA_LAUNCHER"),
             launchers=["restart_brea3.bat", "restart_ngrok.bat", "sneaky.bat"], claude_cmd=FAKE,
             lanes={"FACTORY_SCRAP": {"folder": "FACTORY_SCRAP", "unlocked": True},
                    "BREA3": {"folder": "BREA3", "unlocked": False}},
             file_roots=["FACTORY_SCRAP", "EMPIRE_COMMAND"], night_shift_dir=str(tmp_path / "night"),
             claude_home=str(tmp_path / "claude_home"))
    return c


# ── file room ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_listing_hides_denied_and_hidden(cfg):
    names = [e["name"] for e in rooms.list_folder(cfg, "FACTORY_SCRAP", "")["entries"]]
    assert names == ["docs"]


@pytest.mark.parametrize("folder,rel", [("FACTORY_SCRAP", ".env"), ("FACTORY_SCRAP", "BOSS_TEST_KEYS.txt"),
                                        ("FACTORY_SCRAP", "secrets/plain.txt"), ("FACTORY_SCRAP", "../OUTSIDE/x.txt"),
                                        ("OUTSIDE", "x.txt"), ("BREA3", "")])
def test_file_room_denials(cfg, folder, rel):
    assert "error" in rooms.get_file(cfg, folder, rel)


def test_file_sent_only_when_asked(cfg):
    got = rooms.get_file(cfg, "FACTORY_SCRAP", "docs/readme.md")
    assert base64.b64decode(got["data"]) == b"hello"


# ── launchers ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_launcher_bans(cfg):
    assert "permanently banned" in rooms.launcher_banned(cfg, "Start_Factory.bat")
    assert "by name" in rooms.launcher_banned(cfg, "restart_ngrok.bat")
    assert "Start_Factory" in rooms.launcher_banned(cfg, "sneaky.bat")
    assert "allow-list" in rooms.launcher_banned(cfg, "restart_boss.bat")
    assert rooms.launcher_banned(cfg, "restart_brea3.bat") is None       # kills only by PID


# ── artifact check ─────────────────────────────────────────────────────────────────────────────────────────────
def test_artifact_path_and_facts(desk):
    lane = desk / "FACTORY_SCRAP"
    assert resolve_artifact_path("FACTORY_SCRAP/docs/readme.md", lane) == (lane / "docs" / "readme.md").resolve()
    assert artifact_facts("docs/readme.md", lane)["artifact_exists"] is True
    assert artifact_facts("../OUTSIDE/x.txt", lane)["artifact_exists"] is False       # never outside the lane
    assert artifact_facts("missing.txt", lane) == {"artifact_exists": False, "artifact_mtime": None}


def test_readable_lines_never_raw_json():
    ev = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Hi"},
                                                       {"type": "tool_use", "name": "Edit", "input": {"file_path": "a.py"}}]}}
    assert readable(ev) == ["Hi", "[tool] Edit a.py"]
    assert readable({"type": "system"}) == []


# ── benches with a fake Claude ─────────────────────────────────────────────────────────────────────────────────
def run_job(cfg, frame, control=None, slow="0"):
    events = []

    async def emit(f):
        events.append(f)

    async def go():
        os.environ["FAKE_SLOW"] = slow
        r = BenchRunner(cfg, emit)
        await r.start(frame)
        if control:
            for _ in range(200):
                if any(e.get("kind") == "line" and "[tool]" in str(e.get("text")) for e in events):
                    break
                await asyncio.sleep(0.05)
            await r.control({"job_id": frame["job_id"], "action": control})
        for _ in range(400):
            if any(e.get("kind") in ("finished", "paused", "parked", "stopped", "error") for e in events):
                return
            await asyncio.sleep(0.05)
        raise AssertionError("bench never finished")
    try:
        asyncio.run(go())
    finally:
        os.environ.pop("FAKE_SLOW", None)
    return events


def frame(job_id=1, lane="FACTORY_SCRAP", folder="FACTORY_SCRAP", prompt="make it", artifact="out/done.txt", resume=None):
    return {"t": "bench_start", "job_id": job_id, "bench": 1, "lane": lane, "folder": folder,
            "prompt": f"{prompt}\n\nEXPECTED_ARTIFACT: {artifact}", "expected_artifact": artifact,
            "resume_session": resume}


def test_bench_runs_with_floor_and_streams(cfg, desk):
    before = time.time()
    ev = run_job(cfg, frame())
    fin = [e for e in ev if e["kind"] == "finished"][0]
    assert fin["exit_code"] == 0 and fin["artifact_exists"] and fin["artifact_mtime"] >= before - 1
    assert fin["session_id"] == "sess-fresh00" and fin["previews"] == ["http://127.0.0.1:8770/x"]
    assert any(e["kind"] == "session" for e in ev) and any("[tool] Write" in str(e.get("text")) for e in ev)
    args = json.loads((desk / "FACTORY_SCRAP" / "fake_claude_args.json").read_text())
    assert args[:5] == ["-p", "--output-format", "stream-json", "--verbose", "--permission-mode"]
    assert args[args.index("--settings") + 1].endswith(str(Path("permission_floor") / "settings.json"))


def test_bench_reports_missing_artifact(cfg):
    fin = [e for e in run_job(cfg, frame(prompt="NO_WRITE")) if e["kind"] == "finished"][0]
    assert fin["artifact_exists"] is False


def test_locked_lane_refused_on_the_aurora(cfg):
    ev = run_job(cfg, frame(lane="BREA3", folder="BREA3"))
    assert ev[-1]["kind"] == "error" and "locked" in ev[-1]["message"]
    ev = run_job(cfg, frame(folder="BREA3"))            # lane/folder mismatch
    assert ev[-1]["kind"] == "error"


def test_resume_passes_session(cfg, desk):
    ev = run_job(cfg, frame(resume="sess-fresh00"))
    args = json.loads((desk / "FACTORY_SCRAP" / "fake_claude_args.json").read_text())
    assert args[-2:] == ["--resume", "sess-fresh00"]
    assert [e for e in ev if e["kind"] == "finished"][0]["session_id"] == "sess-resumed"


@pytest.mark.parametrize("action,kind", [("pause", "paused"), ("park", "parked"), ("stop", "stopped")])
def test_pause_park_stop(cfg, action, kind):
    ev = run_job(cfg, frame(), control=action, slow="1.0")
    end = [e for e in ev if e["kind"] in ("finished", "paused", "parked", "stopped")][0]
    assert end["kind"] == kind and end.get("session_id", "sess-fresh00") == "sess-fresh00"


# ── status (no GPU work: nvidia-smi query only) ────────────────────────────────────────────────────────────────
def test_claude_sessions_names_only(cfg, tmp_path):
    home = Path(cfg["claude_home"])
    (home / "sessions").mkdir(parents=True)
    (home / "projects" / "C--x").mkdir(parents=True)
    (home / "sessions" / "1.json").write_text(json.dumps({"name": "Factory build", "cwd": cfg["desktop"] + "\\FACTORY_SCRAP",
                                                          "status": "busy", "secretField": "x"}))
    (home / "sessions" / "1.abc.key").write_text("NEVER READ")
    (home / "projects" / "C--x" / "a.jsonl").write_text('{"message": "private words"}\n')
    out = collect.claude_sessions(cfg)
    assert out["live"][0]["name"] == "Factory build" and out["live"][0]["lane"] == "FACTORY_SCRAP"
    assert "secretField" not in json.dumps(out) and "private words" not in json.dumps(out)
    assert out["saved"][0]["sessions"] == 1


def test_key_only_hash_printed(cfg, capsys):
    assert agent.make_key(cfg) == 0
    out = capsys.readouterr().out
    key = (Path(cfg["control_dir"]) / "agent.key").read_text()
    assert key not in out and len(out.strip().splitlines()[-1]) == 64
    assert agent.make_key(cfg) == 1                       # never overwrites without --replace-key


def test_url_rules(cfg):
    for url, ok in (("wss://factory.example/agent", True), ("ws://127.0.0.1:8770/agent", True),
                    ("ws://example.com/agent", False), ("", False)):
        assert (agent.check_url({**cfg, "switchboard_url": url}) is None) == ok
