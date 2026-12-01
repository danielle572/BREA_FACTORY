# Quiet-hour avatar restart rule — DRAFT, INACTIVE

**Status:** DRAFT. Needs Dee's review and the avatar lane's agreement. `night_config.json` has `"active": false`,
and no script can restart anything: `watch.ps1` only reports whether the rule *would* have fired.

**Why:** the avatar's memory creeps up over long runs (see the avatar lane's memory notes). A planned restart in quiet
hours, when nobody is watching, is kinder than a crash during the day.

**Proposed rule (for review):**
1. Only between 03:00 and 05:00.
2. Only when the avatar's private memory is over 14 GB (from `watch.ps1`).
3. Only when nobody is viewing (the avatar host reports no open viewer).
4. Only through the avatar lane's own Start Brea / Stop Brea path, never `taskkill` by name, never Start_Factory.bat.
5. Logged in the switchboard's activity log, and in the morning summary.
6. Turning it on needs a switchboard approval (critical, with Dee's written note) and a change to this file by the avatar lane.
