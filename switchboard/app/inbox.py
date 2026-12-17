"""ONE REVIEW ROOM INBOX (Stage 1, Dee Dec 13): the old Approval desk is merged into the Review room. Everything that
waits for Dee is here: approvals (launchers, case steps, Brea's drafts, items from other lanes' signed doors) and
finished bench jobs. Voice read-back (through Brea 3) still works for approvals; anything that changes code still
needs her tap on screen. Each item has a link that opens exactly that item: /r/a<id> (approval) or /r/j<id> (job)."""
from app import approvals, benches, brea_explain, switches


def link(kind: str, item_id: int) -> str:
    return f"/r/{'a' if kind == 'approval' else 'j'}{int(item_id)}"


def items(conn) -> list[dict]:
    out = []
    for a in approvals.pending(conn):
        out.append({"kind": "approval", "id": a["id"], "title": a["title"], "summary": a["summary"],
                    "from": a.get("from_lane") or a["created_by"], "changes_code": a["changes_code"],
                    "status": a["status"], "at": a["created_at"], "link": link("approval", a["id"]), "approval": a,
                    "explain": brea_explain.item(a) if switches.is_on(conn, "BREA_SEES_ALL") else None})
    if switches.is_on(conn, "BENCHES"):
        for j in benches.board(conn)["review"]:
            out.append({"kind": "job", "id": j["id"], "title": j["title"], "summary": (j.get("report") or "")[:300],
                        "from": j.get("lane_name") or j.get("lane"), "changes_code": True, "status": j["status"],
                        "at": j.get("finished_at") or j.get("created_at"), "link": link("job", j["id"]), "job": j})
    return out


def recent(conn) -> list[dict]:
    return conn.execute("SELECT id, title, status, channel, confirmation_text, decided_at, from_lane FROM approvals"
                        " WHERE status IN ('approved', 'rejected') ORDER BY decided_at DESC LIMIT 30").fetchall()
