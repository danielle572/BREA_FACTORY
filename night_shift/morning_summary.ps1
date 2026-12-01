<#
  MORNING SUMMARY: one short page from last night's backup result, cleanup report and watch numbers.
  Written to reports\morning_summary_latest.md (the Aurora agent shows it in the switchboard's Night shift room).
#>
. "$PSScriptRoot\common.ps1"
$reports = Get-NightDir 'reports'
function ReadJson($name) { $p = Join-Path $reports $name; if (Test-Path $p) { Get-Content -Raw -Encoding UTF8 $p | ConvertFrom-Json } else { $null } }
$b = ReadJson 'backup_report_latest.json'   # report on the avatar lane's backup (the one backup since 2026-12-01)
$w = ReadJson 'watch_latest.json'
$cleanPath = Join-Path $reports 'cleanup_report_latest.md'

$lines = @("# Morning summary - $((Get-Date).ToString('dddd, MMM d'))", '')
if (-not $b) { $lines += '- Backup (avatar lane): not reported (NIGHT_BACKUP report is off)' }
elseif (-not $b.ran) { $lines += "- Backup (avatar lane): has not run yet$(if ($b.d_found) { "; D: $($b.d_free_gb) GB free" })" }
else {
    $lines += ("- Backup (avatar lane): {0} at {1} - {2}{3}" -f $b.result, $b.last_run, $b.summary, $(if ($b.d_found) { "; D: $($b.d_free_gb) GB free" } else { '; backup drive not plugged in' }))
    if (@($b.errors).Count) { $lines += '- Backup problems: ' + (@($b.errors) -join '; ') }
}

if ((Test-Path $cleanPath) -and ((Get-Item $cleanPath).LastWriteTime -gt (Get-Date).AddHours(-20))) {
    $heads = Select-String -Path $cleanPath -Pattern '^## ' | ForEach-Object { $_.Line.Substring(3) }
    $lines += '- Cleanup report (nothing moved): ' + ($heads -join ', ')
} else { $lines += '- Cleanup report: not made last night' }

if ($w) {
    $lines += ("- Watch: RAM {0}%, VRAM {1}%, C: {2} GB free, avatar {3} GB" -f $w.ram_pct, $w.vram_pct, $w.c_free_gb, $w.avatar_private_gb)
    if ($w.warnings -and @($w.warnings).Count) { $lines += '- Needs a look: ' + (@($w.warnings) -join '; ') }
    if ($w.avatar_rule.would_have_fired) { $lines += '- Avatar restart rule (DRAFT, inactive) would have fired. Nothing was restarted.' }
} else { $lines += '- Watch: no numbers yet' }

Write-NightText 'morning_summary_latest.md' ($lines -join "`r`n")
Write-NightLog 'summary' 'Morning summary written.'
Write-Output ($lines -join "`n")
