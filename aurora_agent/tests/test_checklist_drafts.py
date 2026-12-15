"""Overnight Stage C: the agent reads ONLY EMPIRE_COMMAND/checklists/*_CHECKLIST_DRAFT.md, read-only."""
import checklist_drafts


def test_reads_only_drafts(tmp_path):
    f = tmp_path / "EMPIRE_COMMAND" / "checklists"
    f.mkdir(parents=True)
    (f / "AVATAR_CHECKLIST_DRAFT.md").write_text("- [ ] one\n", encoding="utf-8")
    (f / "AVATAR_CHECKLIST.md").write_text("approved, not a draft\n", encoding="utf-8")
    (f / "notes.txt").write_text("no\n", encoding="utf-8")
    out = checklist_drafts.read({"desktop": str(tmp_path)})
    assert [x["name"] for x in out["files"]] == ["AVATAR_CHECKLIST_DRAFT.md"] and len(out["fingerprint"]) == 64
    assert checklist_drafts.read({"desktop": str(tmp_path / "none")})["files"] == []
