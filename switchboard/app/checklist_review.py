"""CHECKLIST DRAFTS IN THE REVIEW ROOM (overnight Stage C, Dee Dec 15).

The Factory lane drafted checklists for the lanes that had none (EMPIRE_COMMAND\\checklists\\<LANE>_CHECKLIST_DRAFT.md).
The Aurora agent reads them (read-only, only while REVIEW is on) and sends their text; this keeps ONE Review room item,
"N checklist drafts to review", that shows each draft in full (so Dee can read them on her phone even with FILE_ROOM
off). If the drafts change while the item waits, the item is updated in place (never a second item). Once Dee has
decided on a set, the same set never comes back; a changed set after a decision is a new item.
Approving records Dee's OK; each lane then renames its draft and names it on its map "Checklist:" line (the status board
counts only approved checklists, never *_DRAFT files). Nothing is renamed or written automatically."""
import hashlib
import re

from psycopg.types.json import Jsonb

from app import activity, approvals, switches

NAME = re.compile(r"^[A-Z0-9_]{2,60}_CHECKLIST_DRAFT\.md$")
MAX_FILES, MAX_CHARS = 20, 60_000
LANES = {"CUSTOMER_LANE": "Customer / sales", "BREA_EXECUTIVE": "Brea Executive", "AVATAR": "Avatar",
         "MARKETING": "Marketing", "WEBSITE_DESIGN": "Website design"}


def _lane(name: str) -> str:
    key = name[: -len("_CHECKLIST_DRAFT.md")]
    return LANES.get(key, key.replace("_", " ").title())


def clean(data: dict) -> tuple[list[dict], str]:
    files = []
    for f in (data or {}).get("files") or []:
        if not isinstance(f, dict):
            continue
        name, text = str(f.get("name") or ""), str(f.get("text") or "")[:MAX_CHARS]
        if NAME.match(name) and text.strip():
            files.append({"name": name, "lane": _lane(name), "path": f"checklists/{name}", "text": text})
        if len(files) >= MAX_FILES:
            break
    files.sort(key=lambda f: f["name"])
    fp = hashlib.sha256("\n".join(f["name"] + "\n" + f["text"] for f in files).encode("utf-8")).hexdigest()
    return files, fp


def _summary(files: list[dict]) -> str:
    def n(f, word):
        return len(re.findall(rf"^- \[[ x]\] \*\*{word}", f["text"], re.M))
    parts = [f"{f['lane']} ({n(f, 'specced')} specced, {n(f, 'built')} built, {n(f, 'proven live')} proven live)"
             for f in files]
    return (f"{len(files)} checklist drafts, one per lane that had none: " + "; ".join(parts) + ". Drafted read-only from "
            "each lane's own specs and handoffs; proven live only where your own click-through is recorded. They are in "
            "EMPIRE_COMMAND\\checklists. Approve = they become those lanes' checklists (each lane renames its draft and "
            "names it on its map line; then the status board counts it). Not now / Reject = they stay drafts and count "
            "for nothing; tell Claude what to change. Each draft ends with a few questions for you.")[:2000]


def receive(conn, data: dict) -> dict:
    if not switches.is_on(conn, "REVIEW"):
        return {"kept": False, "why": "REVIEW off"}
    files, fp = clean(data)
    if not files:
        return {"kept": False, "why": "no drafts"}
    title = f"{len(files)} checklist drafts to review"
    details = {"fingerprint": fp, "where": "EMPIRE_COMMAND\\checklists", "drafts": files}
    open_ = conn.execute("SELECT id, details FROM approvals WHERE subject_type = 'checklist_drafts' AND status IN"
                         " ('pending', 'waiting_tap') ORDER BY id DESC LIMIT 1").fetchone()
    if open_:
        if (open_["details"] or {}).get("fingerprint") == fp:
            return {"kept": True, "item": open_["id"], "changed": False}
        conn.execute("UPDATE approvals SET title = %s, summary = %s, details = %s WHERE id = %s",
                     (title, _summary(files), Jsonb(details), open_["id"]))
        activity.log(conn, "factory", "checklist_drafts.updated", f"approval:{open_['id']}", drafts=len(files))
        return {"kept": True, "item": open_["id"], "changed": True}
    if conn.execute("SELECT 1 FROM approvals WHERE subject_type = 'checklist_drafts' AND details->>'fingerprint' = %s",
                    (fp,)).fetchone():
        return {"kept": False, "why": "already decided"}
    item = approvals.create(conn, "approve", "checklist_drafts", None, title, _summary(files), details,
                            changes_code=False, created_by="factory")
    return {"kept": True, "item": item, "changed": True}


def _decided(conn, row, status) -> None:
    activity.log(conn, "dee", f"checklist_drafts.{status}", f"approval:{row['id']}",
                 drafts=len((row.get("details") or {}).get("drafts") or []))


approvals.HOOKS["checklist_drafts"] = _decided
