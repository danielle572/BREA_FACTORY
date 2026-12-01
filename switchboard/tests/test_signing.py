import hashlib
import time

import pytest

from app import signing


def test_good_signature_passes():
    body = b'{"id":"1"}'
    t = int(time.time())
    signing.check(signing.header(t, body, "k1"), body, ["k1"])


def test_previous_key_and_two_signatures_pass():
    body = b"x"
    t = int(time.time())
    signing.check(signing.header(t, body, "old"), body, ["new", "old"])
    signing.check(signing.header(t, body, "new", "other"), body, ["new"])


@pytest.mark.parametrize("sig", [None, "", "v1=abc", "t=1", "t=notanumber,v1=abc"])
def test_unsigned_refused(sig):
    with pytest.raises(signing.BadSignature) as e:
        signing.check(sig, b"x", ["k1"])
    assert e.value.code == 401


def test_wrong_key_refused():
    t = int(time.time())
    with pytest.raises(signing.BadSignature, match="wrong"):
        signing.check(signing.header(t, b"x", "nope"), b"x", ["k1"])


def test_changed_body_refused():
    t = int(time.time())
    with pytest.raises(signing.BadSignature):
        signing.check(signing.header(t, b"x", "k1"), b"y", ["k1"])


def test_too_old_and_too_far_ahead_refused():
    for t in (int(time.time()) - 301, int(time.time()) + 301):
        with pytest.raises(signing.BadSignature, match="too old"):
            signing.check(signing.header(t, b"x", "k1"), b"x", ["k1"])


def test_no_secret_set_refuses_everything():
    t = int(time.time())
    with pytest.raises(signing.BadSignature, match="no secret"):
        signing.check(signing.header(t, b"x", "k1"), b"x", [])


def test_agent_key_checked_by_sha256_only():
    key = "agent-test-key"
    want = hashlib.sha256(key.encode()).hexdigest()
    assert signing.agent_key_ok(key, want)
    assert not signing.agent_key_ok("other", want)
    assert not signing.agent_key_ok(key, "")              # unset hash: every agent refused
    assert signing.bearer("Bearer abc") == "abc" and signing.bearer("abc") is None
