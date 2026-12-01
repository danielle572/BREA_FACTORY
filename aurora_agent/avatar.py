"""Brea's avatar levers (Launcher Room): Start Brea, Stop Brea, Restart Brea (Dee, 2026-12-01).

Fixed commands only, never a shell string:
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\\BREA_UNREAL\\BreaControl\\brea_start.ps1   (or brea_stop.ps1)
- Each script's SHA-256 is pinned on the switchboard. The pins come with every lever frame and are checked HERE, on
  disk, right before running: a changed script is refused until Dee approves the new fingerprint.
- The scripts are also re-read for kill-by-name commands (rooms.kill_by_name) and refused if any appear.
- Restart = stop, confirm she's gone, then start. At most once per 15 minutes (checked on the switchboard and here),
  so it never fights the watchdog's 3-in-15 limit. Starting from a lever (like the Start Brea icon) clears the
  watchdog's restart limits and GAVE_UP.
- The result is reported in plain words from the exit code, plus the latest watchdog.log lines (read-only).
- This module never edits anything in the avatar lane's folder."""
import hashlib
import subprocess
import time
from pathlib import Path

import psutil

import collect
import rooms

SCRIPTS = {"start": "brea_start.ps1", "stop": "brea_stop.ps1"}
RESTART_GAP_S = 15 * 60
START_MSG = {
    0: "OK - Brea is up and connected.",
    2: "Not started - packaging or test work is running (busy). Try again when it's done.",
    3: "Not started - PAUSE appeared while starting (someone stopped her on purpose).",
    4: "Not started - another program holds her port.",
    5: "Failed - the signalling server didn't come up.",
    6: "Failed - Brea closed while starting.",
    7: "Failed - Brea didn't connect in time.",
    8: "BLOCKED by Smart App Control - NOT retried. Dee must allow her exe in Windows first.",
}
STOP_MSG = {
    0: "OK - Brea and her signalling server are stopped. PAUSE is set, so the watchdog leaves her alone.",
    1: "Not fully stopped - some of her processes or ports are still up.",
}
_last_restart = {"at": 0.0}


def control_dir(cfg) -> Path:
    return Path(cfg.get("avatar_control_dir", r"C:\BREA_UNREAL\BreaControl"))


def sha256(path: Path) -> str | None:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def fingerprints(cfg) -> dict:
    d = control_dir(cfg)
    return {name: sha256(d / name) for name in SCRIPTS.values()}


def watchdog_tail(cfg, n=8, window=16384) -> list[str]:
    """The last n lines of the avatar lane's watchdog.log, read-only (shared read; the watchdog keeps writing)."""
    try:
        with open(control_dir(cfg) / "watchdog.log", "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - window))
            lines = f.read().decode("utf-8", errors="replace").splitlines()
        return [l[:200] for l in lines[-n:]]
    except OSError:
        return []


def check_script(cfg, action: str, pins: dict) -> tuple[Path | None, str]:
    name = SCRIPTS[action]
    path = control_dir(cfg) / name
    if not path.is_file():
        return None, f"{name} isn't there."
    want = (pins or {}).get(name)
    if not want:
        return None, f"No approved fingerprint for {name}. Nothing ran."
    got = sha256(path)
    if got != want:
        return None, f"{name} has changed since Dee approved it (fingerprint {str(got)[:12]}...). Refused until Dee approves the new fingerprint."
    text = path.read_text(encoding="utf-8", errors="replace")
    why = rooms.kill_by_name(text)
    if why:
        return None, f"{name} {why} Refused."
    return path, ""


def run_script(cfg, path: Path, timeout: int):
    ps = cfg.get("powershell", "powershell.exe")
    argv = [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)]     # fixed argv; never a shell string
    p = subprocess.run(argv, cwd=str(path.parent), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=timeout)
    return p.returncode


def brea_gone(cfg) -> bool:
    exe = collect.avatar_exe(cfg).lower()
    return not any((p.info.get("name") or "").lower() == exe for p in psutil.process_iter(["name"]))


def run(cfg, action: str, pins: dict) -> dict:
    """-> {ok, code, message, watchdog}. Never raises."""
    try:
        if action == "restart":
            if time.time() - _last_restart["at"] < RESTART_GAP_S:
                return done(cfg, False, None, "Restart refused - at most once every 15 minutes.")
            stop_path, why = check_script(cfg, "stop", pins)
            start_path, why2 = check_script(cfg, "start", pins)
            if not stop_path or not start_path:
                return done(cfg, False, None, why or why2)
            _last_restart["at"] = time.time()
            code = run_script(cfg, stop_path, 120)
            if code != 0:
                return done(cfg, False, code, "Restart stopped at step 1: " + STOP_MSG.get(code, f"stop ended with {code}.") + " She was NOT started.")
            for _ in range(20):
                if brea_gone(cfg):
                    break
                time.sleep(1)
            else:
                return done(cfg, False, code, "Restart stopped: she was still running after the stop, so she was NOT started again.")
            code = run_script(cfg, start_path, 300)
            return done(cfg, code == 0, code, "Restarted. " + START_MSG.get(code, f"Start ended with code {code}."))
        if action not in SCRIPTS:
            return done(cfg, False, None, "Unknown lever.")
        path, why = check_script(cfg, action, pins)
        if not path:
            return done(cfg, False, None, why)
        code = run_script(cfg, path, 300 if action == "start" else 120)
        msgs = START_MSG if action == "start" else STOP_MSG
        return done(cfg, code == 0, code, msgs.get(code, f"{SCRIPTS[action]} ended with code {code}."))
    except subprocess.TimeoutExpired:
        return done(cfg, False, None, "It took too long and was left running; check the watchdog log.")
    except Exception as e:
        return done(cfg, False, None, f"Couldn't run it ({type(e).__name__}).")


def done(cfg, ok, code, message) -> dict:
    return {"ok": bool(ok), "code": code, "message": message, "watchdog": watchdog_tail(cfg)}
