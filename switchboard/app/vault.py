"""VAULT: client-side encryption only. The browser derives a key from Dee's PIN + passphrase (PBKDF2-SHA-256,
>= 600,000 iterations, random 16-byte salt) and encrypts with AES-GCM-256 (random 12-byte IV). The switchboard
stores the envelope and nothing else: it refuses any field that isn't part of the envelope, so plaintext (a label,
a note, a password) can't be stored by mistake. Never logged (only "vault item #n saved"), never sent to any AI,
never readable by the agent or benches (no agent frame and no bench path reaches this table)."""
import base64
import binascii

from psycopg.types.json import Jsonb

from app import activity, switches

FIELDS = {"v", "kdf", "iter", "salt", "iv", "ct"}
MIN_ITER = 600_000
MAX_CT = 64 * 1024


class VaultError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def _b64(value, name: str, exact: int | None = None, least: int = 1) -> bytes:
    if not isinstance(value, str):
        raise VaultError(400, f"{name} must be base64")
    try:
        raw = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise VaultError(400, f"{name} must be base64")
    if exact is not None and len(raw) != exact:
        raise VaultError(400, f"{name} has the wrong length")
    if len(raw) < least:
        raise VaultError(400, f"{name} is too short")
    return raw


def check_envelope(env) -> dict:
    if not isinstance(env, dict) or set(env) != FIELDS:
        raise VaultError(400, "Only the encrypted envelope {v, kdf, iter, salt, iv, ct} is accepted. Nothing else is stored.")
    if env["v"] != 1 or env["kdf"] != "PBKDF2-SHA256":
        raise VaultError(400, "Unknown envelope version")
    if not isinstance(env["iter"], int) or env["iter"] < MIN_ITER:
        raise VaultError(400, f"The key must be derived with at least {MIN_ITER} iterations")
    _b64(env["salt"], "salt", exact=16)
    _b64(env["iv"], "iv", exact=12)
    ct = _b64(env["ct"], "ct", least=17)              # AES-GCM: at least 1 byte + the 16-byte tag
    if len(ct) > MAX_CT:
        raise VaultError(413, "Too big for the vault")
    return {k: env[k] for k in sorted(FIELDS)}


def save(conn, env, actor: str, item_id: int | None = None) -> int:
    switches.require(conn, "VAULT")
    clean = check_envelope(env)
    if item_id:
        n = conn.execute("UPDATE vault_items SET envelope = %s, updated_at = now() WHERE id = %s", (Jsonb(clean), item_id)
                         ).rowcount
        if not n:
            raise VaultError(404, "No such item")
    else:
        item_id = conn.execute("INSERT INTO vault_items (envelope) VALUES (%s) RETURNING id", (Jsonb(clean),)
                               ).fetchone()["id"]
    activity.log(conn, actor, "vault.saved", f"vault:{item_id}")
    return item_id


def items(conn) -> list[dict]:
    switches.require(conn, "VAULT")
    return conn.execute("SELECT id, envelope, updated_at FROM vault_items ORDER BY id").fetchall()


def delete(conn, item_id: int, actor: str) -> None:
    switches.require(conn, "VAULT")
    conn.execute("DELETE FROM vault_items WHERE id = %s", (item_id,))
    activity.log(conn, actor, "vault.deleted", f"vault:{item_id}")
