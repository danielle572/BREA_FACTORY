<#
  The whole night shift, in order: watch -> backup (if NIGHT_BACKUP) -> cleanup report (if NIGHT_CLEANUP) -> watch
  -> morning summary. This is what register_night_shift.ps1 schedules. Safe to run by hand.
#>
. "$PSScriptRoot\common.ps1"
Write-NightLog 'night' 'Night shift starting.'
& "$PSScriptRoot\watch.ps1" | Out-Null
# The Factory backup is RETIRED (2026-12-01): the avatar lane's brea_backup.ps1 is the one backup. We only report on it.
try { & "$PSScriptRoot\backup_report.ps1" } catch { Write-NightLog 'night' ("Backup report error: " + $_.Exception.Message) }
try { & "$PSScriptRoot\cleanup_report.ps1" } catch { Write-NightLog 'night' ("Cleanup report error: " + $_.Exception.Message) }
& "$PSScriptRoot\watch.ps1" | Out-Null
& "$PSScriptRoot\morning_summary.ps1" | Out-Null
Write-NightLog 'night' 'Night shift done.'
