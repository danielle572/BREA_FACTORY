"""KEYS AND CONNECTIONS (Dee, Dec 19: outside keys go into the app, never Railway). Switch KEYS_ROOM, born OFF.

- Dee pastes an outside key ONCE on this page. It is sealed straight away (AES-256-GCM, a random 12-byte nonce, the
  slot's name bound in as associated data) and stored; afterwards the page only ever shows "connected" and when.
  No value, no last characters, ever leave the server again: no route returns one, nothing logs one, Brea never sees
  one (none of her tools reach this table).
- The sealing key, KEYS_MASTER_KEY (32 random bytes, base64), is the Factory's own internal setting on Railway, set
  service to service by Claude Code and never shown. It is not an outside key.
- A PIN, set once by Dee (6 to 12 digits, kept only as a scrypt fingerprint), is needed to add, replace or remove a
  key. 5 wrong PINs lock changes for 15 minutes. Every try is logged by slot name only.
- The Factory's code reads a key with get(conn, NAME): the sealed one first, else the old Railway variable of the same
  name, so nothing breaks while keys move over."""
import base64
import hashlib
import hmac
import os
import re
import secrets

from app import activity, switches

SWITCH = "KEYS_ROOM"
# name -> (service, what it is, secret?)  Non-secret ids live here too, so every connection is in one place.
SLOTS = {
    "BUFFER_ACCESS_TOKEN": ("Buffer", "The Buffer API key (publish.buffer.com/settings/api). Posts to @theboss.app.", True),
    "BUFFER_ORGANIZATION_ID": ("Buffer", "Which Buffer organization. Not a secret: Claude Code looks it up.", False),
    "BUFFER_CHANNEL_ID": ("Buffer", "The @theboss.app channel in Buffer. Not a secret: Claude Code looks it up.", False),
}
PIN = re.compile(r"^\d{6,12}$")
MAX_WRONG, LOCK_MIN = 5, 15


class KeysError(Exception):
    def __init__(self, status: int, message: str, wrong_pin: bool = False):
        super().__init__(message)
        self.status, self.message, self.wrong_pin = status, message, wrong_pin


def _master() -> bytes | None:
    raw = os.environ.get("KEYS_MASTER_KEY", "").strip()
    try:
        k = base64.b64decode(raw, validate=True) if raw else b""
    except ValueError:
        return None
    return k if len(k) == 32 else None


def ready() -> bool:
    return _master() is not None


def seal(name: str, value: str) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    k = _master()
    if not k:
        raise KeysError(503, "The page's lock key isn't set up yet.")
    nonce = secrets.token_bytes(12)
    return base64.b64encode(nonce + AESGCM(k).encrypt(nonce, value.encode("utf-8"), name.encode())).decode()


def _open(name: str, sealed: str) -> str | None:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    k = _master()
    if not k:
        return None
    raw = base64.b64decode(sealed)
    try:
        return AESGCM(k).decrypt(raw[:12], raw[12:], name.encode()).decode("utf-8")
    except (InvalidTag, ValueError):
        return None


def get(conn, name: str) -> str:
    """For the Factory's own code only (e.g. the Buffer sender). Never returned by any route."""
    if conn is not None:
        try:
            row = conn.execute("SELECT sealed FROM app_keys WHERE name = %s", (name,)).fetchone()
        except Exception:
            row = None
        if row:
            v = _open(name, row["sealed"])
            if v:
                return v
    return os.environ.get(name, "").strip()


def status(conn) -> dict:
    rows = {r["name"]: r for r in conn.execute("SELECT name, set_at, set_by FROM app_keys").fetchall()}
    pin = conn.execute("SELECT set_at FROM keys_pin WHERE id = 1").fetchone()
    out = []
    for name, (service, what, secret) in SLOTS.items():
        r = rows.get(name)
        out.append({"name": name, "service": service, "what": what, "secret": secret, "connected": bool(r),
                    "set_at": r["set_at"] if r else None,
                    "on_railway_for_now": not r and bool(os.environ.get(name, "").strip())})
    return {"on": switches.is_on(conn, SWITCH), "ready": ready(), "pin_set": bool(pin), "slots": out,
            "locked": _locked(conn)}


