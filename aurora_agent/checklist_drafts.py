"""Checklist DRAFTS for the Review room (overnight Stage C, Dee Dec 15). Read-only.

Reads EMPIRE_COMMAND\\checklists\\*_CHECKLIST_DRAFT.md and hands their text to the Factory, which keeps ONE Review room
item, "N checklist drafts to review", showing each draft in full. Only while REVIEW is on. Never writes anything.
The status board never counts these (board.is_draft)."""
import hashlib
from pathlib import Path

import denylist

EVERY_S = 15 * 60
MAX_FILES, MAX_CHARS = 20, 60_000


def read(cfg) -> dict:
    folder = Path(cfg.get("desktop", Path.home() / "Desktop")) / "EMPIRE_COMMAND" / "checklists"
    files = []
    if folder.is_dir():
        for p in sorted(folder.glob("*_CHECKLIST_DRAFT.md"))[:MAX_FILES]:
            if denylist.denied_name(p.name):
                continue
            try:
                text = p.read_text(encoding="utf-8")[:MAX_CHARS]
            except (OSError, UnicodeDecodeError):
                continue
            files.append({"name": p.name, "path": f"checklists/{p.name}", "text": text})
    fp = hashlib.sha256("\n".join(f["name"] + "\n" + f["text"] for f in files).encode("utf-8")).hexdigest()
    return {"files": files, "fingerprint": fp}
