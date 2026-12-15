"""Status board reader (Stage 2): read-only, keys hidden before anything leaves, bars only from real checklists."""
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import board  # noqa: E402

TODAY = date(2026, 12, 13)
MAP = """# Map
## How lanes talk
- stuff
## Key dates
- **Dec 20:** BOSS go/no-go
- **Jan 18:** public sign-ups open
## Factory go-live steps
| Step | What | Date |
|---|---|---|
| 0 | Online, every switch OFF | Dec 15 |
| 1 | Watching | Dec 18 |
## Lanes
### Factory
- **Folder:** `Desktop\\BREA_FACTORY`.
- **Checklist:** `BREA_FACTORY\\switchboard\\BUILD_PROGRESS.md` (8 parts).
### BOSS rebuild (core)
- **Folder:** `Desktop\\BOSS_REBUILD`, plus a worktree.
- **Checklist:** `BOSS_REBUILD\\specs\\GAP_BUILD_PROGRESS.md` ("The order").
  | Dec 17 | Read-only health check per business | Lane |
  | Jan 6 | Signed "Dee approved" event | Lane |
### Brea 3
- **Folder:** `Desktop\\BREA3`.
- **Checklist:** `EMPIRE_COMMAND\\BREA3_REBUILD_CHECKLIST.md`. Stale.
### Website design
- **Folder:** TO BE FILLED IN.
- **Checklist:** none yet.
"""


def desk(tmp: Path) -> Path:
    d = tmp / "Desktop"
    (d / "EMPIRE_COMMAND" / "handoffs").mkdir(parents=True)
    (d / "EMPIRE_COMMAND" / "EMPIRE_MAP.md").write_text(MAP, encoding="utf-8")
    (d / "BREA_FACTORY" / "switchboard").mkdir(parents=True)
    (d / "BREA_FACTORY" / "switchboard" / "BUILD_PROGRESS.md").write_text(
        "- [x] Part 1 built\n- [x] Part 2 built, PROVEN live by Dee\n- [ ] Part 3 (due Dec 21)\n- [-] dropped\n", encoding="utf-8")
    (d / "BOSS_REBUILD" / "specs").mkdir(parents=True)
    (d / "BOSS_REBUILD" / "specs" / "GAP_BUILD_PROGRESS.md").write_text(
        "# Gap build\n## The order\n| # | Area | State |\n|---|---|---|\n| 0 | Shell | ✅ LIVE abc123 |\n"
        "| 1 | Clients | ✅ LIVE def456, click-through pending (Dee) |\n| 2 | Calendar | building |\n## Next\nx\n", encoding="utf-8")
    (d / "EMPIRE_COMMAND" / "BREA3_REBUILD_CHECKLIST.md").write_text(
        "Rules: [x] only with proof\n[x] Decision one\n[x] Backup\n[ ] Voice\n[-] Dropped\n", encoding="utf-8")
    h = d / "EMPIRE_COMMAND" / "handoffs"
    (h / "NOTE_FOR_BOSS_REBUILD_FROM_FACTORY_X_2026-12-13.md").write_text(
        "# Note for BOSS: remove coming soon\nbody\n**Received:** (BOSS rebuild lane: date)\n", encoding="utf-8")
    (h / "NOTE_FOR_BOSS_REBUILD_FROM_FACTORY_Y_2026-12-13.md").write_text(
        "# Note: done one\n**Received:** Dec 14, checklist line 12\n", encoding="utf-8")
    (h / "NOTE_FOR_BOSS_REBUILD_OLD_2026-12-05.md").write_text("# Old note\nno received line\n", encoding="utf-8")
    return d


def test_every_key_shape_is_hidden():
    fakes = ["sk-ant-api03-abcdefghijklmnop", "sk_live_abcdefghijkl", "rk_test_abcdefghijkl", "whsec_abcdefghijkl",
             "ghp_abcdefghijklmnopqrst", "xoxb-1234567890-abcdef", "AKIAABCDEFGHIJKLMNOP", "Bearer abc.def.ghijkl",
             "API_KEY=hunter2hunter2", "password: letmein123", "passcode=4242", "db_token = zzz",
             "a" * 20 + "B" * 20 + "1234"]
    for f in fakes:
        out = board.clean(f"before {f} after")
        assert "[hidden]" in out and f not in out, f
    assert board.clean("Shipped Messages, live, waiting on your click-through") == \
        "Shipped Messages, live, waiting on your click-through"
    assert len(board.clean("x " * 500)) == 200


