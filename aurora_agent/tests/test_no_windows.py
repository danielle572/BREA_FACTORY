"""The agent runs under pythonw (no console): any console program it starts gets its OWN window unless told not to.
Dee, Dec 14: git.exe windows kept flashing. Every background command must pass CREATE_NO_WINDOW. Launchers
(rooms.py, meant to open a visible window) and avatar scripts (avatar.py, Dee's call) are the only exceptions."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWED = {"rooms.py", "avatar.py"}
STARTERS = {"subprocess": {"run", "Popen", "check_output", "check_call", "call"},
            "asyncio": {"create_subprocess_exec", "create_subprocess_shell"}}         # asyncio.run starts no program


def test_every_background_command_runs_hidden():
    missing = []
    for f in sorted(ROOT.glob("*.py")):
        if f.name in ALLOWED:
            continue
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name) and node.func.attr in STARTERS.get(node.func.value.id, ())
                    and not any(k.arg == "creationflags" for k in node.keywords)):
                missing.append(f"{f.name}:{node.lineno}")
    assert missing == [], f"starts a window: {missing}"
