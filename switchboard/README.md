# Factory Switchboard

Spec: `EMPIRE_COMMAND\specpacks\SPECPACK_FACTORY_SWITCHBOARD.md`. Progress: `BUILD_PROGRESS.md`.
Variables (names only): `ENV_VARIABLES.md`. Every switch starts OFF. Nothing is deployed.

## See it
- **DEMO, no server:** double-click `static\index.html` (sample data only; works offline).
- **LIVE, on this PC:** `.venv\Scripts\python.exe tools\run_local_demo.py` then open http://127.0.0.1:8770 ,
  tap DEMO to switch to LIVE, sign in with the one-run password it prints. Ctrl+C stops everything it started.
  It uses a throwaway Postgres (127.0.0.1:8772), a temp desktop and a fake Claude, so no real lane is touched.
- **Checks:** `.venv\Scripts\python.exe tools\run_local_demo.py --check` (22 end-to-end checks).

## Tests
`.venv\Scripts\python.exe -m pytest` (throwaway Postgres on 127.0.0.1:8771, removed after) and
`..\aurora_agent\.venv\Scripts\python.exe -m pytest` in `aurora_agent\` (fake Claude, no network).

## Move Day (Dee)
1. Railway: new service from `switchboard\` + Postgres; set the variables in `ENV_VARIABLES.md`.
2. Aurora: `aurora_agent\agent.py --make-key` -> `AGENT_KEY_SHA256`; copy `agent_config.example.json` to `agent_config.json`.
3. Turn switches on one at a time, proving each on the phone.
4. When ready: `night_shift\register_night_shift.ps1 -Apply`.
