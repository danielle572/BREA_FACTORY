"""Stage 5 (Dee, Dec 13): support chat (support persona, ONE business), one-time code and signed Support button,
the email line, the watchdog (no customer data, one problem = one case across businesses), the help library,
"it's fixed" messages, and fallback alerts to Dee when Brea 3 is down. No network: fakes only."""
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app import notify, signing, support_chat, switches, watchdog
from tests.conftest import make_cfg, turn_on

NEW = ("SUPPORT_CHAT", "SUPPORT_EMAIL", "WATCHDOG", "FALLBACK_ALERTS")
SECRETS = {"boss": ["boss-support-test"]}


@pytest.fixture
def sclient(db, db_url):
    from app.main import create_app
    cfg = make_cfg(db_url, support_secrets=SECRETS, support_email_secret=["mail-test"], anthropic_api_key="")
    app = create_app(cfg, db)
    with TestClient(app) as c:
        c.cfg = cfg
        yield c


def contact(db, business="Glow Studio", email="owner@glow.example", phone="(416) 555-0101"):
    with db.connection() as c:
        c.execute("INSERT INTO support_contacts (business, app, owner_name, email, phone) VALUES (%s, 'boss', 'Maya',"
                  " %s, %s)", (business, email, phone))


def fake(*replies):
    calls = []

    def caller(key, system, messages, **kw):
        calls.append({"system": system, "messages": messages, **kw})
        r = replies[min(len(calls) - 1, len(replies) - 1)]
        content = [SimpleNamespace(type="text", text=r)] if isinstance(r, str) else \
            [SimpleNamespace(type="tool_use", id=f"t{i}", name=n, input=a) for i, (n, a) in enumerate(r)]
        return SimpleNamespace(stop_reason="end_turn" if isinstance(r, str) else "tool_use", content=content,
                               usage=SimpleNamespace(input_tokens=500, output_tokens=50))
    return caller, calls


def test_new_switches_born_off_and_chat_refused(db, sclient):
    with db.connection() as c:
        states = switches.all_states(c)
    assert all(k in switches.ALL and states[k]["on"] is False for k in NEW)
    assert sclient.post("/support/api/code", json={"contact": "x@y.z"}).status_code == 409
    assert sclient.get("/support/").status_code == 200


def test_one_time_code_goes_only_to_the_contact_on_file(db, sclient):
    turn_on(db, "SUPPORT_CHAT", "SUPPORT")
    contact(db)
    sent = []
    with db.connection() as c:
        unknown = support_chat.send_code(c, "nobody@x.example", sender=lambda r, l: sent.append(l) or True)
        known = support_chat.send_code(c, "OWNER@glow.example", sender=lambda r, l: sent.append((r["email"], l)) or True)
        by_phone = support_chat.find_contact(c, "416-555-0101")
    assert unknown["message"] == known["message"] and len(sent) == 1 and sent[0][0] == "owner@glow.example"
    assert by_phone["business"] == "Glow Studio"
    code = sent[0][1].split()[4].rstrip(".")
    assert sclient.post("/support/api/verify", json={"contact": "owner@glow.example", "code": "000000" if code != "000000"
                                                     else "111111"}).status_code == 401
    r = sclient.post("/support/api/verify", json={"contact": "owner@glow.example", "code": code})
    assert r.status_code == 200 and sclient.get("/support/api/me").json()["business"] == "Glow Studio"
    assert sclient.post("/support/api/verify", json={"contact": "owner@glow.example", "code": code}).status_code == 401
    with db.connection() as c:
        assert code not in str(c.execute("SELECT * FROM support_codes").fetchall())       # only a hash is kept


def test_signed_support_button_link(db, sclient):
    turn_on(db, "SUPPORT_CHAT")
    t = str(int(time.time()))
    sig = hmac.new(b"boss-support-test", f"boss|Glow Studio|Maya|{t}".encode(), hashlib.sha256).hexdigest()
    ok = sclient.get(f"/support/start?app=boss&business=Glow Studio&name=Maya&t={t}&sig={sig}", follow_redirects=False)
    assert ok.status_code == 302 and ok.headers["location"] == "/support/"
    assert sclient.get("/support/api/me").json()["name"] == "Maya"
    old = str(int(time.time()) - 900)
    sig2 = hmac.new(b"boss-support-test", f"boss|Glow Studio|Maya|{old}".encode(), hashlib.sha256).hexdigest()
    assert sclient.get(f"/support/start?app=boss&business=Glow Studio&name=Maya&t={old}&sig={sig2}").status_code == 401
    assert sclient.get(f"/support/start?app=boss&business=Other&name=Maya&t={t}&sig={sig}").status_code == 401


