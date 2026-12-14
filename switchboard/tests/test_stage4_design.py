"""Stage 4 (Dee, Dec 13): the design room only shows; DESIGN_ROOM born OFF; reading needs FILE_ROOM too."""
from app import design_room, switches
from tests.conftest import turn_on


def test_design_room_is_born_off_and_needs_the_file_room(db, signed_in):
    with db.connection() as c:
        assert "DESIGN_ROOM" in switches.ALL and switches.all_states(c)["DESIGN_ROOM"]["on"] is False
    assert signed_in.get("/api/design").status_code == 409
    turn_on(db, "DESIGN_ROOM")
    d = signed_in.get("/api/design").json()
    assert d["specs"] == [] and "FILE_ROOM" in d["note"]
    turn_on(db, "FILE_ROOM")
    assert "offline" in signed_in.get("/api/design").json()["note"]                  # no agent in tests


def test_specs_and_designs_are_picked_read_only():
    lane = {"key": "BOSS_REBUILD", "name": "The BOSS", "kind": "lane"}
    root = [{"name": "STATUS_BOARD_DESIGN.html"}, {"name": "README.md"}, {"name": "mockup_home.png"},
            {"name": "specs", "dir": True}, {"name": "app.py"}]
    specs = [{"name": "MASTER_LIST.md"}, {"name": "notes.txt"}, {"name": "old", "dir": True}]
    s, d = design_room.pick(lane, root, specs)
    assert [x["path"] for x in s] == ["specs/MASTER_LIST.md"]
    assert [x["path"] for x in d] == ["STATUS_BOARD_DESIGN.html", "mockup_home.png"]
    _, proj = design_room.pick({"key": "P_SITE", "name": "Site", "kind": "project"}, [{"name": "index.html"}], [])
    assert [x["path"] for x in proj] == ["index.html"]                                # projects: every page shows
