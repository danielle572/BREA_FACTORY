"""A throwaway local PostgreSQL for tests and the local demo, using the binaries that ship inside the pgserver
package (no install). It listens ONLY on 127.0.0.1 at a fixed port (tests 8771, demo 8772), trusts local
connections, and is stopped and its folder deleted when the run ends (pass, fail or Ctrl-C). Leftovers from a run
that was killed outright are swept at the next start (only folders with our prefix whose owner process is gone)."""
import atexit
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import psutil

PREFIX = "switchboard_test_pg_"
TMP = Path(tempfile.gettempdir())
STARTED: list[Path] = []


def _bin(name: str) -> str:
    from pgserver._commands import POSTGRES_BIN_PATH
    exe = name + (".exe" if os.name == "nt" else "")
    return str(Path(POSTGRES_BIN_PATH) / exe)


def _owner_alive(d: Path) -> bool:
    try:
        o = json.loads((d / "owner.json").read_text())
        p = psutil.Process(o["pid"])
        return p.is_running() and abs(p.create_time() - o["created"]) < 1
    except Exception:
        return False


def _stop(data: Path) -> None:
    if (data / "postmaster.pid").exists():
        subprocess.run([_bin("pg_ctl"), "stop", "-D", str(data), "-m", "fast", "-w", "-t", "30"],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


def sweep() -> None:
    for d in TMP.glob(PREFIX + "*"):
        if d.is_dir() and not _owner_alive(d):
            try:
                _stop(d / "data")
            except Exception:
                pass
            shutil.rmtree(d, ignore_errors=True)


class LocalPostgres:
    def __init__(self, port: int):
        if not 8770 <= port <= 8779:
            raise ValueError("local tests use ports 8770-8779 only")
        self.port = port
        self.root = Path(tempfile.mkdtemp(prefix=PREFIX))
        self.data = self.root / "data"
        me = psutil.Process()
        (self.root / "owner.json").write_text(json.dumps({"pid": me.pid, "created": me.create_time()}))
        STARTED.append(self.root)
        self.done = False

    def start(self) -> str:
        subprocess.run([_bin("initdb"), "-D", str(self.data), "-U", "postgres", "-A", "trust", "-E", "UTF8",
                        "--no-locale"], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=120)
        log = self.root / "pg.log"
        # On Windows the server inherits pg_ctl's handles: never give it pipes (a pipe that stays open hangs the run).
        with open(self.root / "pg_ctl.out", "wb") as out:
            subprocess.run([_bin("pg_ctl"), "start", "-D", str(self.data), "-l", str(log), "-w", "-t", "60",
                            "-o", f"-p {self.port} -c listen_addresses=127.0.0.1"],
                           check=True, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, timeout=90)
        atexit.register(self.finish)
        return self.url

    @property
    def url(self) -> str:
        return f"postgresql://postgres@127.0.0.1:{self.port}/postgres"

    def finish(self) -> None:
        if self.done:
            return
        self.done = True
        try:
            _stop(self.data)
        finally:
            time.sleep(0.3)
            shutil.rmtree(self.root, ignore_errors=True)


def start(port: int) -> LocalPostgres:
    sweep()
    pg = LocalPostgres(port)
    pg.start()
    return pg
