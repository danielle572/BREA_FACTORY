"""Stands in for Claude Code in tests (no real Claude, no network). Prints stream-json like `claude -p
--output-format stream-json --verbose`, and writes the artifact named in the prompt's EXPECTED_ARTIFACT line.
FAKE_SLOW=1 makes it pause between steps (for Pause / Park / Stop tests). It records the args it got."""
import json
import os
import re
import sys
import time
from pathlib import Path

prompt = sys.stdin.read()
Path("fake_claude_args.json").write_text(json.dumps(sys.argv[1:]))
slow = float(os.environ.get("FAKE_SLOW", "0"))
sid = "sess-" + ("resumed" if "--resume" in sys.argv else "fresh00")


def say(obj):
    print(json.dumps(obj), flush=True)


say({"type": "system", "subtype": "init", "session_id": sid})
say({"type": "assistant", "session_id": sid, "message": {"content": [{"type": "text", "text": "Working on it."}]}})
for step in range(3):
    say({"type": "assistant", "session_id": sid,
         "message": {"content": [{"type": "tool_use", "name": "Write", "input": {"file_path": f"step{step}.txt"}}]}})
    time.sleep(slow)
    say({"type": "user", "session_id": sid, "message": {"content": [{"type": "tool_result"}]}})
m = re.search(r"EXPECTED_ARTIFACT:\s*(.+)", prompt)
if m and "NO_WRITE" not in prompt:
    p = Path(m.group(1).strip())
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("made by fake claude")
say({"type": "result", "session_id": sid, "result": "Done.\nPREVIEW: http://127.0.0.1:8770/x\n"})
