"""FILE ROOM hard-deny list (copy of switchboard/app/denylist.py; keep both the same). The agent checks first, on disk;
switchboard checks again before relaying anything). A path is denied when ANY part of it matches."""
import fnmatch

DENY = (
    ".env", ".env.*", "*.env", "*.key", "*key*", "*secret*", "*token*", "*.pem", "*credential*",
    "boss_*_keys*", "*_logins*", "*sign_in*", "*_setup_link*", "*_key_sha256*",
    "*.p12", "*.pfx", "id_rsa*", "id_ed25519*",
)
HIDDEN = (".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache")


def denied_name(name: str) -> bool:
    n = name.strip().lower()
    return any(fnmatch.fnmatchcase(n, pat) for pat in DENY)


def denied_path(rel: str) -> bool:
    parts = [p for p in rel.replace("\\", "/").split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts):
        return True
    return any(denied_name(p) or p.lower() in HIDDEN for p in parts)
