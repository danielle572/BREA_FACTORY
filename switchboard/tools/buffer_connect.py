"""Connecting Buffer, run ON THE ONLINE FACTORY (CONNECT_BUFFER_CHECKLIST.html steps 6 and 8), so the key stays on
Railway and is never on this computer, in a chat or in a log. Claude Code runs it with `railway ssh` inside /app.

    python tools/buffer_connect.py ids                 step 6: organizations and channels (names and ids only)
    python tools/buffer_connect.py draft-test [post]   step 8: ONE approved post sent as a DRAFT (never published)
    python tools/buffer_connect.py delete <buffer id>  step 8: delete that draft after Dee has looked at it

Never prints the key. Works with MARKETING_BUFFER off (nothing here publishes or changes the posting queue)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx  # noqa: E402

from app import buffer  # noqa: E402
from app.db import Database  # noqa: E402


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("ids", "draft-test", "delete"):
        print(__doc__)
        return 2
    k = buffer.keys()
    if not k["token"]:
        print("BUFFER_ACCESS_TOKEN isn't set on Railway yet (step 5).")
        return 1
    with httpx.Client(timeout=60) as client:
        if argv[0] == "ids":
            try:
                orgs = buffer.find_ids(client, k["token"])
            except Exception as e:  # noqa: BLE001 - plain words for the step
                print(f"Buffer refused: {e}")
                return 1
            for o in orgs:
                print(f"ORGANIZATION  {o.get('name')!s:30}  id={o.get('id')}")
                for c in o.get("channels") or []:
                    print(f"   channel    {c.get('service')!s:10} {c.get('name')!s:24}  id={c.get('id')}")
            if not orgs:
                print("No organizations came back.")
            return 0
        if argv[0] == "delete":
            if len(argv) < 2:
                print("Which Buffer post id?")
                return 2
            ok, what = buffer.delete_post(client, k["token"], argv[1])
            print(f"DELETED {what}" if ok else f"NOT DELETED: {what} (delete the draft in Buffer by hand)")
            return 0 if ok else 1
        db = Database(os.environ.get("DATABASE_URL", ""))
        db.open()
        try:
            res = buffer.draft_test(db, client, int(argv[1]) if len(argv) > 1 else None)
        finally:
            db.close()
        if res["ok"]:
            print(f"DRAFT MADE  buffer id={res['draft_id']}  (Factory post {res['post_id']}, {res['type']}, "
                  f"files: {', '.join(res['assets'])})")
            return 0
        print(f"NO DRAFT: {res['why']}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