def test_map_lanes_bars_waiting_dates_and_notes(tmp_path):
    d = desk(tmp_path)
    r = board.read({"desktop": str(d), "claude_home": str(tmp_path / "claude")}, today=TODAY)
    by = {c["key"]: c for c in r["lanes"]}
    assert list(by) == ["BREA_FACTORY", "BOSS_REBUILD", "BREA3", "WEBSITE_DESIGN"]
    f = by["BREA_FACTORY"]["bars"][0]
    assert (f["proven"], f["live_waiting"], f["total"]) == (1, 1, 3)          # [-] dropped is left out
    b = by["BOSS_REBUILD"]["bars"][0]
    assert (b["proven"], b["live_waiting"], b["total"]) == (1, 1, 3)
    assert (by["BREA3"]["bars"][0]["proven"], by["BREA3"]["bars"][0]["total"]) == (2, 3)   # [x] = proven there
    assert by["WEBSITE_DESIGN"]["no_checklist"] and by["WEBSITE_DESIGN"]["folder"] is None
    assert [w["file"] for w in by["BOSS_REBUILD"]["waiting_on_dee"]] == ["GAP_BUILD_PROGRESS.md"]
    assert [n["title"] for n in by["BOSS_REBUILD"]["unconfirmed"]] == ["Note for BOSS: remove coming soon"]
    dates = {(x["date"], x["kind"]) for x in r["dates"]}
    assert ("2026-12-15", "go_live") in dates and ("2026-12-20", "key_date") in dates
    assert ("2027-01-18", "key_date") in dates and ("2027-01-06", "lane_date") in dates
    assert ("2026-12-21", "checklist") in dates                               # open line with a date
    assert json.dumps(r)                                                       # it travels as JSON


def test_denied_files_are_never_opened(tmp_path):
    p = tmp_path / "secrets.md"
    p.write_text("- [x] nope", encoding="utf-8")
    assert board._read(p) == ""
    (tmp_path / ".env").write_text("A=1", encoding="utf-8")
    assert board._read(tmp_path / ".env") == ""


def test_chat_lines_are_claudes_own_words_only(tmp_path):
    home = tmp_path / "claude"
    (home / "sessions").mkdir(parents=True)
    proj = home / "projects" / board._slug("C:\\windows\\system32")
    proj.mkdir(parents=True)
    (home / "sessions" / "1.json").write_text(json.dumps({"name": "BOSS rebuild: calendar", "cwd": "C:\\windows\\system32",
                                                          "sessionId": "abc", "status": "busy"}), encoding="utf-8")
    (home / "sessions" / "2.json").write_text(json.dumps({"name": "system32-58", "cwd": "C:\\windows\\system32"}),
                                              encoding="utf-8")
    lines = [{"type": "user", "message": {"content": "pasted: sk_live_abcdefghijklmnop"}},
             {"type": "assistant", "message": {"content": [{"type": "text", "text": "Line one\nLine two\nToken=abc123secret\nLast line"}]}},
             {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {}}]}},
             {"type": "user", "message": {"content": [{"type": "tool_result", "content": "tool output"}]}}]
    (proj / "abc.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    out = board.chats(home, [{"key": "BOSS_REBUILD", "name": "BOSS rebuild (core)"}])
    assert out["_untied"] == 1
    assert out["BOSS_REBUILD"][0]["last"] == ["Line two", "[hidden]", "Last line"]


def test_checklist_drafts_never_count_until_approved(tmp_path):
    """Dec 15: EMPIRE_COMMAND/checklists/<LANE>_CHECKLIST_DRAFT.md stays out of the bars even if a map line names it."""
    d = desk(tmp_path)
    (d / "EMPIRE_COMMAND" / "checklists").mkdir()
    for name in ("WEBSITE_DESIGN_CHECKLIST_DRAFT.md", "WEBSITE_DESIGN_CHECKLIST.md"):
        (d / "EMPIRE_COMMAND" / "checklists" / name).write_text("- [x] **built** · one\n- [ ] **specced** · two\n",
                                                                encoding="utf-8")
    m = d / "EMPIRE_COMMAND" / "EMPIRE_MAP.md"
    draft = m.read_text(encoding="utf-8").replace(
        "### Website design\n- **Folder:** TO BE FILLED IN.\n- **Checklist:** none yet.",
        "### Website design\n- **Folder:** TO BE FILLED IN.\n- **Checklist:** `EMPIRE_COMMAND\checklists\WEBSITE_DESIGN_CHECKLIST_DRAFT.md`")
    m.write_text(draft, encoding="utf-8")
    cfg = {"desktop": str(d), "claude_home": str(tmp_path / "claude")}
    by = {c["key"]: c for c in board.read(cfg, today=TODAY)["lanes"]}
    assert by["WEBSITE_DESIGN"]["no_checklist"] and by["WEBSITE_DESIGN"]["bars"] == []
    m.write_text(draft.replace("_CHECKLIST_DRAFT.md", "_CHECKLIST.md"), encoding="utf-8")      # Dee approved it
    by = {c["key"]: c for c in board.read(cfg, today=TODAY)["lanes"]}
    bar = by["WEBSITE_DESIGN"]["bars"][0]
    assert (bar["total"], bar["live_waiting"], bar["proven"]) == (2, 1, 0)
