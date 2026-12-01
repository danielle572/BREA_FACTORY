# Aurora agent

The Aurora's one link OUT to the Factory Switchboard (`wss://<switchboard>/agent`). No inbound ports, no ngrok.
Pattern copied from `C:\BREA_UNREAL\BreaControl\brea_host.py`. Nothing here is registered or started by the build.

What it does: status every 5 s (RAM, processes, avatar memory; VRAM/disks/ports/git/Claude sessions once a minute),
runs up to 3 benches (Claude Code headless with the Factory permission floor), answers File room requests
(read-only, hard-deny list), runs approved launchers (allow-list; Start_Factory.bat permanently banned), and saves the
switch states for the night shift in `switches_seen.json`.

Set up (Dee, on Move Day):
1. `copy agent_config.example.json agent_config.json` and set `switchboard_url`.
2. `.venv\Scripts\python.exe -I agent.py --make-key` -> paste the printed hash into Railway `AGENT_KEY_SHA256`.
3. Start: `.venv\Scripts\pythonw.exe -I agent.py` (logs in `logs\agent.log`, never message contents or the key).
4. Stop: create a file named `HOST_OFF` in this folder.

Lanes: only FACTORY_SCRAP is unlocked. A lane takes jobs only when it's unlocked BOTH here and on the switchboard.
Tests: `.venv\Scripts\python.exe -m pytest` (uses a fake Claude; no real Claude, no network).
