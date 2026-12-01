# Night shift (Windows scripts on the Aurora)

Nothing here is registered or scheduled by the build. Dee runs `register_night_shift.ps1 -Apply` when she's ready.

| Script | What it does | Switch |
|---|---|---|
| `run_night_shift.ps1` | Runs the rest in order | — |
| `backup.ps1` | Incremental copy of every Desktop lane folder + EMPIRE_COMMAND + C:\BREA_UNREAL (no DerivedDataCache / Intermediate / Saved) to `D:\BreaBackup`. robocopy without /MIR or /PURGE: never deletes at the source, never deletes in the backup. Checks the D: label first. | NIGHT_BACKUP |
| `cleanup_report.ps1` | REPORT only: stale test DBs, leftover temp folders, old/big logs, archive candidates. Moves and deletes go through switchboard approval. | NIGHT_CLEANUP |
| `watch.ps1` | RAM, VRAM (nvidia-smi query), disks, avatar memory; notes if the DRAFT restart rule would have fired | read-only |
| `morning_summary.ps1` | Writes `reports\morning_summary_latest.md` (shown in the Night shift room) | — |
| `register_night_shift.ps1` | For Dee: registers "BREA Night Shift" daily 2:30 AM (dry run unless `-Apply`) | — |

Switches are read from `..\aurora_agent\switches_seen.json` (written by the Aurora agent). Missing or more than a day
old = OFF, so with no agent running nothing is copied and no report is made.

Note: the backup copies the lane folders as they are, so files like `.env` that live in a lane are in the backup too
(on Dee's own D: drive). That's what makes it a full restore.
