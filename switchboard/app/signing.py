"""Signed events, the same style as BREA3/app/day/boss_door.py (Stripe-style):
    header  t=<unix>,v1=<hex>[,v1=<hex>]      v1 = HMAC-SHA256(secret, "<t>.<raw body>") lower-case hex
Two v1 values may be sent during a key change; either matching either of our keys is accepted. t must be within
5 minutes of our clock. Every pair is compared in constant time with no early exit."""
import hashlib
import hmac
import time

SKEW = 300
MAX_BODY = 64 * 1024


class BadSignature(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def sign(key: str, t: str, body: bytes) -> str:
    return hmac.new(key.encode(), t.encode() + b"." + body, hashlib.sha256).hexdigest()


def header(t, body: bytes, *keys: str) -> str:
    return f"t={t}," + ",".join(f"v1={sign(k, str(t), body)}" for k in keys)


def check(signature: str | None, body: bytes, keys: list[str], now: float | None = None) -> None:
    if len(body) > MAX_BODY:
        raise BadSignature(413, "too big")
    keys = [k for k in keys if k]
    if not keys:
        raise BadSignature(401, "no secret set on the switchboard yet")
    parts = [p.strip().split("=", 1) for p in (signature or "").split(",") if "=" in p]
    ts = [v for k, v in parts if k == "t"]
    v1s = [v.lower() for k, v in parts if k == "v1"]
    if len(ts) != 1 or not v1s:
        raise BadSignature(401, "unsigned")
    try:
        t = int(ts[0])
    except ValueError:
        raise BadSignature(401, "unsigned")
    if abs((now or time.time()) - t) > SKEW:
        raise BadSignature(401, "too old (or too far ahead)")
    good = False
    for k in keys:
        want = sign(k, str(t), body)
        for got in v1s:
            good |= hmac.compare_digest(want, got)
    if not good:
        raise BadSignature(401, "wrong signature")


def agent_key_ok(key: str | None, want_sha256: str | None) -> bool:
    """The agent's bearer key, checked against its SHA-256 only. Unset hash = every agent refused."""
    if not key or not want_sha256:
        return False
    got = hashlib.sha256(key.encode()).hexdigest()
    return hmac.compare_digest(got, want_sha256.lower())


def bearer(value: str | None) -> str | None:
    if not value or not value.lower().startswith("bearer "):
        return None
    return value[7:].strip() or None
