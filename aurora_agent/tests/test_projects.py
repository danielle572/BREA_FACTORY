"""Work areas on the Aurora, in a TEMP desktop only (the real Desktop is never written)."""
import asyncio
from datetime import datetime

import pytest

import collect
import projects
from bench_runner import BenchRunner


@pytest.fixture
def cfg(tmp_path):
    d = tmp_path / "Desktop"
    for n in ("FACTORY_SCRAP", "BREA3", "BOSS_CUSTOMER_LANE_demo", "EMPIRE_COMMAND", "some-client-site", "Config",
              "Saved", "BOSS_TEST_KEYS", "screens_nov18", "FACTORY_PROJECTS"):
        (d / n).mkdir(parents=True)
    (d / "BREA3" / ".git").mkdir()
    (d / "NOT_A_FOLDER").write_text("x")
    return {"desktop": str(d), "lanes": {"FACTORY_SCRAP": {"folder": "FACTORY_SCRAP", "unlocked": True}}}


def test_lane_list_built_from_the_real_folders(cfg):
    got = {f["folder"]: f for f in projects.lane_folders(cfg)}
    assert set(got) == {"FACTORY_SCRAP", "BREA3", "BOSS_CUSTOMER_LANE_demo", "EMPIRE_COMMAND"}
    assert got["FACTORY_SCRAP"]["unlocked"] and not got["BREA3"]["unlocked"] and got["BREA3"]["git"]
    (projects.desktop(cfg) / "NEW_LANE").mkdir()                 # a new folder simply appears
    assert "NEW_LANE" in {f["folder"] for f in projects.lane_folders(cfg)}
    assert collect.lane_list(cfg) == projects.lane_folders(cfg)


def test_new_project_is_a_fresh_empty_folder(cfg):
    assert projects.create(cfg, "gift-cards") == {"made": "FACTORY_PROJECTS/gift-cards"}
    p = projects.desktop(cfg) / "FACTORY_PROJECTS" / "gift-cards"
    assert p.is_dir() and list(p.iterdir()) == []
    (p / "keep.txt").write_text("mine")
    assert "already a folder" in projects.create(cfg, "gift-cards")["error"]
    assert (p / "keep.txt").read_text() == "mine"


def test_projects_home_is_made_if_missing(cfg):
    (projects.desktop(cfg) / "FACTORY_PROJECTS").rmdir()
    assert "made" in projects.create(cfg, "first")


@pytest.mark.parametrize("bad", ["", "..", "../BREA3", "a/b", r"a\b", "C:x", "_archive", "Has Space", "my-secret", "api-keys",
                                 "-x", "x" * 41])
def test_unsafe_project_names_refused(cfg, bad):
    assert "error" in projects.create(cfg, bad)
    assert projects.folder(cfg, bad) is None
    assert projects.archive(cfg, bad, False)["ok"] is False


def test_archive_moves_and_never_deletes(cfg):
    projects.create(cfg, "gift-cards")
    p = projects.desktop(cfg) / "FACTORY_PROJECTS" / "gift-cards"
    (p / "page.md").write_text("work")
    assert projects.archive(cfg, "gift-cards", busy=True)["ok"] is False and p.exists()
    out = projects.archive(cfg, "gift-cards", busy=False, now=datetime(2026, 12, 1, 10, 0, 0))
    assert out["ok"] and out["to"] == "FACTORY_PROJECTS/_archive/gift-cards_2026-12-01_100000"
    assert not p.exists() and (projects.desktop(cfg) / out["to"] / "page.md").read_text() == "work"
    projects.create(cfg, "gift-cards")                           # same name again, same second: never overwrites
    assert projects.archive(cfg, "gift-cards", False, now=datetime(2026, 12, 1, 10, 0, 0))["ok"] is False
    assert p.exists()


def test_bench_may_work_in_a_project_but_not_in_the_archive_or_a_lane(cfg):
    projects.create(cfg, "gift-cards")
    r = BenchRunner(cfg, emit=lambda f: asyncio.sleep(0))
    assert r.lane_folder("P_GIFT_CARDS", "FACTORY_PROJECTS/gift-cards").name == "gift-cards"
    assert r.lane_folder("BREA3", "FACTORY_PROJECTS/gift-cards") is None
    assert r.lane_folder("P_X", "FACTORY_PROJECTS/../BREA3") is None
    assert r.lane_folder("P_X", "FACTORY_PROJECTS/_archive") is None
    assert r.lane_folder("BREA3", "BREA3") is None               # still locked
    assert r.busy_in("gift-cards") is False
