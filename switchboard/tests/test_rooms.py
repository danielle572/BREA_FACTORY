"""File room denials, launcher bans, the vault never storing plaintext, support, architect."""
import json
from types import SimpleNamespace

import pytest

from app import agent_link, architect, denylist, launchers, support, vault
from tests.conftest import HDR, envelope, turn_on


# ── file room ──────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("name", [
    ".env", ".env.local", "prod.env", "agent.key", "api_keys.txt", "my_secret.md", "github_token", "cert.pem",
    "credentials.json", "BOSS_TEST_KEYS.txt", "BOSS_SUITE_LOGINS.txt", "BOSS_DEMO_RORY_SIGN_IN.txt",
    "BREA_HQ_SETUP_LINK.txt", "AVATAR_HOST_KEY_SHA256.txt", "BOSS_DOOR_KEY.txt", "id_rsa"])
def test_denied_names(name):
    assert denylist.denied_name(name) or denylist.denied_path(name)


@pytest.mark.parametrize("path", ["../x", "a/../../b", "config/.env", "secrets/readme.md", ".git/config",
                                  "sub/AVATAR_HOST_KEY_SHA256.txt"])
def test_denied_paths(path):
    assert denylist.denied_path(path)


def test_allowed_names():
    assert not denylist.denied_path("specs/SPECPACK_FACTORY_SWITCHBOARD.md")
    assert not denylist.denied_path("app/main.py")


def test_switchboard_filters_the_listing_again():
    got = agent_link.clean_listing([{"name": "readme.md"}, {"name": ".env"}, {"name": "BOSS_TEST_KEYS.txt"},
                                    {"name": ".git", "dir": True}, {"name": "app", "dir": True}])
    assert [e["name"] for e in got] == ["readme.md", "app"]


def test_file_room_refuses_denied_path_before_asking_agent(signed_in, db):
    turn_on(db, "FILE_ROOM")
    r = signed_in.get("/api/files/get", params={"root": "FACTORY_SCRAP", "path": "x/.env"})
    assert r.status_code == 403
    r = signed_in.get("/api/files", params={"root": "NOT_A_LANE"})
    assert r.status_code == 404
    r = signed_in.get("/api/files", params={"root": "FACTORY_SCRAP"})
    assert r.status_code == 503                            # allowed, but no agent connected


# ── launchers ──────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("f", ["Start_Factory.bat", "start_factory.bat", r"C:\x\START_FACTORY.BAT",
                               "restart_ngrok.bat", "restart_boss.bat", "restart_factory.bat", "restart_brea3.bat", "evil.bat"])
def test_banned_launchers(db, f):
    turn_on(db, "LAUNCHERS")
    assert launchers.is_banned(f)[0]
    with pytest.raises(launchers.LaunchError) as e:
        with db.connection() as c:
            launchers.request_run(c, f, "dee")
    assert e.value.code == 403


def test_wall_shows_only_brea_levers_and_the_banned_start_factory(db):
    """Dee, 2026-12-02: Restart BOSS, old Factory, ngrok and Brea 3 are off the wall."""
    files = [l["file"] for l in launchers.listing()]
    assert files == ["avatar_start", "avatar_stop", "avatar_restart", "Start_Factory.bat"]
    assert "off the Launcher Room wall" in launchers.is_banned("restart_brea3.bat")[1]
    with db.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM launcher_runs").fetchone()["n"] == 0   # nothing was ever queued


# ── vault ──────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("bad", [
    "my password is hunter2",
    {"secret": "hunter2"},
    {**envelope(), "label": "Bank login"},                 # any extra field could carry plaintext
    {**envelope(), "iter": 1000},
    {**envelope(), "ct": "not base64!!"},
    {**envelope(), "iv": envelope()["salt"]},              # wrong IV length
    {**envelope(), "ct": "aGk="},                          # too short to be AES-GCM
])
def test_vault_refuses_anything_but_ciphertext(signed_in, db, bad):
    turn_on(db, "VAULT")
    r = signed_in.post("/api/vault", json={"envelope": bad}, headers=HDR)
    assert r.status_code == 400
    with db.connection() as c:
        assert c.execute("SELECT count(*) AS n FROM vault_items").fetchone()["n"] == 0


def test_vault_stores_only_the_envelope_and_logs_nothing_of_it(signed_in, db):
    turn_on(db, "VAULT")
    env = envelope()
    r = signed_in.post("/api/vault", json={"envelope": env}, headers=HDR)
    assert r.status_code == 200
    with db.connection() as c:
        row = c.execute("SELECT envelope FROM vault_items").fetchone()
        logged = json.dumps([r["detail"] for r in c.execute("SELECT detail FROM activity_log").fetchall()])
    assert set(row["envelope"]) == {"v", "kdf", "iter", "salt", "iv", "ct"}
    assert env["ct"] not in logged and env["salt"] not in logged


