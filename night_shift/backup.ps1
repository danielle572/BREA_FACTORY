<#
  RETIRED 2026-12-01 (Dee's decision): the single backup to D: is the avatar lane's
  C:\BREA_UNREAL\health\brea_backup.ps1, which keeps key and password files encrypted. The Factory only REPORTS on it
  (backup_report.ps1). This file is kept for the record and refuses to run.
#>


<#
  NIGHT BACKUP: an incremental copy of every Desktop lane folder (EMPIRE_COMMAND included) and C:\BREA_UNREAL
  (without DerivedDataCache, Intermediate, Saved) to D:\BreaBackup.

  NEVER deletes: robocopy runs WITHOUT /MIR, /PURGE, /MOV or /MOVE. Nothing at the source is touched, and nothing
  already in the backup is removed (a file deleted on the Desktop stays in the backup). Uncommitted and untracked files
  are copied because the working folders themselves are copied (.git included).
  Regenerable folders (.venv, node_modules, __pycache__) are skipped (see night_config.json).

  Does nothing unless the NIGHT_BACKUP switch is on (as last seen by the Aurora agent).
  Checks the destination drive's label first, so it never writes to the wrong drive.

  -DryRun                 list what would be copied (robocopy /L), copy nothing
  -Destination <path>     override (tests use a temp folder)
  -IgnoreSwitchForTest    tests only; refused when the destination is on D:
#>
param(
    [switch]$DryRun,
    [string]$Destination = '',
    [switch]$IgnoreSwitchForTest,
    [string]$DesktopOverride = '',
    [string]$UnrealOverride = '',
    [switch]$SkipUnreal
)
# RETIRED (2026-12-01): refuse before doing anything.
Write-Output 'RETIRED: the Factory backup is retired (Dee, 2026-12-01). The single backup to D: is the avatar lane''s C:\BREA_UNREAL\health\brea_backup.ps1. Nothing was copied.'
exit 9
. "$PSScriptRoot\common.ps1"
$cfg = Get-NightConfig
$dest = if ($Destination) { $Destination } else { $cfg.destination }
$desk = if ($DesktopOverride) { $DesktopOverride } else { $cfg.desktop }
$unreal = if ($UnrealOverride) { $UnrealOverride } else { $cfg.unreal_source }

if ($IgnoreSwitchForTest) {
    if ($dest -match '^[Dd]:') { Write-Output 'Refused: -IgnoreSwitchForTest never writes to D:.'; exit 2 }
} elseif (-not (Test-NightSwitch 'NIGHT_BACKUP')) {
    Write-NightLog 'backup' 'NIGHT_BACKUP is off - did nothing.'
    Write-NightJson 'backup_latest.json' @{ at = (Get-Date).ToString('s'); ran = $false; why = 'switch off' }
    Write-Output 'NIGHT_BACKUP is off - did nothing.'
    exit 0
}

# The right drive? (only when backing up to a drive root's folder, i.e. the real D:\BreaBackup)
if ($dest -match '^([A-Za-z]):') {
    $letter = $Matches[1]
    $vol = Get-Volume -DriveLetter $letter -ErrorAction SilentlyContinue
    if (-not $vol) { Write-NightLog 'backup' "Drive ${letter}: not found - did nothing."; Write-Output "Drive ${letter}: not found."; exit 3 }
    if (-not $IgnoreSwitchForTest -and $vol.FileSystemLabel -ne $cfg.destination_label) {
        Write-NightLog 'backup' "Drive ${letter}: is labelled '$($vol.FileSystemLabel)', not '$($cfg.destination_label)' - did nothing."
        Write-Output 'Wrong drive label - did nothing.'
        exit 4
    }
}
if (-not (Test-Path $dest)) { New-Item -ItemType Directory -Path $dest | Out-Null }

$logDir = Get-NightDir 'logs'
$rlog = Join-Path $logDir ("robocopy_{0}.log" -f (Get-Date -Format 'yyyyMMdd'))
# NOTE: never /MIR, /PURGE, /MOV, /MOVE. /E copies sub-folders; changed files only (incremental).
$common = @('/E', '/COPY:DAT', '/DCOPY:T', '/R:1', '/W:2', '/XJ', '/FFT', '/NP', '/NDL', '/NFL', '/MT:4', "/LOG+:$rlog")
if ($DryRun) { $common += '/L' }

function Invoke-Copy([string]$src, [string]$dst, [string[]]$excludeDirs) {
    $rcArgs = @($src, $dst) + $common
    if ($excludeDirs.Count -gt 0) { $rcArgs += '/XD'; $rcArgs += $excludeDirs }
    foreach ($bad in @('/MIR', '/PURGE', '/MOV', '/MOVE')) { if ($rcArgs -contains $bad) { throw "refusing $bad" } }
    $p = Start-Process -FilePath 'robocopy.exe' -ArgumentList ($rcArgs | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) `
        -NoNewWindow -PassThru -Wait
    return $p.ExitCode
}

$started = Get-Date
$results = @()
foreach ($name in $cfg.lane_folders) {
    $src = Join-Path $desk $name
    if (-not (Test-Path $src)) { $results += @{ source = $name; code = -1; note = 'not found' }; continue }
    $code = Invoke-Copy $src (Join-Path $dest ("Desktop\" + $name)) @($cfg.lane_exclude_dirs)
    $results += @{ source = $name; code = $code; ok = ($code -lt 8) }
}
if (-not $SkipUnreal -and (Test-Path $unreal)) {
    $code = Invoke-Copy $unreal (Join-Path $dest 'BREA_UNREAL') @($cfg.unreal_exclude_dirs)
    $results += @{ source = 'BREA_UNREAL'; code = $code; ok = ($code -lt 8) }
}
$failed = @($results | Where-Object { $_.code -ge 8 }).Count
$summary = @{ at = (Get-Date).ToString('s'); ran = $true; dry_run = [bool]$DryRun; minutes = [math]::Round(((Get-Date) - $started).TotalMinutes, 1);
              folders = $results.Count; failed = $failed; results = $results }
Write-NightJson 'backup_latest.json' $summary
Write-NightLog 'backup' ("Backup done: {0} folders, {1} failed, {2} min{3}" -f $results.Count, $failed, $summary.minutes, $(if ($DryRun) { ' (dry run)' } else { '' }))
Write-Output ("Backup done: {0} folders, {1} failed" -f $results.Count, $failed)
if ($failed -gt 0) { exit 1 } else { exit 0 }
