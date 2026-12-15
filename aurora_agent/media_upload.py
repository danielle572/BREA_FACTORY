"""Whole pinned videos up to the Factory (overnight Stage B, Dee Dec 15). Read-only on the Aurora.

The Factory asks with {"t": "media_want", "sha256", "path"}. The agent sends the file ONLY if all of these hold:
  - MARKETING is on (the last switches frame);
  - the path is inside one of its allowed video folders (config "media_roots") and is a video file (.mp4/.mov/.m4v);
  - the file's SHA-256 is EXACTLY the pinned one asked for (so only a file the Factory already pinned can ever leave,
    and a changed file never does: it answers "changed" and the post is held).
The file is sent whole, as it is on disk (never edited, never cut), in 1 MB pieces over the existing link, then
"media_done" with its size; the Factory checks the fingerprint again before keeping it."""
import base64
import hashlib
import logging
import os
from pathlib import Path

log = logging.getLogger("aurora_agent")

DEFAULT_ROOTS = [r"C:\BREA_UNREAL\expr_test"]
EXTS = {".mp4", ".mov", ".m4v"}
PIECE = 1024 * 1024
MAX_BYTES = 300 * 1024 * 1024


def check(cfg, sha: str, path: str) -> tuple[Path | None, str]:
    """(file, "") when it may be sent, else (None, reason code). Reads the file to hash it; never changes it."""
    if not (isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha)):
        return None, "not_allowed"
    try:
        p = Path(str(path or "")).resolve(strict=False)
    except (OSError, ValueError):
        return None, "not_allowed"
    roots = []
    for r in cfg.get("media_roots") or DEFAULT_ROOTS:
        try:
            roots.append(Path(r).resolve(strict=False))
        except (OSError, ValueError):
            pass
    if p.suffix.lower() not in EXTS or not any(p.is_relative_to(r) for r in roots):
        return None, "not_allowed"
    if not p.is_file():
        return None, "missing"
    if p.stat().st_size > MAX_BYTES:
        return None, "too_big"
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for piece in iter(lambda: f.read(PIECE), b""):
            h.update(piece)
    return (p, "") if h.hexdigest() == sha else (None, "changed")


def pieces(p: Path):
    """(index, base64 text) for each 1 MB piece, in order."""
    with open(p, "rb") as f:
        i = 0
        for piece in iter(lambda: f.read(PIECE), b""):
            yield i, base64.b64encode(piece).decode("ascii")
            i += 1


async def send(agent, frame: dict) -> None:
    """Answer one media_want. Runs as its own task so the status loop keeps going."""
    import asyncio
    sha, path = str(frame.get("sha256") or ""), str(frame.get("path") or "")
    if not agent.switches.get("MARKETING"):
        return                                              # Factory asks only when it's on; the agent checks too
    p, why = await asyncio.to_thread(check, agent.cfg, sha, path)
    if p is None:
        await agent.send({"t": "media_refused", "sha256": sha, "why": why})
        log.info("media: refused %s (%s)", sha[:12], why)
        return
    size = os.path.getsize(p)
    it = pieces(p)
    while True:
        nxt = await asyncio.to_thread(next, it, None)
        if nxt is None:
            break
        i, data = nxt
        if not agent.switches.get("MARKETING") or not await agent.send({"t": "media_chunk", "sha256": sha, "i": i,
                                                                          "data": data}):
            log.info("media: stopped part way %s (link dropped or switched off)", sha[:12])
            return                                          # link dropped or switched off: the Factory asks again
    await agent.send({"t": "media_done", "sha256": sha, "bytes": size})
    log.info("media: sent %s whole (%d bytes)", sha[:12], size)
