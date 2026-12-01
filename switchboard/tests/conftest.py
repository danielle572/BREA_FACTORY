"""Tests run against a throwaway local Postgres on 127.0.0.1:8771 (tests/pg_local.py), never Railway."""
import base64
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import auth
from app.config import Config
from app.db import Database, migrate

PASSWORD = "test-only-password"
HDR = {"X-Switchboard": "1"}


@pytest.fixture(scope="session")
def pg_url():
    from tests import pg_local
    pg = pg_local.start(8771)
    try:
        yield pg.url
    finally:
        pg.finish()


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    from tests import pg_local
    left = [str(d) for d in pg_local.STARTED if d.exists()]
    if left:
        print(f"\nLEFTOVER test Postgres after the run: {left}")
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture
def db_url(pg_url):
    with psycopg.connect(pg_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    migrate(pg_url)
    with psycopg.connect(pg_url, autocommit=True) as conn:      # lanes normally arrive from the Aurora's real folders
        conn.execute("INSERT INTO lanes (key, name, folder) VALUES ('BREA3', 'Brea 3', 'BREA3'),"
                     " ('BREA_FACTORY', 'Factory', 'BREA_FACTORY') ON CONFLICT DO NOTHING")
    return pg_url


@pytest.fixture
def db(db_url):
    d = Database(db_url)
    d.open()
    yield d
    d.close()


def make_cfg(url, **over):
    base = dict(database_url=url, session_secret="test-session-only",
                owner_password_hash=auth.make_hash(PASSWORD, b"0123456789abcdef", n=2 ** 10),
                agent_key_sha256="", intake_secrets={"boss_hq": ["boss-test"], "brea_hq": ["brea-test"]},
                brea3_alert_url="", factory_to_brea3_secret=["f2b-test"], brea3_to_factory_secret=["b2f-test"],
                environment="local", background=False)
    base.update(over)
    return Config(**base)


@pytest.fixture
def cfg(db_url):
    return make_cfg(db_url)


@pytest.fixture
def client(db, cfg):
    from app.main import create_app
    app = create_app(cfg, db)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def signed_in(client):
    r = client.post("/api/login", json={"password": PASSWORD})
    assert r.status_code == 200
    return client


def turn_on(db, *keys):
    with db.connection() as conn:
        for k in keys:
            conn.execute("UPDATE switches SET is_on = true WHERE key = %s", (k,))


def envelope(ct_bytes=b"\x01" * 40):
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "kdf": "PBKDF2-SHA256", "iter": 600000, "salt": b(os.urandom(16)), "iv": b(os.urandom(12)),
            "ct": b(ct_bytes)}
