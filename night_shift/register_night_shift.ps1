<#
  FOR DEE TO RUN LATER (the build did NOT run this). Registers ONE scheduled task, "BREA Night Shift", daily at
  2:30 AM, running run_night_shift.ps1 as Dee. It does not touch the old "BREA Factory Startup" task or anything else.

    powershell -ExecutionPolicy Bypass -File register_night_shift.ps1            # shows what it would do
    powershell -ExecutionPolicy Bypass -File register_night_shift.ps1 -Apply     # registers it

  Remove later with:  Unregister-ScheduledTask -TaskName 'BREA Night Shift'
#>
param([switch]$Apply, [string]$At = '2:30AM')
$script = Join-Path $PSScriptRoot 'run_night_shift.ps1'
$name = 'BREA Night Shift'
$action = New-ScheduledTaskAction -Execute 'powershell.exe' `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 6) -MultipleInstances IgnoreNew -Priority 7
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited

Write-Output "Task:     $name"
Write-Output "Runs:     $script"
Write-Output "When:     daily at $At (catches up if the Aurora was off)"
Write-Output "As:       $env:USERNAME, not elevated, runs whether signed in or not (S4U, no password stored)"
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { Write-Output 'Note:     a task with this name already exists; -Apply replaces it.' }
if (-not $Apply) { Write-Output ''; Write-Output 'Nothing registered. Add -Apply to register it.'; exit 0 }
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
    -Description 'Factory night shift: backup to D:\BreaBackup (never deletes), cleanup REPORT, watch, morning summary.' -Force | Out-Null
Write-Output 'Registered.'
