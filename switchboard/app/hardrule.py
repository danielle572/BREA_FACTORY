"""HARD RULE, copied from brea_factory.py (_FORBIDDEN + is_forbidden, lines 97-146), unchanged in spirit:
anything that names a .env / key / credential file is refused before it can be queued, approved or run."""
import json
import re

FORBIDDEN = [
    r"\.env(\.|$|\b)",
    r"\.env\.example",
    r"api[_\-]?key",
    r"secret[_\-]?key",
    r"private[_\-]?key",
    r"access[_\-]?token",
    r"bearer[_\-]?token",
    r"auth[_\-]?token",
    r"\bpassword\b",
    r"credentials?\b",
    r"\.pem\b",
    r"\.p12\b",
    r"\.pfx\b",
    r"id_rsa",
    r"id_ed25519",
    r"\.aws/credentials",
    r"pat[a-z0-9]{14}\.",
    r"start_factory\.bat",
]


def is_forbidden(*things) -> tuple[bool, str]:
    text = json.dumps(things, default=str).lower()
    for pattern in FORBIDDEN:
        if re.search(pattern, text, re.IGNORECASE):
            return True, (f"HARD RULE: refers to a forbidden pattern ('{pattern}'). The Factory never reads, writes "
                          "or touches .env, key or credential files, and never runs Start_Factory.bat.")
    return False, ""
