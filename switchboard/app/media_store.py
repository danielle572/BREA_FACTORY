"""VIDEO POSTS FROM THE ONLINE FACTORY (overnight Stage B, Dee Dec 15).

The whole Brea videos live on the Aurora. When a saved post uses a PINNED video (marketing_content.VIDEOS, pinned by
SHA-256), the Factory asks the Aurora agent for that exact file over its existing link, and keeps it on the media
volume (MEDIA_DIR, a Railway volume) as <sha256><ext>. Rules:
  - only whole files, only files a saved post version points to, only while MARKETING is on (Dee's switch);
  - never edited, never cut: bytes are written as they arrive and the finished file is checked against the pinned
    SHA-256 and size; a file that doesn't match is deleted and never kept;
  - the agent checks too: it sends a file only if its fingerprint still matches the pin, from its own allowed folders;
    if the Aurora's copy changed, it says so and the post is HELD (media_problems), never sent;
  - the preview plays it from the volume, and Buffer (MARKETING_BUFFER, still OFF) can attach it through the signed
    /m/<sha> link. A stored copy is re-checked against its fingerprint every time it is served or checked.
DESIGN-SILENT CHOICES: no new switch (it is part of MARKETING, which Dee controls); asked again after 10 minutes if no
answer, after 1 hour if the Aurora refused; one upload at a time; 1 MB pieces; at most 300 MB a file."""
import base64
import hashlib
import os
import re
from pathlib import Path

from app import activity, switches

MAX_BYTES = 300 * 1024 * 1024
ASK_AGAIN_MIN, REFUSED_AGAIN_MIN, STALE_MIN = 10, 60, 30
EXTS = {".mp4", ".mov", ".m4v"}
SHA = re.compile(r"^[0-9a-f]{64}$")
WHY = {"changed": "The video on the Aurora no longer matches its pinned fingerprint, so posts using it are held.",
       "missing": "The video isn't on the Aurora where it was pinned, so posts using it are held.",
       "not_allowed": "The Aurora agent wouldn't send that file (it isn't in its allowed video folders).",
       "damaged": "The upload arrived damaged (fingerprint or size didn't match), so it was thrown away.",
       "too_big": "The file is bigger than the Factory takes (300 MB).",
       "off": "MARKETING was switched off during the upload."}


def media_dir() -> Path | None:
    d = os.environ.get("MEDIA_DIR", "").strip()
    return Path(d) if d else None


def _ext(path: str) -> str:
    e = os.path.splitext(str(path or ""))[1].lower()
    return e if e in EXTS else ".mp4"


def stored_path(sha: str, ext: str = ".mp4") -> Path | None:
    d = media_dir()
    return (d / f"{sha}{ext if ext in EXTS else '.mp4'}") if (d and SHA.match(sha or "")) else None


def find(m: dict) -> str | None:
    """The path of a file matching this media item's pin: the original (on the Aurora itself), else the Factory's copy."""
    from app.marketing import file_sha256
    sha = m.get("sha256") or ""
    if m.get("path") and file_sha256(m["path"]) == sha:
        return m["path"]
    p = stored_path(sha, _ext(m.get("path")))
    if p and p.is_file() and file_sha256(str(p)) == sha:
        return str(p)
    return None


def problem(conn, m: dict) -> str:
    """Why a pinned video can't be used here right now (plain words)."""
    row = None
    if conn is not None:
        row = conn.execute("SELECT state, why FROM media_store WHERE sha256 = %s", (m.get("sha256") or "",)).fetchone()
    if row and row["state"] == "refused" and row["why"]:
        return row["why"]
    if m.get("path") and os.path.isfile(m["path"]):
        return "The video has changed since it was pinned (its fingerprint no longer matches), so posts using it are held."
    return "The video isn't on the Factory yet (the Aurora agent uploads the whole pinned file when it's online)."


def wanted(conn) -> list[dict]:
    """Pinned videos that saved post versions use and the Factory can't find yet."""
    rows = conn.execute("SELECT DISTINCT m->>'sha256' AS sha, m->>'path' AS path, m->>'ref' AS ref"
                        " FROM mkt_versions, jsonb_array_elements(media) m WHERE m->>'kind' = 'video'"
                        " ORDER BY ref, sha").fetchall()
    return [r for r in rows if SHA.match(r["sha"] or "") and not find({"sha256": r["sha"], "path": r["path"]})]


