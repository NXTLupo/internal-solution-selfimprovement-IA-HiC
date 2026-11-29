# IA Next Local: start the GPU probe and the keep-awake helper at logon (29 Nov 2026).
#
#   scripts\register_schedule_helpers.ps1                 register both for the current user, at logon, hidden
#   scripts\register_schedule_helpers.ps1 -WakeAt 00:55   also wake the computer from sleep at 00:55 each night (AC only)
#   scripts\register_schedule_helpers.ps1 -Unregister     remove all of them
#
# Each is a Task Scheduler task under \IA Next\ for this user only, with no administrator rights. Nothing else on the
# computer changes. Remove them any time with -Unregister.
param([switch]$Unregister, [string]$WakeAt = "")
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$folder = "\IA Next\"
$names = @("GPU probe", "Keep awake for scheduled work", "Wake for scheduled work")
if ($Unregister) {
    foreach ($n in $names) { Unregister-ScheduledTask -TaskPath $folder -TaskName $n -Confirm:$false -ErrorAction SilentlyContinue }
    Write-Host "Removed the IA Next helper tasks."
    return
}
$user = "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$logon = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
foreach ($pair in @(@("GPU probe", "gpu_probe.ps1"), @("Keep awake for scheduled work", "keep_awake_for_schedules.ps1"))) {
    $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\$($pair[1])`""
    Register-ScheduledTask -TaskPath $folder -TaskName $pair[0] -Action $act -Trigger $logon -Settings $settings -Principal $principal -Force | Out-Null
    Start-ScheduledTask -TaskPath $folder -TaskName $pair[0]
    Write-Host "Registered and started: $($pair[0])"
}
if ($WakeAt) {
    $wake = New-ScheduledTaskSettingsSet -WakeToRun -ExecutionTimeLimit ([TimeSpan]::FromHours(8)) -MultipleInstances IgnoreNew
    $at = New-ScheduledTaskTrigger -Daily -At $WakeAt
    $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\keep_awake_for_schedules.ps1`""
    Register-ScheduledTask -TaskPath $folder -TaskName "Wake for scheduled work" -Action $act -Trigger $at -Settings $wake -Principal $principal -Force | Out-Null
    Write-Host "Registered: wake the computer at $WakeAt each night (Windows wakes it only on AC power when 'Allow wake timers' is on)."
}
