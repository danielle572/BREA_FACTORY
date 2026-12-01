"""SUPPORT (Service bay): cases on the 4-step ladder. Each business is kept separate: every read and write names one
business, and a case is never visible or changeable under another business.

  1  look & explain
  2  safe fix from a playbook        (the playbook is a DRAFT, inactive: step 2 is refused until Dee activates it)
  3  data change                      -> needs approval (approve)
  4  code change, in this order: investigate -> test_copy -> plan -> approval (critical, with a screen tap) -> build -> verify
A case closes ONLY with proof. Every step tried is logged (case_steps) and in the activity log."""
import json
from pathlib import Path

from app import activity, approvals, switches

PLAYBOOK_FILE = Path(__file__).parent / "support_playbook_DRAFT.json"
STEP4 = ("investigate", "test_copy", "plan", "approval", "build", "verify")
PROOF_MIN = 10


class CaseError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def playbook() -> dict:
    return json.loads(PLAYBOOK_FILE.read_text(encoding="utf-8"))


def _case(conn, case_id: int, business: str, lock: bool = False) -> dict:
    row = conn.execute("SELECT * FROM cases WHERE id = %s AND business = %s" + (" FOR UPDATE" if lock else ""),
                       (case_id, business)).fetchone()
    if not row:
        raise CaseError(404, "No such case for this business.")       # never reveals another business's case
    return row


def _step(conn, case: dict, step: int, stage: str, action: str, result: str, actor: str) -> None:
    conn.execute("INSERT INTO case_steps (case_id, business, step, stage, action, result, actor)"
                 " VALUES (%s, %s, %s, %s, %s, %s, %s)",
                 (case["id"], case["business"], step, stage, action[:2000], result[:4000], actor))
    activity.log(conn, actor, "case.step", f"case:{case['id']}", business=case["business"], step=step, stage=stage)


def open_case(conn, business: str, platform: str, reporter: str, title: str, actor: str) -> dict:
    switches.require(conn, "SUPPORT")
    business, platform, reporter, title = (x.strip()[:200] for x in (business, platform, reporter, title))
    if not (business and platform and reporter and title):
        raise CaseError(400, "Business, platform, reporter and what's wrong are all needed.")
    case = conn.execute("INSERT INTO cases (business, platform, reporter, title) VALUES (%s, %s, %s, %s) RETURNING *",
                        (business, platform, reporter, title)).fetchone()
    _step(conn, case, 1, "opened", "Case opened", title, actor)
    return case


def add_step(conn, case_id: int, business: str, step: int, stage: str, action: str, result: str, actor: str) -> dict:
    switches.require(conn, "SUPPORT")
    case = _case(conn, case_id, business, lock=True)
    if case["status"] == "closed":
        raise CaseError(409, "This case is closed.")
    if step not in (1, 2, 3, 4):
        raise CaseError(400, "Steps are 1 to 4.")
    if step == 2:
        pb = playbook()
        if not pb.get("active"):
            raise CaseError(409, "The safe-fix playbook is a DRAFT that needs Dee's review. Step 2 is off until then.")
    if step == 3:
        aid = approvals.create(conn, "approve", "case_step", case_id, f"Data change for case {case_id}",
                               f"Support case {case_id} ({business}, {case['platform']}) needs a data change: {action}",
                               {"business": business, "action": action}, changes_code=False, created_by="factory")
        conn.execute("UPDATE cases SET step = 3, status = 'waiting_approval' WHERE id = %s", (case_id,))
        _step(conn, case, 3, "approval", action, f"waiting for approval {aid}", actor)
        return {"approval_id": aid}
    if step == 4:
        if stage not in STEP4:
            raise CaseError(400, "Step 4 stages: " + " -> ".join(STEP4))
        done = {r["stage"] for r in conn.execute("SELECT stage FROM case_steps WHERE case_id = %s AND step = 4",
                                                 (case_id,)).fetchall()}
        want = next((s for s in STEP4 if s not in done), None)
        if want is None:
            raise CaseError(409, "Step 4 is complete. Close the case with proof.")
        if stage != want:
            raise CaseError(409, f"Step 4 goes in order. Next is: {want}.")
        if stage == "build":
            ok = conn.execute("SELECT 1 FROM approvals WHERE subject_type = 'case_code' AND subject_id = %s"
                              " AND status = 'approved'", (case_id,)).fetchone()
            if not ok:
                raise CaseError(409, "The code change isn't approved yet.")
        if stage == "approval":
            plan = case["plan"] or action
            aid = approvals.create(conn, "critical", "case_code", case_id, f"Code change for case {case_id}",
                                   f"Support case {case_id} ({business}) needs a code change. Plan: {plan}",
                                   {"business": business, "plan": plan}, changes_code=True, created_by="factory")
            conn.execute("UPDATE cases SET step = 4, status = 'waiting_approval' WHERE id = %s", (case_id,))
            _step(conn, case, 4, stage, action, f"waiting for approval {aid}", actor)
            return {"approval_id": aid}
        if stage == "plan":
            conn.execute("UPDATE cases SET plan = %s WHERE id = %s", (action[:4000], case_id))
    conn.execute("UPDATE cases SET step = greatest(step, %s) WHERE id = %s", (step, case_id))
    _step(conn, case, step, stage, action, result, actor)
    return {"ok": True}


def _case_hook(conn, approval_row, status):
    case = conn.execute("SELECT * FROM cases WHERE id = %s", (approval_row["subject_id"],)).fetchone()
    if not case:
        return
    conn.execute("UPDATE cases SET status = 'open' WHERE id = %s AND status = 'waiting_approval'", (case["id"],))
    _step(conn, case, case["step"], "approval", f"Approval {approval_row['id']} {status}", status, "dee")


approvals.HOOKS["case_step"] = _case_hook
approvals.HOOKS["case_code"] = _case_hook


def close(conn, case_id: int, business: str, proof: str, actor: str) -> None:
    switches.require(conn, "SUPPORT")
    case = _case(conn, case_id, business, lock=True)
    proof = (proof or "").strip()
    if len(proof) < PROOF_MIN:
        raise CaseError(400, "A case closes only with proof (what was checked, and how it shows it's fixed).")
    if case["status"] == "waiting_approval":
        raise CaseError(409, "This case is waiting for an approval.")
    conn.execute("UPDATE cases SET status = 'closed', proof = %s, closed_at = now() WHERE id = %s", (proof, case_id))
    _step(conn, case, case["step"], "closed", "Case closed", proof, actor)


def businesses(conn) -> list[str]:
    return [r["business"] for r in conn.execute("SELECT DISTINCT business FROM cases ORDER BY business").fetchall()]


def cases(conn, business: str) -> list[dict]:
    rows = conn.execute("SELECT * FROM cases WHERE business = %s ORDER BY status = 'closed', id DESC", (business,)).fetchall()
    for r in rows:
        r["steps"] = conn.execute("SELECT at, step, stage, action, result, actor FROM case_steps"
                                  " WHERE case_id = %s AND business = %s ORDER BY id", (r["id"], business)).fetchall()
    return rows