def next_ask(conn) -> dict | None:
    """The next media_want frame for the agent, or None. MARKETING off or no volume = never asks."""
    if media_dir() is None or not switches.is_on(conn, "MARKETING"):
        return None
    for r in wanted(conn):
        row = conn.execute("SELECT state, asked_at FROM media_store WHERE sha256 = %s", (r["sha"],)).fetchone()
        wait = REFUSED_AGAIN_MIN if row and row["state"] == "refused" else ASK_AGAIN_MIN
        due = conn.execute("SELECT %s::timestamptz IS NULL OR %s::timestamptz < now() - make_interval(mins => %s) AS due",
                           (row and row["asked_at"], row and row["asked_at"], wait)).fetchone()["due"]
        if not due:
            continue
        conn.execute("INSERT INTO media_store (sha256, ref, ext, state, asked_at) VALUES (%s, %s, %s, 'asked', now())"
                     " ON CONFLICT (sha256) DO UPDATE SET state = 'asked', asked_at = now(), why = ''",
                     (r["sha"], (r["ref"] or "")[:40], _ext(r["path"])))
        return {"t": "media_want", "sha256": r["sha"], "path": r["path"], "ref": r["ref"] or ""}
    return None


def status(conn) -> list[dict]:
    return conn.execute("SELECT sha256, ref, state, why, bytes, asked_at, done_at FROM media_store ORDER BY ref").fetchall()


class Intake:
    """One upload at a time, in order, straight to a .part file; kept only if the whole file matches its pin."""

    def __init__(self):
        self.sha, self.ext, self.next_i, self.size, self.fh, self.part = None, ".mp4", 0, 0, None, None

    def _drop(self):
        if self.fh:
            self.fh.close()
        if self.part and self.part.exists():
            self.part.unlink()
        self.sha, self.next_i, self.size, self.fh, self.part = None, 0, 0, None, None

    def _refuse(self, conn, sha: str, code: str) -> dict:
        conn.execute("UPDATE media_store SET state = 'refused', why = %s, done_at = now() WHERE sha256 = %s",
                     (WHY.get(code, WHY["damaged"]), sha))
        activity.log(conn, "agent", "marketing.video_refused", f"media:{sha[:12]}", why=code)
        return {"ok": False, "why": code}

    def chunk(self, conn, f: dict) -> dict:
        sha, i = str(f.get("sha256") or ""), f.get("i")
        if not isinstance(i, int):
            return {"ok": False, "why": "bad"}
        if i == 0:
            self._drop()
            row = conn.execute("SELECT ext FROM media_store WHERE sha256 = %s AND state = 'asked' AND asked_at >"
                               " now() - make_interval(mins => %s)", (sha, STALE_MIN)).fetchone()
            if not row or media_dir() is None:
                return {"ok": False, "why": "not_asked"}           # only files the Factory asked for
            if not switches.is_on(conn, "MARKETING"):
                return self._refuse(conn, sha, "off")
            media_dir().mkdir(parents=True, exist_ok=True)
            self.sha, self.ext = sha, row["ext"]
            self.part = media_dir() / f"{sha}.part"
            self.fh = open(self.part, "wb")
        if sha != self.sha or i != self.next_i:
            self._drop()
            return {"ok": False, "why": "out_of_order"}
        try:
            data = base64.b64decode(str(f.get("data") or ""), validate=True)
        except (ValueError, TypeError):
            self._drop()
            return self._refuse(conn, sha, "damaged")
        self.size += len(data)
        if self.size > MAX_BYTES:
            self._drop()
            return self._refuse(conn, sha, "too_big")
        self.fh.write(data)
        self.next_i += 1
        return {"ok": True}

    def done(self, conn, f: dict) -> dict:
        sha = str(f.get("sha256") or "")
        if sha != self.sha or self.fh is None:
            return {"ok": False, "why": "not_started"}
        self.fh.close()
        self.fh = None
        h = hashlib.sha256()
        with open(self.part, "rb") as r:
            for piece in iter(lambda: r.read(1 << 20), b""):
                h.update(piece)
        if h.hexdigest() != sha or self.size != int(f.get("bytes") or -1):
            self._drop()
            return self._refuse(conn, sha, "damaged")
        final = stored_path(sha, self.ext)
        os.replace(self.part, final)
        conn.execute("UPDATE media_store SET state = 'uploaded', why = '', bytes = %s, done_at = now() WHERE sha256 = %s",
                     (self.size, sha))
        activity.log(conn, "agent", "marketing.video_uploaded", f"media:{sha[:12]}", bytes=self.size)
        self.sha, self.next_i, self.size, self.part = None, 0, 0, None
        return {"ok": True, "stored": True}

    def refused(self, conn, f: dict) -> dict:
        sha, code = str(f.get("sha256") or ""), str(f.get("why") or "")
        if self.sha == sha:
            self._drop()
        if not conn.execute("SELECT 1 FROM media_store WHERE sha256 = %s", (sha,)).fetchone():
            return {"ok": False}
        return self._refuse(conn, sha, code if code in ("changed", "missing", "not_allowed", "too_big") else "damaged")

    @property
    def busy(self) -> bool:
        return self.sha is not None
