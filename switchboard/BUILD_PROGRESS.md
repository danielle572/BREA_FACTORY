# Factory Switchboard — build progress

Spec: `EMPIRE_COMMAND\specpacks\SPECPACK_FACTORY_SWITCHBOARD.md` (decided Nov 30, 2026; target Jan 18, 2027).
On "continue": read this file, then pick up at the first unchecked part.

## Parts
- [x] Part 0 — spec written
- [x] Part 1 — switchboard core: config, Postgres + migrations, append-only activity log, switches, owner sign-in, signatures
- [x] Part 2 — intake, approvals (Postgres), alerts to Brea (outbox), Brea decisions (voice read-back + tap)
- [x] Part 3 — support cases + DRAFT playbook, benches (cap 3, queue, shelf), artifact check, review room, architect, projects, marketing
- [x] Part 4 — agent link, launchers, vault, file room; aurora_agent\ (agent.py, bench_runner.py, rooms.py, collect.py)
- [x] Part 5 — front end: static/index.html + app.css + app.js + demo.js, 15 rooms incl. Review room
- [x] Part 6 — night_shift\ scripts (backup, cleanup report, watch, morning summary, register script NOT run)
- [ ] Part 7 — notes for other lanes, tests, local demo on 127.0.0.1:8770

## Log
- 2026-11-30: venvs made in switchboard\.venv and aurora_agent\.venv (pinned, same versions as Brea 3).
  No local Postgres install: tests use pgserver's bundled binaries on 127.0.0.1:8771 (demo: 8772).
- 2026-11-30: Parts 1-3 + switchboard side of 4 written; 114 tests pass (pytest, throwaway pg on 8771, cleaned).
  Fixed: pg_ctl start on Windows hung when given pipes (now writes to a file). activity.log param renamed to `about`.
  ENV_VARIABLES.md, tools/make_owner_hash.py, railway.toml written. Architect: anthropic==0.102.0, claude-opus-5-5,
  fallbacks via extra_body (not a named arg in 0.102.0).
- 2026-11-30: Part 4 aurora_agent written; 21 agent tests pass (fake Claude, no network). Avatar exe read from brea_config.ps1.
- 2026-11-30: Part 5 front end written. JS syntax OK; DEMO API smoke 14/14 in Node; 115 switchboard tests pass.
  No browser test (avatar live / GPU rule). '/' redirects to /static/index.html; CSP + no-framing headers.
- 2026-11-30: Part 6 tested on temp folders only: switch off = nothing; -IgnoreSwitchForTest refuses D:; copy keeps
  backup-only files; incremental update; .venv skipped; cleanup report/watch/summary written; register = dry run only.
  D:\BreaBackup untouched (holds _healthcheck + DRIVE_ID.json from Nov 21, not ours).
