<#
  MORNING SUMMARY: one short page from last night's backup result, cleanup report and watch numbers.
  Written to reports\morning_summary_latest.md (the Aurora agent shows it in the switchboard's Night shift room).
#>
. "$PSScriptRoot\common.ps1"
$reports = Get-NightDir 'reports'
function ReadJson($name) { $p = Join-Path $reports $name; if (Test-Path $p) { Get-Content -Raw -Encoding UTF8 $p | ConvertFrom-Json } else { $null } }
$b = ReadJson 'backup_latest.json'
$w = ReadJson 'watch_latest.json'
$cleanPath = Join-Path $reports 'cleanup_report_latest.md'

$lines = @("# Morning summary - $((Get-Date).ToString('dddd, MMM d'))", '')
if (-not $b) { $lines += '- Backup: no run yet' }
elseif (-not $b.ran) { $lines += "- Backup: did not run ($($b.why))" }
else { $lines += ("- Backup: {0} folders, {1} failed, {2} min{3}" -f $b.folders, $b.failed, $b.minutes, $(if ($b.dry_run) { ' (dry run)' } else { '' })) }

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
