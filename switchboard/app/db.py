"""Postgres: one pool, plain SQL, migrations applied in order at start (each once)."""
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

MIGRATIONS = Path(__file__).parent / "migrations"


def migrate(url: str) -> list[str]:
    applied = []
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY, at timestamptz DEFAULT now())")
        done = {r[0] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
        for f in sorted(MIGRATIONS.glob("*.sql")):
            if f.stem in done:
                continue
            with conn.transaction():
                conn.execute(f.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (f.stem,))
            applied.append(f.stem)
    return applied


class Database:
    def __init__(self, url: str):
        self.url = url
        self.pool: ConnectionPool | None = None

    def open(self):
        self.pool = ConnectionPool(self.url, min_size=1, max_size=8, kwargs={"row_factory": dict_row}, open=True)

    def close(self):
        if self.pool:
            self.pool.close()
            self.pool = None

    @contextmanager
    def connection(self):
        """One transaction: committed on success, rolled back on error."""
        with self.pool.connection() as conn:
            yield conn
