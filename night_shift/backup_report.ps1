<#
  BACKUP REPORT (read-only). Since 2026-12-01 the ONE backup to D: is the avatar lane's
  C:\BREA_UNREAL\health\brea_backup.ps1. This script never runs it and never writes near it: it only READS its log
  (backup_log.csv: time,result,summary,problems) and the BACKUP lines in health.log, and looks up D: free space.
  Writes reports\backup_report_latest.json for the morning summary and the switchboard's Night shift room.
  Does nothing unless the NIGHT_BACKUP switch ("report on the avatar lane's backup") is on.

  -IgnoreSwitchForTest  -CsvOverride <path>  -HealthLogOverride <path>    (tests only)
#>
param([switch]$IgnoreSwitchForTest, [string]$CsvOverride = '', [string]$HealthLogOverride = '')
. "$PSScriptRoot\common.ps1"
$cfg = Get-NightConfig
if (-not $IgnoreSwitchForTest -and -not (Test-NightSwitch 'NIGHT_BACKUP')) {
    Write-NightLog 'backup_report' 'NIGHT_BACKUP is off - did nothing.'
    Write-Output 'NIGHT_BACKUP is off - did nothing.'
    exit 0
}
$ab = $cfg.avatar_backup
$csv = if ($CsvOverride) { $CsvOverride } else { $ab.log_csv }
$hlog = if ($HealthLogOverride) { $HealthLogOverride } else { $ab.health_log }

$out = [ordered]@{ at = (Get-Date).ToString('s'); source = $ab.script; ran = $false; last_run = $null; result = 'no run yet';
                   summary = $null; files_new = $null; files_changed = $null; removed_at_source = $null; gb = $null;
                   errors = @(); d_free_gb = $null; d_found = $false; recent_log = @() }

# 1. the backup's own log (newest line)
if (Test-Path -LiteralPath $csv) {
    $rows = @(Import-Csv -LiteralPath $csv)
    if ($rows.Count) {
        $last = $rows[-1]
        $out.ran = $true; $out.last_run = $last.time; $out.result = $last.result; $out.summary = $last.summary
        if ($last.summary -match '(\d+) new, (\d+) changed, (\d+) removed at the source; ([\d.,]+) GB') {
            $out.files_new = [int]$Matches[1]; $out.files_changed = [int]$Matches[2]
            $out.removed_at_source = [int]$Matches[3]; $out.gb = $Matches[4]
        }
        if ($last.problems) { $out.errors = @($last.problems -split ' \| ' | Where-Object { $_ }) }
    }
}
# 2. the latest BACKUP lines in health.log (tail only)
if (Test-Path -LiteralPath $hlog) {
    $out.recent_log = @(Get-Content -LiteralPath $hlog -Tail 400 | Where-Object { $_ -match '\bBACKUP\b' } | Select-Object -Last 6)
}
# 3. the backup drive: the volume carrying the avatar lane's DRIVE_ID.json marker
$vol = Get-Volume -ErrorAction SilentlyContinue | Where-Object { $_.DriveLetter -and (Test-Path ("{0}:\{1}" -f $_.DriveLetter, $ab.drive_marker)) } | Select-Object -First 1
if ($vol) { $out.d_found = $true; $out.d_free_gb = [math]::Round($vol.SizeRemaining / 1GB, 1); $out.drive = "$($vol.DriveLetter):" }

Write-NightJson 'backup_report_latest.json' $out
$line = if ($out.ran) { "Backup ($($out.last_run)): $($out.result) - $($out.summary)" } else { 'Backup: the avatar lane''s backup has not run yet' }
Write-NightLog 'backup_report' $line
Write-Output $line