def _log(conn, what: str, name: str, ok: bool) -> None:
    conn.execute("INSERT INTO keys_log (what, name, ok) VALUES (%s, %s, %s)", (what, name, ok))
    activity.log(conn, "dee", f"keys.{what}{'' if ok else '_refused'}", f"key:{name}" if name else "keys")


def _fp(pin: str, salt: bytes) -> str:
    return hashlib.scrypt(pin.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32).hex()


def _locked(conn) -> bool:
    return conn.execute("SELECT count(*) AS n FROM keys_log WHERE what = 'pin' AND NOT ok AND at > now() - %s::interval",
                        (f"{LOCK_MIN} minutes",)).fetchone()["n"] >= MAX_WRONG


def set_pin(conn, pin: str) -> None:
    switches.require(conn, SWITCH)
    if conn.execute("SELECT 1 FROM keys_pin WHERE id = 1").fetchone():
        raise KeysError(409, "Your PIN is already set.")
    if not PIN.match(str(pin or "")):
        raise KeysError(400, "Use 6 to 12 digits.")
    salt = secrets.token_bytes(16)
    conn.execute("INSERT INTO keys_pin (id, hash, salt) VALUES (1, %s, %s)", (_fp(pin, salt), salt.hex()))
    _log(conn, "pin_set", "", True)


def _check_pin(conn, pin: str) -> None:
    if _locked(conn):
        raise KeysError(423, f"Too many wrong PINs. Try again in {LOCK_MIN} minutes.")
    row = conn.execute("SELECT hash, salt FROM keys_pin WHERE id = 1").fetchone()
    if not row:
        raise KeysError(409, "Set your PIN first.")
    ok = bool(PIN.match(str(pin or ""))) and hmac.compare_digest(_fp(pin, bytes.fromhex(row["salt"])), row["hash"])
    if not ok:                      # recorded by note_wrong_pin in its own transaction (this one is rolled back)
        raise KeysError(403, "That PIN isn't right.", wrong_pin=True)
    _log(conn, "pin", "", True)


def note_wrong_pin(conn) -> None:
    _log(conn, "pin", "", False)


def put(conn, name: str, value: str, pin: str, who: str = "dee") -> None:
    switches.require(conn, SWITCH)
    if name not in SLOTS:
        raise KeysError(404, "No such connection.")
    value = str(value or "").strip()
    if not value or len(value) > 4000 or any(c in value for c in "\r\n"):
        raise KeysError(400, "Paste the key on its own (one line).")
    _check_pin(conn, pin)
    conn.execute("INSERT INTO app_keys (name, sealed, set_by) VALUES (%s, %s, %s) ON CONFLICT (name) DO UPDATE SET"
                 " sealed = EXCLUDED.sealed, set_at = now(), set_by = EXCLUDED.set_by", (name, seal(name, value), who))
    _log(conn, "saved", name, True)


def put_by_setup(conn, name: str, value: str) -> None:
    """Claude Code's own tools save the NON-secret ids (organization, channel) after a lookup. Never a secret."""
    if name not in SLOTS or SLOTS[name][2]:
        raise KeysError(403, "Only Dee saves secrets, on the page.")
    conn.execute("INSERT INTO app_keys (name, sealed, set_by) VALUES (%s, %s, 'setup') ON CONFLICT (name) DO UPDATE SET"
                 " sealed = EXCLUDED.sealed, set_at = now(), set_by = 'setup'", (name, seal(name, str(value).strip())))
    activity.log(conn, "factory", "keys.saved", f"key:{name}")


def remove(conn, name: str, pin: str) -> None:
    switches.require(conn, SWITCH)
    if name not in SLOTS:
        raise KeysError(404, "No such connection.")
    _check_pin(conn, pin)
    conn.execute("DELETE FROM app_keys WHERE name = %s", (name,))
    _log(conn, "removed", name, True)