# ── support ────────────────────────────────────────────────────────────────────────────────────────────────────
def test_support_keeps_businesses_apart_and_needs_proof(db):
    turn_on(db, "SUPPORT")
    with db.connection() as c:
        a = support.open_case(c, "Boujie Girl", "The BOSS", "owner", "Booking page wrong", "dee")
        support.open_case(c, "Sample Spa", "The BOSS", "owner", "Other", "dee")
        assert [x["id"] for x in support.cases(c, "Boujie Girl")] == [a["id"]]
    with pytest.raises(support.CaseError) as e:
        with db.connection() as c:
            support.add_step(c, a["id"], "Sample Spa", 1, "", "peek", "", "dee")
    assert e.value.code == 404
    with pytest.raises(support.CaseError, match="DRAFT"):
        with db.connection() as c:
            support.add_step(c, a["id"], "Boujie Girl", 2, "", "apply SF1", "", "dee")
    with pytest.raises(support.CaseError, match="proof"):
        with db.connection() as c:
            support.close(c, a["id"], "Boujie Girl", "done", "dee")
    with db.connection() as c:
        support.close(c, a["id"], "Boujie Girl", "Checked the page on a phone: hours now right.", "dee")
        steps = support.cases(c, "Boujie Girl")[0]["steps"]
    assert steps[0]["stage"] == "opened" and steps[-1]["stage"] == "closed"


def test_support_step4_order_and_approval(db):
    from app import approvals
    turn_on(db, "SUPPORT")
    biz = "Boujie Girl"
    with db.connection() as c:
        case = support.open_case(c, biz, "The BOSS", "owner", "Bug", "dee")
        support.add_step(c, case["id"], biz, 4, "investigate", "read logs", "found it", "dee")
    with pytest.raises(support.CaseError, match="Next is: test_copy"):
        with db.connection() as c:
            support.add_step(c, case["id"], biz, 4, "plan", "x", "", "dee")
    with db.connection() as c:
        support.add_step(c, case["id"], biz, 4, "test_copy", "reproduced on copy", "", "dee")
        support.add_step(c, case["id"], biz, 4, "plan", "fix the query", "", "dee")
        out = support.add_step(c, case["id"], biz, 4, "approval", "ask Dee", "", "dee")
    with pytest.raises(support.CaseError, match="isn't approved"):
        with db.connection() as c:
            support.add_step(c, case["id"], biz, 4, "build", "build it", "", "dee")
    with db.connection() as c:
        approvals.decide(c, out["approval_id"], "approve", "screen", "dee", note="Plan read; go ahead on the copy first.")
        support.add_step(c, case["id"], biz, 4, "build", "built", "", "dee")
        support.add_step(c, case["id"], biz, 4, "verify", "verified", "", "dee")


def test_playbook_is_a_draft():
    pb = support.playbook()
    assert pb["active"] is False and "needs Dee's review" in pb["status"]


# ── architect ──────────────────────────────────────────────────────────────────────────────────────────────────
def test_architect_off_and_cap(db, cfg):
    from app import switches
    with pytest.raises(switches.SwitchOff):
        with db.connection() as c:
            architect.plan(c, cfg, "spec", "dee")
    turn_on(db, "ARCHITECT", "BENCHES")
    with db.connection() as c:
        assert architect.cap_usd(c) == 40 and architect.reserve_usd(c) == 10      # Dee's Dec 13 choice, born in
        architect.set_cap(c, 0, "dee")
    with pytest.raises(architect.ArchitectError) as e:      # cap 0 = no calls
        with db.connection() as c:
            architect.plan(c, cfg, "spec", "dee", caller=lambda *a: pytest.fail("must not call"))
    assert e.value.code == 402


def test_architect_makes_jobs_that_wait_for_approval(db, cfg):
    turn_on(db, "ARCHITECT", "BENCHES")
    text = json.dumps({"jobs": [{"lane": "FACTORY_SCRAP", "title": "Hello", "prompt": "write hi.txt",
                                 "expected_artifact": "hi.txt"},
                                {"lane": "BREA3", "title": "Nope", "prompt": "x", "expected_artifact": "x.txt"}]})
    fake = SimpleNamespace(stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1000, output_tokens=500),
                           content=[SimpleNamespace(type="text", text=text)])
    with db.connection() as c:
        architect.set_cap(c, 15, "dee")
        out = architect.plan(c, cfg, "Build hello", "dee", caller=lambda *a: fake)
        jobs = c.execute("SELECT status FROM jobs").fetchall()
    assert len(out["jobs"]) == 1 and out["skipped"][0]["why"] == "lane not unlocked"
    assert jobs[0]["status"] == "awaiting_approval"
    assert out["usd"] == pytest.approx((1000 * 4 + 500 * 20) / 1e6)