def test_chat_uses_the_support_persona_and_one_business_only(db):
    turn_on(db, "SUPPORT_CHAT", "SUPPORT")
    cfg = make_cfg(db.url, support_secrets=SECRETS)
    contact(db)
    with db.connection() as c:
        c.execute("INSERT INTO cases (business, platform, reporter, title) VALUES ('Other Salon', 'boss', 'x',"
                  " 'Other salon secret problem')")
        support_chat.add_article(c, "boss", "How to add a staff member", "Go to Team, tap Add, type their name.", "guide",
                                 "dee")
        caller, calls = fake([("write_case", {"title": "Can't add staff", "notes": "Checked the help guide"})],
                             "Here's how: go to Team and tap Add.")
        out = support_chat.chat(c, cfg, {"b": "Glow Studio", "n": "Maya", "a": "boss"}, "How do I add a staff member?",
                                caller=caller)
        case = c.execute("SELECT * FROM cases WHERE business = 'Glow Studio'").fetchone()
        spent = c.execute("SELECT kind FROM spend_by_kind").fetchall()
    system = json.dumps(calls[0]["system"])
    assert "Danny" not in system and "bullshit" not in system and "Dee" not in system and "No swearing" in system
    assert "Other salon" not in system and "Go to Team, tap Add" in system and "Maya" in system
    assert out["reply"].startswith("Here's how") and out["case_id"] == case["id"] and case["title"] == "Can't add staff"
    assert calls[0]["model"] == "claude-sonnet-5-5" and spent[0]["kind"] == "support"


def test_capped_support_still_writes_the_case_without_a_model(db):
    turn_on(db, "SUPPORT_CHAT", "SUPPORT")
    cfg = make_cfg(db.url)
    from app import architect
    with db.connection() as c:
        architect.add_spend(c, 40, "talk")
        out = support_chat.chat(c, cfg, {"b": "Glow Studio", "n": "Maya", "a": "boss"}, "Checkout is broken",
                                caller=lambda *a, **k: pytest.fail("must not call"))
    assert out["model"] is None and "case" in out["reply"] and out["case_id"]


def watch(client, ev, key="boss-support-test"):
    body = json.dumps(ev).encode()
    return client.post("/support/v1/watchdog", content=body, headers={
        "Factory-Support-Signature": signing.header(str(int(time.time())), body, key)})


def test_watchdog_groups_one_problem_across_businesses_with_no_customer_data(db, sclient):
    ev = {"app": "boss", "suite": "Glow Studio", "kind": "error", "route": "/clients/4512?phone=4165550101",
          "error_type": "TypeError", "where": "clients.js:88", "message": "Cannot read name of Maya at 416-555-0101 maya@x.com",
          "version": "abc123"}
    assert watch(sclient, ev).status_code == 409
    turn_on(db, "WATCHDOG", "ALERTS_TO_BREA")
    assert watch(sclient, ev, key="wrong").status_code == 401
    first = watch(sclient, ev).json()
    assert watch(sclient, ev).json()["quiet"] is True                                   # same business within a minute
    for b in ("Lash Lab", "Spa Nine"):
        last = watch(sclient, {**ev, "suite": b}).json()
    assert last["problem"] == first["problem"] and last["businesses"] == 3
    with db.connection() as c:
        p = c.execute("SELECT * FROM problems").fetchone()
        n_cases = c.execute("SELECT count(*) AS n FROM cases").fetchone()["n"]
        item = c.execute("SELECT * FROM approvals WHERE subject_type = 'problem'").fetchall()
        urgent = c.execute("SELECT * FROM outbox WHERE level = 'urgent'").fetchall()
    assert p["route"] == "/clients/:id" and "4165550101" not in str(p) and "maya@x.com" not in p["message"]
    assert "Maya" not in p["message"] and n_cases == 1 and len(item) == 1 and item[0]["changes_code"]
    assert "Businesses hit: 3" in item[0]["summary"] and len(urgent) == 1


