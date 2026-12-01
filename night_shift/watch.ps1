<#
  NIGHT WATCH: RAM, VRAM (nvidia-smi query only), disks, and Brea's avatar memory. Read-only.
  The quiet-hour avatar restart rule is a DRAFT and INACTIVE: this script only notes when it WOULD have fired.
  It never restarts, stops or kills anything.
#>
. "$PSScriptRoot\common.ps1"
$cfg = Get-NightConfig
$w = $cfg.watch
$os = Get-CimInstance Win32_OperatingSystem
$ramPct = [math]::Round((1 - $os.FreePhysicalMemory / $os.TotalVisibleMemorySize) * 100, 1)

$vramPct = $null; $gpuName = $null
try {
    $q = & nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv,noheader,nounits 2>$null
    if ($q) {
        $parts = ($q | Select-Object -First 1).Split(',') | ForEach-Object { $_.Trim() }
        $gpuName = $parts[0]; $vramPct = [math]::Round([double]$parts[1] / [double]$parts[2] * 100, 1)
    }
} catch { }

$cFree = [math]::Round((Get-Volume -DriveLetter C).SizeRemaining / 1GB, 1)
$dVol = Get-Volume -DriveLetter D -ErrorAction SilentlyContinue
$dFree = if ($dVol) { [math]::Round($dVol.SizeRemaining / 1GB, 1) } else { $null }

# Brea's avatar: the exe named in the avatar lane's brea_config.ps1 (one source of truth), else the fallback name
$exe = $w.avatar_exe_fallback
try {
    $m = Select-String -Path $w.avatar_config_ps1 -Pattern "^\`$BreaExe\s*=\s*'([^']+)'" -ErrorAction Stop | Select-Object -First 1
    if ($m) { $exe = [IO.Path]::GetFileName($m.Matches[0].Groups[1].Value) }
} catch { }
$proc = Get-Process -Name ([IO.Path]::GetFileNameWithoutExtension($exe)) -ErrorAction SilentlyContinue | Select-Object -First 1
$avatarGb = if ($proc) { [math]::Round($proc.PrivateMemorySize64 / 1GB, 2) } else { $null }

$warn = @()
if ($ramPct -ge $w.ram_warn_pct) { $warn += "RAM at $ramPct%" }
if ($vramPct -ne $null -and $vramPct -ge $w.vram_warn_pct) { $warn += "VRAM at $vramPct%" }
if ($cFree -lt $w.c_free_warn_gb) { $warn += "C: has only $cFree GB free" }
if ($avatarGb -ne $null -and $avatarGb -ge $w.avatar_private_warn_gb) { $warn += "Avatar memory at $avatarGb GB" }

$rule = $cfg.avatar_restart_rule
$wouldFire = ($avatarGb -ne $null -and $avatarGb -gt $rule.fire_when_private_gb_over)
$obj = @{ at = (Get-Date).ToString('s'); ram_pct = $ramPct; vram_pct = $vramPct; gpu = $gpuName; c_free_gb = $cFree; d_free_gb = $dFree;
          avatar_running = [bool]$proc; avatar_private_gb = $avatarGb; warnings = $warn;
          avatar_rule = @{ active = $false; would_have_fired = $wouldFire; note = 'DRAFT - report only, nothing restarted' } }
Write-NightJson 'watch_latest.json' $obj
$hist = Join-Path (Get-NightDir 'reports') 'watch_history.csv'
if (-not (Test-Path $hist)) { Set-Content -Encoding UTF8 $hist 'at,ram_pct,vram_pct,c_free_gb,avatar_private_gb' }
Add-Content -Encoding UTF8 $hist ("{0},{1},{2},{3},{4}" -f $obj.at, $ramPct, $vramPct, $cFree, $avatarGb)
Write-Output ("Watch: RAM {0}%, VRAM {1}%, C free {2} GB, avatar {3} GB{4}" -f $ramPct, $vramPct, $cFree, $avatarGb, $(if ($warn) { ' - ' + ($warn -join '; ') } else { '' }))
