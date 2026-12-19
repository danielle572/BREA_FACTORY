"""Connecting Buffer, run ON THE ONLINE FACTORY (CONNECT_BUFFER_CHECKLIST.html steps 6 and 8), so the key stays inside
the Factory and is never on this computer, in a chat or in a log. Claude Code runs it with `railway ssh` inside /app.

    python tools/buffer_connect.py ids [--save]        step 6: organizations and channels (names and ids only);
                                                       --save puts the @theboss.app channel and its organization into
                                                       Keys and connections (ids, not secrets)
    python tools/buffer_connect.py draft-test [post]   step 8: ONE approved post sent as a DRAFT (never published)
    python tools/buffer_connect.py delete <buffer id>  step 8: delete that draft after Dee has looked at it

Never prints the key. Works with MARKETING_BUFFER off (nothing here publishes or changes the posting queue).
The key comes from Keys and connections (Dee pastes it there, Dec 19), else the old Railway name."""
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
    db = Database(os.environ.get("DATABASE_URL", ""))
    db.open()
    try:
        with db.connection() as conn:
            k = buffer.keys(conn)
        if not k["token"]:
            print("The Buffer key isn't in Keys and connections yet (step 5).")
            return 1
        return _run(argv, db, k)
    finally:
        db.close()


def _run(argv, db, k) -> int:
    with httpx.Client(timeout=60) as client:
        if argv[0] == "ids":
            try:
                orgs = buffer.find_ids(client, k["token"])
            except Exception as e:  # noqa: BLE001 - plain words for the step
                print(f"Buffer refused: {e}")
                return 1
            pick = None
            for o in orgs:
                print(f"ORGANIZATION  {o.get('name')!s:30}  id={o.get('id')}")
                for c in o.get("channels") or []:
                    print(f"   channel    {c.get('service')!s:10} {c.get('name')!s:24}  id={c.get('id')}")
                    if c.get("service") == "instagram" and str(c.get("name") or "").lstrip("@").lower() == "theboss.app":
                        pick = (o.get("id"), c.get("id"))
            if not orgs:
                print("No organizations came back.")
            if "--save" in argv:
                if not pick:
                    print("NOT SAVED: no Instagram channel named theboss.app came back.")
                    return 1
                from app import keys_room
                with db.connection() as conn:
                    keys_room.put_by_setup(conn, "BUFFER_ORGANIZATION_ID", pick[0])
                    keys_room.put_by_setup(conn, "BUFFER_CHANNEL_ID", pick[1])
                print("SAVED to Keys and connections: the theboss.app channel and its organization.")
            return 0
        if argv[0] == "delete":
            if len(argv) < 2:
                print("Which Buffer post id?")
                return 2
            ok, what = buffer.delete_post(client, k["token"], argv[1])
            print(f"DELETED {what}" if ok else f"NOT DELETED: {what} (delete the draft in Buffer by hand)")
            return 0 if ok else 1
        res = buffer.draft_test(db, client, int(argv[1]) if len(argv) > 1 else None)
        if res["ok"]:
            print(f"DRAFT MADE  buffer id={res['draft_id']}  (Factory post {res['post_id']}, {res['type']}, "
                  f"files: {', '.join(res['assets'])})")
            return 0
        print(f"NO DRAFT: {res['why']}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
