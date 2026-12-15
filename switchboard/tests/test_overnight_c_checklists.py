"""Overnight Stage C (Dee, Dec 15): ONE Review room item for the checklist drafts, showing each in full; updated in place;
never repeated once decided; nothing while REVIEW is off."""
from app import approvals, checklist_review
from tests.conftest import turn_on

DRAFT = "- [x] **proven live** · a\n- [x] **built** · b\n- [ ] **specced** · c\n"


def data(*names, extra=""):
    return {"files": [{"name": n, "text": DRAFT + extra} for n in names]}


FIVE = ("CUSTOMER_LANE_CHECKLIST_DRAFT.md", "BREA_EXECUTIVE_CHECKLIST_DRAFT.md", "AVATAR_CHECKLIST_DRAFT.md",
        "MARKETING_CHECKLIST_DRAFT.md", "WEBSITE_DESIGN_CHECKLIST_DRAFT.md")


def items(c):
    return c.execute("SELECT * FROM approvals WHERE subject_type = 'checklist_drafts' ORDER BY id").fetchall()


def test_review_off_keeps_nothing(db):
    with db.connection() as c:
        assert checklist_review.receive(c, data(*FIVE))["kept"] is False and items(c) == []


def test_one_item_with_all_five_updated_in_place(db):
    turn_on(db, "REVIEW")
    with db.connection() as c:
        first = checklist_review.receive(c, data(*FIVE))
        again = checklist_review.receive(c, data(*FIVE))
        changed = checklist_review.receive(c, data(*FIVE, extra="- [ ] **specced** · d\n"))
        rows = items(c)
    assert first["kept"] and not again["changed"] and changed["changed"] and len(rows) == 1
    it = rows[0]
    assert it["title"] == "5 checklist drafts to review" and it["status"] == "pending"
    assert [d["lane"] for d in it["details"]["drafts"]] == ["Avatar", "Brea Executive", "Customer / sales", "Marketing",
                                                            "Website design"]
    assert "Customer / sales (2 specced, 1 built, 1 proven live)" in it["summary"]
    assert "status board" in it["summary"] and it["changes_code"] is False


def test_bad_names_are_dropped_and_a_decided_set_never_comes_back(db):
    turn_on(db, "REVIEW")
    with db.connection() as c:
        checklist_review.receive(c, data(*FIVE, "../SECRET.md", "notes.md"))
        it = items(c)[0]
        assert len(it["details"]["drafts"]) == 5
        approvals.decide(c, it["id"], "approve", "screen", "dee")
        assert checklist_review.receive(c, data(*FIVE))["kept"] is False                  # same set: decided
        assert checklist_review.receive(c, data(*FIVE, extra="x\n"))["kept"] is True       # changed set: new item
        assert len(items(c)) == 2
