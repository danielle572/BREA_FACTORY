# Factory Switchboard

Spec: `EMPIRE_COMMAND\specpacks\SPECPACK_FACTORY_SWITCHBOARD.md`. Progress: `BUILD_PROGRESS.md`.
Variables (names only): `ENV_VARIABLES.md`. Every switch starts OFF. Nothing is deployed.

## See it
- **DEMO, no server:** double-click `static\index.html` (sample data only; works offline).
- **LIVE, on this PC:** `.venv\Scripts\python.exe tools\run_local_demo.py` then open http://127.0.0.1:8770 ,
  tap DEMO to switch to LIVE, sign in with the one-run password it prints. Ctrl+C stops everything it started.
  It uses a throwaway Postgres (127.0.0.1:8772), a temp desktop and a fake Claude, so no real lane is touched.
- **Checks:** `.venv\Scripts\python.exe tools\run_local_demo.py --check` (41 end-to-end checks).

## Tests
`.venv\Scripts\python.exe -m pytest` (throwaway Postgres on 127.0.0.1:8771, removed after) and
`..\aurora_agent\.venv\Scripts\python.exe -m pytest` in `aurora_agent\` (fake Claude, no network).

Pictures (CPU only, one headless Chromium, DEMO data): `tools\screens.py` makes every room at 1440 and 412 wide in
`screens\` (add `--off --tag _off --out screens\switched_off` for the switched-off look); `tools\panel_checks.py` drives
the pickers, New project, titles, warnings and Brea's bubble and must end with every check PASS. Both need
`PLAYWRIGHT_BROWSERS_PATH=.venv\pw-browsers` and `playwright install chromium-headless-shell` once.

## Marketing wing (2026-12-05)
- Design: `MARKETING_WING_DESIGN.html`. Switches `MARKETING` and `MARKETING_BUFFER`, both OFF. Buffer sending isn't built:
  "Scheduled" means queued inside the Factory only.
- Demo: start the local demo, sign in, Switches → MARKETING on, Marketing wing → tap the doors ("Draft next week").
  The **Live list** (left wall) alone decides "Coming soon" (Dee, Dec 5): ticked = live, unticked = a post that mentions
  it must say "Coming soon" or it can't be approved. Launch features start ticked; untick one if it slips. The local
  demo's database is thrown away when it stops, so any unticks last only for that run.
- Cards: `tools\make_marketing_cards.py` remakes `static\marketing\*.jpg`. Videos are read where they live
  (`app\marketing_content.py` VIDEOS, pinned by SHA-256) and are never copied or changed.

## Work areas, job names, Brea (2026-12-01)
- Job names are free text (blank = named from the prompt, `app	itles.py`). Where a job works is picked from the real
  Desktop lane folders plus `Desktop\FACTORY_PROJECTS\` (`appreas.py`, `aurora_agent\projects.py`). Lanes stay
  "locked — needs Dee's OK to unlock"; only FACTORY_SCRAP and New projects are open. Archive = approval, moved to `_archive`.
- Brea's voice and rules: `apprea_persona.md` (edit it freely). Her bubble is `#brea` in `static\index.html`;
  ARCHITECT OFF = a polite "off" answer. The microphone is shown but disabled: voice is a later step.

## Move Day (Dee)
1. Railway: new service from `switchboard\` + Postgres; set the variables in `ENV_VARIABLES.md`.
2. Aurora: `aurora_agent\agent.py --make-key` -> `AGENT_KEY_SHA256`; copy `agent_config.example.json` to `agent_config.json`.
3. Turn switches on one at a time, proving each on the phone.
4. When ready: `night_shift\register_night_shift.ps1 -Apply`.
