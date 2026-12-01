<#
  NIGHT CLEANUP: REPORT ONLY. Lists stale test databases, leftover temp folders, old/big logs and archive candidates.
  It never moves, deletes or stops anything. Anything that should move or go is decided on the switchboard's
  Approval desk, by Dee.
  Does nothing unless the NIGHT_CLEANUP switch is on (as last seen by the Aurora agent).
#>
param([switch]$IgnoreSwitchForTest, [string]$DesktopOverride = '', [string]$TempOverride = '')
. "$PSScriptRoot\common.ps1"
$cfg = Get-NightConfig
if (-not $IgnoreSwitchForTest -and -not (Test-NightSwitch 'NIGHT_CLEANUP')) {
    Write-NightLog 'cleanup' 'NIGHT_CLEANUP is off - did nothing.'
    Write-Output 'NIGHT_CLEANUP is off - did nothing.'
    exit 0
}
$desk = if ($DesktopOverride) { $DesktopOverride } else { $cfg.desktop }
$temp = if ($TempOverride) { $TempOverride } else { $env:TEMP }
$now = Get-Date
$lines = @("# Cleanup report (REPORT ONLY) - $($now.ToString('yyyy-MM-dd HH:mm'))", '',
           'Nothing below was moved or deleted. To act on a line, approve it on the switchboard.', '')

function SizeMB($path) {
    try { [math]::Round(((Get-ChildItem -LiteralPath $path -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum) / 1MB, 1) }
    catch { 0 }
}

# 1. Stale test databases (our own prefixes in %TEMP%), and whether a Postgres still holds each one
$pg = @(Get-CimInstance Win32_Process -Filter "Name='postgres.exe'" -ErrorAction SilentlyContinue | ForEach-Object { $_.CommandLine })
$dbs = @()
foreach ($prefix in $cfg.temp_db_prefixes) {
    Get-ChildItem -LiteralPath $temp -Directory -Filter "$prefix*" -ErrorAction SilentlyContinue | ForEach-Object {
        $dir = $_
        $held = @($pg | Where-Object { $_ -and $_ -like "*$($dir.Name)*" }).Count -gt 0
        $dbs += "- $($dir.Name)  ($(SizeMB $dir.FullName) MB, made $($dir.CreationTime.ToString('yyyy-MM-dd')))" + $(if ($held) { '  STILL RUNNING' } else { '' })
    }
}
$lines += "## Stale test databases ($($dbs.Count))"; $lines += $(if ($dbs.Count) { $dbs } else { '- none' }); $lines += ''

# 2. Leftover temp folders (older than N days and over 50 MB), biggest first
$cut = $now.AddDays(-[int]$cfg.temp_folder_days)
$tmp = Get-ChildItem -LiteralPath $temp -Directory -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt $cut } |
    ForEach-Object { [pscustomobject]@{ Name = $_.Name; MB = (SizeMB $_.FullName); When = $_.LastWriteTime } } |
    Where-Object { $_.MB -ge 50 } | Sort-Object MB -Descending | Select-Object -First 20
$lines += "## Leftover temp folders ($(@($tmp).Count))"
$lines += $(if ($tmp) { $tmp | ForEach-Object { "- $($_.Name)  ($($_.MB) MB, last changed $($_.When.ToString('yyyy-MM-dd')))" } } else { '- none' }); $lines += ''

# 3. Old or big logs in the lane folders (two levels deep only, so it stays quick)
$logCut = $now.AddDays(-[int]$cfg.old_log_days)
$logs = foreach ($name in $cfg.lane_folders) {
    $p = Join-Path $desk $name
    if (Test-Path $p) {
        Get-ChildItem -LiteralPath $p -Filter '*.log' -File -Recurse -Depth 2 -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -notmatch '\\(\.venv|node_modules)\\' -and ($_.LastWriteTime -lt $logCut -or $_.Length -gt ([int]$cfg.big_log_mb * 1MB)) }
    }
}
$logs = @($logs | Sort-Object Length -Descending | Select-Object -First 30)
$lines += "## Old or big logs ($($logs.Count))"
$lines += $(if ($logs.Count) { $logs | ForEach-Object { "- $($_.FullName.Replace($desk + '\', ''))  ($([math]::Round($_.Length / 1MB, 1)) MB, $($_.LastWriteTime.ToString('yyyy-MM-dd')))" } } else { '- none' }); $lines += ''

# 4. Archive candidates: backup copies (*.bak, *_BAK*, PRE_*_BAK) older than N days, top level of lanes and BREA_UNREAL
$arcCut = $now.AddDays(-[int]$cfg.archive_days)
$roots = @($cfg.lane_folders | ForEach-Object { Join-Path $desk $_ }) + @($cfg.unreal_source)
$arc = foreach ($r in $roots) {
    if (Test-Path $r) {
        Get-ChildItem -LiteralPath $r -Force -ErrorAction SilentlyContinue |
            Where-Object { ($_.Name -match '(\.bak$|_BAK|^PRE_.*_BAK|_BACKUP)') -and $_.LastWriteTime -lt $arcCut }
    }
}
$arc = @($arc | Select-Object -First 40)
$lines += "## Archive candidates ($($arc.Count))"
$lines += $(if ($arc.Count) { $arc | ForEach-Object { "- $($_.FullName)  ($($_.LastWriteTime.ToString('yyyy-MM-dd')))" } } else { '- none' })

Write-NightText 'cleanup_report_latest.md' ($lines -join "`r`n")
Write-NightLog 'cleanup' ("Report written: {0} test DBs, {1} temp folders, {2} logs, {3} archive candidates" -f $dbs.Count, @($tmp).Count, $logs.Count, $arc.Count)
Write-Output 'Cleanup report written (nothing moved or deleted).'
