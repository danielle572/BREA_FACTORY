"""Owner-only sign-in. Dee's password is checked against OWNER_PASSWORD_HASH (scrypt, made by
tools/make_owner_hash.py which Dee runs herself). A signed, http-only session cookie lasts 12 hours.
Wrong passwords are slowed down per visitor. Nothing about the password is ever logged."""
import base64
import hashlib
import hmac
import threading
import time

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

COOKIE = "sb_session"
MAX_AGE = 12 * 3600
OWNER = "dee"


def make_hash(password: str, salt: bytes, n: int = 2 ** 15, r: int = 8, p: int = 1) -> str:
    dk = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=128 * 1024 * 1024, dklen=32)
    b = lambda x: base64.b64encode(x).decode()
    return f"scrypt${n}${r}${p}${b(salt)}${b(dk)}"


def password_ok(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt, want = stored.split("$")
        if algo != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p),
                            maxmem=128 * 1024 * 1024, dklen=32)
        return hmac.compare_digest(dk, base64.b64decode(want))
    except (ValueError, TypeError):
        return False


class Tries:
    """At most 5 wrong passwords per visitor per 15 minutes."""
    def __init__(self, most=5, window=900):
        self.most, self.window, self.lock, self.seen = most, window, threading.Lock(), {}

    def allowed(self, who: str) -> bool:
        now = time.time()
        with self.lock:
            hits = [t for t in self.seen.get(who, []) if now - t < self.window]
            self.seen[who] = hits
            return len(hits) < self.most

    def failed(self, who: str):
        with self.lock:
            self.seen.setdefault(who, []).append(time.time())


def serializer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt="factory-switchboard-session")


def session_cookie(secret: str) -> str:
    return serializer(secret).dumps({"who": OWNER})


def owner_of(request: Request) -> str | None:
    cfg = request.app.state.cfg
    token = request.cookies.get(COOKIE)
    if not token or not cfg.session_secret:
        return None
    try:
        data = serializer(cfg.session_secret).loads(token, max_age=MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    return OWNER if data.get("who") == OWNER else None


def require_owner(request: Request) -> str:
    who = owner_of(request)
    if not who:
        raise HTTPException(401, "Please sign in")
    return who
