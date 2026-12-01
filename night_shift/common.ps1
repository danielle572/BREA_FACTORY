# Shared helpers for the night shift. Dot-source it:  . "$PSScriptRoot\common.ps1"
# Windows PowerShell 5.1 compatible. Nothing here deletes, moves or stops anything.

$ErrorActionPreference = 'Stop'
$NightRoot = $PSScriptRoot

function Get-NightConfig {
    Get-Content -Raw -Encoding UTF8 (Join-Path $NightRoot 'night_config.json') | ConvertFrom-Json
}

function Get-NightDir([string]$name) {
    $p = Join-Path $NightRoot $name
    if (-not (Test-Path $p)) { New-Item -ItemType Directory -Path $p | Out-Null }
    return $p
}

function Write-NightLog([string]$script, [string]$line) {
    $dir = Get-NightDir 'logs'
    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Encoding UTF8 -Path (Join-Path $dir "$script.log") -Value "$stamp  $line"
}

# A switch is ON only if the Aurora agent saw it ON recently (switches_seen.json). Missing / old = OFF.
function Test-NightSwitch([string]$key) {
    $cfg = Get-NightConfig
    $path = Join-Path $NightRoot $cfg.switches_file
    if (-not (Test-Path $path)) { return $false }
    try {
        $seen = Get-Content -Raw -Encoding UTF8 $path | ConvertFrom-Json
    } catch { return $false }
    $ageHours = ((Get-Date) - (Get-Item $path).LastWriteTime).TotalHours
    if ($ageHours -gt [double]$cfg.switches_max_age_hours) { return $false }
    $value = $seen.switches.$key
    return ($value -eq $true)
}

function Write-NightJson([string]$name, $obj) {
    $dir = Get-NightDir 'reports'
    $tmp = Join-Path $dir "$name.tmp"
    $obj | ConvertTo-Json -Depth 6 | Set-Content -Encoding UTF8 -Path $tmp
    Move-Item -Force -Path $tmp -Destination (Join-Path $dir $name)
}

function Write-NightText([string]$name, [string]$text) {
    $dir = Get-NightDir 'reports'
    $tmp = Join-Path $dir "$name.tmp"
    Set-Content -Encoding UTF8 -Path $tmp -Value $text
    Move-Item -Force -Path $tmp -Destination (Join-Path $dir $name)
}
