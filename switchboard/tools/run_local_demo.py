"""Local end-to-end demo: a throwaway Postgres on 127.0.0.1:8772, the switchboard on 127.0.0.1:8770, and the real
Aurora agent connected over ws://127.0.0.1:8770/agent. The agent works in a TEMP desktop (a sample FACTORY_SCRAP and
EMPIRE_COMMAND), and its benches use the FAKE Claude from aurora_agent/tests (no real Claude, no network). Launchers
are empty. Every key and password here is throwaway, made at start, kept in memory / temp, and gone at the end.

  .venv\\Scripts\\python.exe tools\\run_local_demo.py          start it; open http://127.0.0.1:8770 ; Ctrl+C stops all
  .venv\\Scripts\\python.exe tools\\run_local_demo.py --check  run the end-to-end checks, then stop everything

Only processes this script started are stopped (by their PID)."""
import argparse
import base64
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # switchboard/
FACTORY = HERE.parent
AGENT = FACTORY / "aurora_agent"
sys.path.insert(0, str(HERE))
from tests import pg_local          # noqa: E402
from app import auth, signing       # noqa: E402

PORT = 8770
BASE = f"http://127.0.0.1:{PORT}"


def wait_for(fn, what, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"timed out waiting for {what}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    import httpx

    work = Path(tempfile.mkdtemp(prefix="switchboard_demo_"))
    desk = work / "Desktop"
    (desk / "FACTORY_SCRAP" / "notes").mkdir(parents=True)
    (desk / "FACTORY_SCRAP" / "notes" / "ideas.md").write_text("- sample idea\n", encoding="utf-8")
    (desk / "FACTORY_SCRAP" / ".env").write_text("NEVER SHOWN\n", encoding="utf-8")
    (desk / "BREA3").mkdir()                              # a locked lane, found automatically
    (desk / "some-client-site").mkdir()                   # not named like a lane: never listed
    (desk / "EMPIRE_COMMAND" / "specpacks").mkdir(parents=True)
    (desk / "EMPIRE_COMMAND" / "specpacks" / "SAMPLE_SPEC.md").write_text("# Sample spec\n", encoding="utf-8")
    ctl = work / "agent"
    ctl.mkdir()

    password = secrets.token_urlsafe(9)
    agent_key = secrets.token_urlsafe(32)
    (ctl / "agent.key").write_text(agent_key, encoding="ascii")
    intake_secret = secrets.token_urlsafe(24)

    pg = pg_local.start(8772)
    procs = []
    try:
        env = {**os.environ, "DATABASE_URL": pg.url, "SESSION_SECRET": secrets.token_urlsafe(32),
               "OWNER_PASSWORD_HASH": auth.make_hash(password, os.urandom(16)),
               "AGENT_KEY_SHA256": hashlib.sha256(agent_key.encode()).hexdigest(),
               "INTAKE_SECRET_BOSS_HQ": intake_secret, "ENVIRONMENT": "local"}
        server = subprocess.Popen([str(HERE / ".venv" / "Scripts" / "python.exe"), "-m", "uvicorn",
                                   "app.main:create_app", "--factory", "--host", "127.0.0.1", "--port", str(PORT),
                                   "--log-level", "warning"], cwd=str(HERE), env=env,
                                  stdin=subprocess.DEVNULL, stdout=open(work / "server.log", "wb"), stderr=subprocess.STDOUT)
        procs.append(server)
        wait_for(lambda: httpx.get(BASE + "/health", timeout=2).status_code == 200, "the switchboard")

        cfg = {"switchboard_url": f"ws://127.0.0.1:{PORT}/agent", "key_file": "agent.key", "control_dir": str(ctl),
               "desktop": str(desk), "claude_cmd": [str(AGENT / ".venv" / "Scripts" / "python.exe"),
                                                    str(AGENT / "tests" / "fake_claude.py")],
               "claude_home": str(work / "claude_home"), "launcher_dir": str(work / "no_launchers"), "launchers": [],
               "night_shift_dir": str(FACTORY / "night_shift"), "status_every_s": 2,
               "lanes": {"FACTORY_SCRAP": {"folder": "FACTORY_SCRAP", "unlocked": True}},
               "file_roots": ["FACTORY_SCRAP", "EMPIRE_COMMAND"]}
        (work / "agent_config.json").write_text(json.dumps(cfg), encoding="utf-8")
        agent = subprocess.Popen([str(AGENT / ".venv" / "Scripts" / "python.exe"), "-I", str(AGENT / "agent.py"),
                                  "--config", str(work / "agent_config.json")], cwd=str(AGENT),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        procs.append(agent)
        print(f"Switchboard PID {server.pid} on {BASE}  ·  Aurora agent PID {agent.pid}  ·  Postgres on 127.0.0.1:8772")

        if not a.check:
            print(f"Open {BASE}  ·  tap DEMO to switch to LIVE  ·  password (this run only): {password}")
            print("Ctrl+C stops everything.")
            while server.poll() is None:
                time.sleep(1)
            return 0
        return run_checks(httpx, password, intake_secret)
    except KeyboardInterrupt:
        return 0
    finally:
        (ctl / "HOST_OFF").write_text("stop", encoding="ascii")
        for p in reversed(procs):                       # only what this script started, by PID
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    p.kill()
        pg.finish()
        shutil.rmtree(work, ignore_errors=True)
        print("Stopped: " + ", ".join(f"PID {p.pid} ({'exited' if p.poll() is not None else 'STILL RUNNING'})"
                                      for p in procs) + "; Postgres stopped and deleted.")


def run_checks(httpx, password, intake_secret) -> int:
    results = []

    def check(name, ok):
        results.append((name, bool(ok)))
        print(("PASS  " if ok else "FAIL  ") + name)

    c = httpx.Client(base_url=BASE, timeout=15, headers={"X-Switchboard": "1"})
    check("page served at /static/index.html", c.get("/", follow_redirects=True).status_code == 200)
    check("owner-only: API refuses before sign-in", c.get("/api/state").status_code == 401)
    check("sign in", c.post("/api/login", json={"password": password}).status_code == 200)
    st = c.get("/api/state").json()
    check("every switch starts OFF", not any(v["on"] for v in st["switches"].values()))
    check("switch off: Workshop says 'Switch off'", c.get("/api/benches").json().get("message") == "Switch off")
    for k in ("INTAKE", "BENCHES", "REVIEW", "FILE_ROOM", "VAULT", "LAUNCHERS"):
        c.post(f"/api/switches/{k}", json={"on": True})
    wait_for(lambda: c.get("/api/state").json()["agent_online"], "the agent to come online")
    check("Aurora agent online over the outbound link", True)
    wait_for(lambda: (c.get("/api/aurora").json().get("status") or {}).get("data", {}).get("ram"), "Aurora status")
    check("Aurora status arrives (RAM, disks)", bool(c.get("/api/aurora").json()["status"]["data"].get("disks")))

    body = json.dumps({"id": "e2e-1", "type": "lead.created", "lead": {"ref": "r1", "business": "The BOSS",
                       "kind": "contact", "name": "Sample Person", "email": "sample@example.test"}}).encode()
    hdr = {"Factory-Source": "boss_hq", "Factory-Signature": signing.header(int(time.time()), body, intake_secret),
           "Content-Type": "application/json"}
    check("signed intake event accepted", httpx.post(BASE + "/intake/v1/events", content=body, headers=hdr).json().get("ok"))
    check("unsigned intake refused", httpx.post(BASE + "/intake/v1/events", content=body,
                                                headers={"Factory-Source": "boss_hq"}).status_code == 401)
    check("lead on the Loading dock", c.get("/api/leads").json()[0]["stage"] == "new")

    r = c.post("/api/jobs", json={"lane": "FACTORY_SCRAP", "prompt": "Write the result file.",
                                  "expected_artifact": "out/result.md"}).json()
    job = r["job"]
    check("job queued to a bench", r["status"] == "queued")
    check("locked lane refused", c.post("/api/jobs", json={"lane": "BREA3", "prompt": "x",
                                                           "expected_artifact": "a.txt"}).status_code == 409)
    areas = {a["key"]: a for a in c.get("/api/areas").json()}
    check("work areas come from the real folders, locked by default",
          "BREA3" in areas and not areas["BREA3"]["unlocked"] and "some-client-site" not in areas)
    made = c.post("/api/areas/new", json={"name": "Holiday gift cards!"}).json()
    check("New project folder made", made.get("folder") == "FACTORY_PROJECTS/holiday-gift-cards")
    again = c.post("/api/areas/new", json={"name": "holiday gift cards"})
    check("same project twice refused", again.status_code == 409)
    off = c.post("/api/brea/chat", json={"message": "hello"}).json()
    check("Brea, ARCHITECT off: polite no, offers instead", off["off"] and off["offers"] == ["approvals", "summary"])
    wait_for(lambda: any(j["id"] == job for j in c.get("/api/benches").json()["review"]), "the job to finish", 60)
    done = [j for j in c.get("/api/benches").json()["review"] if j["id"] == job][0]
    check("bench ran (fake Claude, stream-json) and the artifact was VERIFIED", done["status"] == "verified")
    check("live output lines recorded", len(c.get(f"/api/jobs/{job}/output").json()) >= 3)
    check("review approve", c.post(f"/api/jobs/{job}/review", json={"decision": "approve"}).json().get("ok"))

    pj = c.post("/api/jobs", json={"lane": made["key"], "prompt": "Please write the first page for the gift cards",
                                   "expected_artifact": "page.md"}).json()
    check("job named from its prompt", pj["title"] == "Write the first page")
    wait_for(lambda: any(j["id"] == pj["job"] for j in c.get("/api/benches").json()["review"]), "the project job", 60)
    check("job in a New project VERIFIED", [j for j in c.get("/api/benches").json()["review"] if j["id"] == pj["job"]][0]["status"] == "verified")
    aid = c.post(f"/api/areas/{made['key']}/archive").json()["approval_id"]
    check("archive waits for approval", any(a["key"] == made["key"] for a in c.get("/api/areas").json()))
    c.post(f"/api/approvals/{aid}/decide", json={"decision": "approve"})
    wait_for(lambda: made["key"] not in [a["key"] for a in c.get("/api/areas").json()], "the archive move")
    check("project moved to the archive after approval", True)

    names = [e["name"] for e in c.get("/api/files", params={"root": "FACTORY_SCRAP"}).json()["entries"]]
    check("file room lists names, hides .env", "notes" in names and ".env" not in names and "out" in names)
    got = c.get("/api/files/get", params={"root": "FACTORY_SCRAP", "path": "notes/ideas.md"}).json()
    check("file sent only when asked", base64.b64decode(got["data"]).startswith(b"- sample"))
    check("file room refuses .env", c.get("/api/files/get", params={"root": "FACTORY_SCRAP", "path": ".env"}).status_code == 403)

    env = {"v": 1, "kdf": "PBKDF2-SHA256", "iter": 600000, "salt": base64.b64encode(os.urandom(16)).decode(),
           "iv": base64.b64encode(os.urandom(12)).decode(), "ct": base64.b64encode(os.urandom(48)).decode()}
    check("vault stores an encrypted envelope", c.post("/api/vault", json={"envelope": env}).status_code == 200)
    check("vault refuses plaintext", c.post("/api/vault", json={"envelope": {"secret": "plain"}}).status_code == 400)
    check("Start_Factory.bat refused", c.post("/api/launchers/run", json={"file": "Start_Factory.bat"}).status_code == 403)
    # Marketing wing (Dee, 2026-12-05): reads Dee's finished videos where they live, never copies or changes them
    check("Marketing off: no posts", c.get("/api/marketing").json()["on"] is False)
    c.post("/api/switches/MARKETING", json={"on": True})
    wk = c.post("/api/marketing/week").json()
    mk = c.get("/api/marketing").json()
    posts = mk["batch"]["posts"]
    check("Marketing: a week of 7 drafted, Buffer OFF",
          len(posts) == 7 and mk["buffer_on"] is False and wk["label"].startswith("Posts for"))
    check("Marketing: Brea's heads-up is a labelled DEMO message (alerts OFF)",
          mk["batch"]["heads_up"]["queued"] is False and "ready" in mk["batch"]["heads_up"]["text"])
    sat = posts[5]
    got = c.get("/api/marketing/media/" + sat["media"][0]["sha256"])
    check("Marketing: the whole idle-loop video is served, byte for byte",
          got.status_code == 200 and hashlib.sha256(got.content).hexdigest() == sat["media"][0]["sha256"])

    def dec(p, d):
        return c.post(f"/api/marketing/posts/{p['id']}/decide",
                      json={"version": p["version"], "fingerprint": p["fingerprint"], "decision": d})
    check("Marketing: Approve refused before the post is shown", dec(sat, "approve").status_code == 409)
    c.post(f"/api/marketing/posts/{sat['id']}/shown", json={"version": sat["version"]})
    lv = {x["key"]: x for x in mk["live"]}
    check("Marketing: every launch line on the live list starts ticked (Dee, Dec 5)",
          all(x["ticked"] for x in lv.values()))
    check("Marketing: no post hard-codes coming soon; nothing unticked",
          not any("coming soon" in p["caption"].lower() or p["coming_soon"] for p in posts))
    c.post("/api/marketing/live/brea_built_in", json={"ticked": False})
    check("Marketing: an unticked feature means the post must say Coming soon",
          "Coming soon" in dec(sat, "approve").json()["message"]
          and c.get("/api/marketing").json()["batch"]["posts"][5]["coming_soon"] != [])
    c.post("/api/marketing/live/brea_built_in", json={"ticked": True})
    check("Marketing: ticked + shown = Scheduled in the Factory", dec(sat, "approve").json().get("status") == "scheduled")
    ph = posts[2]
    c.post(f"/api/marketing/posts/{ph['id']}/shown", json={"version": ph["version"]})
    check("Marketing: a placeholder can't be approved", "placeholder" in dec(ph, "approve").json()["message"])
    check("Marketing: Approve all refused until every post is shown",
          c.post(f"/api/marketing/batches/{mk['batch']['id']}/approve-all", json={"items": []}).status_code == 409)
    acts = c.get("/api/activity").json()
    check("activity log has the story", any(x["kind"] == "job.verified" for x in acts)
          and any(x["kind"] == "agent.connected" for x in acts))
    failed = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(failed)} of {len(results)} end-to-end checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