def test_known_problem_customers_hear_when_its_fixed(db):
    turn_on(db, "SUPPORT_CHAT", "SUPPORT", "WATCHDOG")
    cfg = make_cfg(db.url, support_secrets=SECRETS)
    body = json.dumps({"app": "boss", "suite": "Glow Studio", "route": "/checkout", "error_type": "Err"}).encode()
    with db.connection() as c:
        pid = watchdog.receive(c, SECRETS, signing.header(str(int(time.time())), body, SECRETS["boss"][0]), body)["problem"]
        caller, _ = fake([("already_known", {"problem_id": pid})], "That one's already being fixed.")
        support_chat.chat(c, cfg, {"b": "Lash Lab", "n": "Ana", "a": "boss"}, "Checkout fails", caller=caller)
        out = watchdog.mark_fixed(c, pid, "def456", "dee")
        msgs = [m["text"] for m in support_chat.history(c, "Lash Lab")]
        closed = c.execute("SELECT status FROM cases WHERE id = (SELECT case_id FROM problems WHERE id = %s)", (pid,)).fetchone()
    assert out["told"] == 1 and msgs[-1].startswith("Good news") and closed["status"] == "closed"


def test_email_line_known_owner_gets_a_case_and_a_reply(db, sclient):
    contact(db)
    turn_on(db, "SUPPORT_EMAIL", "SUPPORT")
    sent = []

    def mail(body, key="mail-test"):
        b = json.dumps(body).encode()
        return support_chat.email_in(c, sclient.cfg, signing.header(str(int(time.time())), b, key), b,
                                     sender=lambda *a: sent.append(a) or True)
    with db.connection() as c:
        assert mail({"from": "Stranger <who@x.example>", "subject": "hi"})["known"] is False
        out = mail({"from": "Maya <owner@glow.example>", "subject": "Login trouble", "text": "Can't log in"})
        with pytest.raises(support_chat.SupportError):
            mail({"from": "owner@glow.example"}, key="wrong")
    assert out["case_id"] and sent[0][0] == "owner@glow.example" and f"case {out['case_id']}" in sent[0][2]


def test_fallback_alerts_go_to_dee_once_an_hour_when_brea3_is_stuck(db, monkeypatch):
    monkeypatch.setenv("FALLBACK_SMS_API_KEY", "ACtest:tok")
    monkeypatch.setenv("FALLBACK_SMS_FROM", "+15550000000")
    monkeypatch.setenv("FALLBACK_EMAIL_API_KEY", "re_test")
    monkeypatch.setenv("FALLBACK_EMAIL_FROM", "factory@example.com")
    monkeypatch.setenv("DEE_ALERT_PHONE", "+15551111111")
    monkeypatch.setenv("DEE_ALERT_EMAIL", "dee@example.com")
    with db.connection() as c:
        c.execute("INSERT INTO outbox (event_id, kind, payload, level, created_at) VALUES ('u1', 'backup.failed',"
                  " '{\"summary\": \"Backup failed\"}', 'urgent', now() - interval '10 minutes')")
    hits = []
    client = httpx.Client(transport=httpx.MockTransport(lambda r: hits.append(str(r.url)) or httpx.Response(201)))
    with db.connection() as c:
        assert notify.fallback(c, "https://f.example", client=client) == 0                # FALLBACK_ALERTS off
    turn_on(db, "FALLBACK_ALERTS")
    now = datetime.now(timezone.utc)
    with db.connection() as c:
        assert notify.fallback(c, "https://f.example", now, client) == 1
        assert notify.fallback(c, "https://f.example", now, client) == 0                  # once an hour
    assert any("twilio" in h for h in hits) and any("resend" in h for h in hits)


def test_help_library_matches_only_the_right_app(db):
    with db.connection() as c:
        support_chat.add_article(c, "boss", "Refund a sale", "Open the sale and tap Refund.", "guide", "dee")
        support_chat.add_article(c, "brea3", "Refund policy", "Brea 3 text.", "guide", "dee")
        got = support_chat.help_for(c, "boss", "how do I refund a sale")
    assert [g["title"] for g in got] == ["Refund a sale"]
