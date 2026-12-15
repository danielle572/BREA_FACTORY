"""Overnight Stage B (Dee, Dec 15): the agent sends a WHOLE pinned video only if its fingerprint still matches, only from
its allowed folders, only while MARKETING is on."""
import asyncio
import base64
import hashlib

import media_upload


class FakeAgent:
    def __init__(self, cfg, marketing=True):
        self.cfg, self.switches, self.sent = cfg, {"MARKETING": marketing}, []

    async def send(self, frame):
        self.sent.append(frame)
        return True


def video(tmp_path, n=2_500_000):
    root = tmp_path / "videos"
    root.mkdir()
    p = root / "brea.mp4"
    body = bytes(range(256)) * (n // 256) + b"end"
    p.write_bytes(body)
    return {"media_roots": [str(root)]}, p, body, hashlib.sha256(body).hexdigest()


def test_whole_matching_file_is_sent_in_order(tmp_path):
    cfg, p, body, sha = video(tmp_path)
    a = FakeAgent(cfg)
    asyncio.run(media_upload.send(a, {"sha256": sha, "path": str(p)}))
    chunks = [f for f in a.sent if f["t"] == "media_chunk"]
    assert [f["i"] for f in chunks] == list(range(3)) and a.sent[-1] == {"t": "media_done", "sha256": sha, "bytes": len(body)}
    assert b"".join(base64.b64decode(f["data"]) for f in chunks) == body
    assert p.read_bytes() == body                                            # never changed


def test_changed_missing_or_outside_files_are_refused(tmp_path):
    cfg, p, body, sha = video(tmp_path)
    outside = tmp_path / "secret.mp4"
    outside.write_bytes(body)
    for path, s, why in [(p, "0" * 64, "changed"), (p.with_name("gone.mp4"), sha, "missing"),
                         (outside, sha, "not_allowed"), (p.with_suffix(".txt"), sha, "not_allowed"),
                         (p.parent / ".." / "secret.mp4", sha, "not_allowed"), (p, "../x", "not_allowed")]:
        a = FakeAgent(cfg)
        asyncio.run(media_upload.send(a, {"sha256": s, "path": str(path)}))
        assert a.sent == [{"t": "media_refused", "sha256": s, "why": why}], (path, why)


def test_marketing_off_sends_nothing(tmp_path):
    cfg, p, _, sha = video(tmp_path)
    a = FakeAgent(cfg, marketing=False)
    asyncio.run(media_upload.send(a, {"sha256": sha, "path": str(p)}))
    assert a.sent == []
