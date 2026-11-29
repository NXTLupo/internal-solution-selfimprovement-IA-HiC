# IA Next Local: keep the computer awake only while scheduled work needs it (29 Nov 2026).
#
# A laptop that sleeps at night runs nothing at night. Every minute this script asks IA Next whether a scheduled run is
# running or due within twenty minutes (GET /api/schedules/awake). While it is, the script holds the computer awake
# (SetThreadExecutionState with ES_SYSTEM_REQUIRED, the same request a media player makes; the screen may still turn
# off). When nothing is due it lets go, so the computer sleeps as usual. On battery it never holds the computer awake
# unless "Run on battery" is switched on in IA Next's Scheduled work settings.
#
# To wake a sleeping computer for a run, Windows needs a wake timer: register_schedule_helpers.ps1 -WakeAt "00:55"
# adds one that starts this script shortly before the sleep window's first runs.
#
# Run by hand:  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\keep_awake_for_schedules.ps1
param(
    [string]$Url = "http://127.0.0.1:9460/api/schedules/awake",
    [int]$IntervalSeconds = 60,
    [string]$StatusFile = "D:\ia-next-local-models\host-probe\awake.json"
)
$ErrorActionPreference = "SilentlyContinue"
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class IaNextAwake {
    [DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint flags);
}
"@
$ES_CONTINUOUS = [uint32]2147483648
$ES_SYSTEM_REQUIRED = [uint32]1
$held = $false
while ($true) {
    $want = $false
    try {
        $r = Invoke-RestMethod -Uri $Url -TimeoutSec 10
        $onBattery = [System.Windows.Forms.SystemInformation]::PowerStatus.PowerLineStatus -eq "Offline"
        $want = [bool]$r.awake -and (-not $onBattery -or [bool]$r.on_battery_too)
    } catch { $want = $false }
    if ($want -and -not $held) {
        [IaNextAwake]::SetThreadExecutionState($ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED) | Out-Null
        $held = $true
        Write-Host "$(Get-Date -Format s) holding the computer awake for scheduled work"
    } elseif (-not $want -and $held) {
        [IaNextAwake]::SetThreadExecutionState($ES_CONTINUOUS) | Out-Null
        $held = $false
        Write-Host "$(Get-Date -Format s) released: nothing scheduled is due"
    }
    # what this helper is doing, for IA Next's Scheduled work panel (read-only in the container at /host-probe)
    try { (@{ ts = [double][DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); held = $held; wanted = $want } | ConvertTo-Json -Compress) |
          Set-Content -Path $StatusFile -Encoding utf8 } catch { }
    Start-Sleep -Seconds $IntervalSeconds
}
