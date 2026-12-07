# IA Next Local: start the picture engine when a deliverable needs pictures (2 Dec 2026).
#
# Owner: "make sure this always runs, if not running, when a user requests a deliverable that requires images. This
# should be automated --> scripts/start_image_engine.ps1".
#
# IA Next Local runs in Docker and cannot start a program on this computer. It says when pictures are wanted (a plan
# card for a deck, journey map, personas, an illustrated infographic, a picture or a clip, or a picture about to be
# drawn) at GET /api/pictures/wanted. Every few seconds this script asks. When pictures are wanted and the engine at
# 127.0.0.1:8189 does not answer, it starts scripts\start_image_engine.ps1 hidden, once: that script keeps the engine
# running and restarts it when it sits idle holding graphics memory. Nothing is started while pictures are not wanted.
#
# Started at logon by scripts\register_schedule_helpers.ps1. Run by hand:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\picture_engine_on_demand.ps1
param(
    [string]$Url = "http://127.0.0.1:9460/api/pictures/wanted",
    [string]$Engine = "http://127.0.0.1:8189",
    [int]$IntervalSeconds = 5,
    [int]$RetrySeconds = 180,
    [string]$StatusFile = "D:\ia-next-local-models\host-probe\picture_engine.json"
)
$ErrorActionPreference = "SilentlyContinue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$starter = Join-Path $here "start_image_engine.ps1"
$lastStart = [datetime]::MinValue

function Test-EngineUp {
    try { Invoke-RestMethod "$Engine/system_stats" -TimeoutSec 3 | Out-Null; return $true } catch { return $false }
}

function Test-EngineStarting {
    # the start script, or the engine itself, is already running (starting up, loading, or being restarted by it)
    $procs = Get-CimInstance Win32_Process -Filter "Name='powershell.exe' OR Name='pwsh.exe' OR Name='python.exe'"
    return [bool]($procs | Where-Object {
        $_.CommandLine -like "*start_image_engine.ps1*" -or ($_.CommandLine -like "*ComfyUI*main.py*" -and $_.CommandLine -like "*8189*")
    })
}

while ($true) {
    $state = "idle"
    $up = Test-EngineUp
    $wanted = $false
    $why = ""
    try {
        $r = Invoke-RestMethod -Uri $Url -TimeoutSec 5
        $wanted = [bool]$r.wanted
        $why = [string]$r.why
    } catch { }
    if ($up) {
        $state = "running"
    } elseif ($wanted) {
        if (Test-EngineStarting) {
            $state = "starting"
        } elseif (((Get-Date) - $lastStart).TotalSeconds -ge $RetrySeconds) {
            Start-Process -FilePath "powershell.exe" -WindowStyle Hidden `
                -ArgumentList "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$starter`""
            $lastStart = Get-Date
            $state = "started"
            Write-Host "$(Get-Date -Format s) pictures wanted ($why): started the picture engine"
        } else {
            $state = "starting"
        }
    }
    # what this helper is doing, for IA Next (read-only in the container at /host-probe)
    try {
        (@{ ts = [double][DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); state = $state; engine_up = $up; wanted = $wanted } |
            ConvertTo-Json -Compress) | Set-Content -Path $StatusFile -Encoding utf8
    } catch { }
    Start-Sleep -Seconds $IntervalSeconds
}
