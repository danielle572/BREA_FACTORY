# Factory Switchboard — build progress

Spec: `EMPIRE_COMMAND\specpacks\SPECPACK_FACTORY_SWITCHBOARD.md` (decided Nov 30, 2026; target Jan 18, 2027).
On "continue": read this file, then pick up at the first unchecked part.

## Parts
- [x] Part 0 — spec written
- [ ] Part 1 — switchboard core: config, Postgres + migrations, append-only activity log, switches, owner sign-in, signatures
- [ ] Part 2 — intake, approvals (Postgres), alerts to Brea (outbox), Brea decisions (voice read-back + tap)
- [ ] Part 3 — support cases + DRAFT playbook, benches (cap 3, queue, shelf), artifact check, review room, architect, projects, marketing
- [ ] Part 4 — agent link (wss), aurora agent (status, bench runner, file room, launchers), vault
- [ ] Part 5 — front end (painted rooms, 15 pictures, DEMO / LIVE)
- [ ] Part 6 — night shift scripts
- [ ] Part 7 — notes for other lanes, tests, local demo on 127.0.0.1:8770

## Log
- 2026-11-30: venvs made in switchboard\.venv and aurora_agent\.venv (pinned, same versions as Brea 3).
  No local Postgres install: tests use pgserver's bundled binaries on 127.0.0.1:8771 (demo: 8772).
