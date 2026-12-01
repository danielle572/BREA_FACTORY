# Night shift (Windows scripts on the Aurora)

Nothing here is registered or scheduled by the build. Dee runs `register_night_shift.ps1 -Apply` when she's ready.

| Script | What it does | Switch |
|---|---|---|
| `run_night_shift.ps1` | Runs the rest in order | — |
| `backup_report.ps1` | **Reports on the avatar lane's backup** (`C:\BREA_UNREAL\health\brea_backup.ps1`, the ONE backup to D: since 2026-12-01). Reads `health\backup_log.csv` and the BACKUP lines in `health\health.log` (read-only): last run, result, files copied, errors, D: free space. Never runs or changes the avatar lane's backup. | NIGHT_BACKUP |
| `backup.ps1` | **RETIRED 2026-12-01** (Dee's decision). Kept for the record; refuses to run (exit 9). | — |
| `cleanup_report.ps1` | REPORT only: stale test DBs, leftover temp folders, old/big logs, archive candidates. Moves and deletes go through switchboard approval. | NIGHT_CLEANUP |
| `watch.ps1` | RAM, VRAM (nvidia-smi query), disks, avatar memory; notes if the DRAFT restart rule would have fired | read-only |
| `morning_summary.ps1` | Writes `reports\morning_summary_latest.md` (shown in the Night shift room) | — |
| `register_night_shift.ps1` | For Dee: registers "BREA Night Shift" daily 2:30 AM (dry run unless `-Apply`) | — |

Switches are read from `..\aurora_agent\switches_seen.json` (written by the Aurora agent). Missing or more than a day
old = OFF, so with no agent running nothing is copied and no report is made.

Backups: since 2026-12-01 the avatar lane's `brea_backup.ps1` is the single backup to D: (it keeps key and password
files out of the plain copy, in an encrypted archive). Before it's switched on, see
`EMPIRE_COMMAND\handoffs\NOTE_FOR_AVATAR_FROM_FACTORY_SWITCHBOARD_2026-12-01.md`.
