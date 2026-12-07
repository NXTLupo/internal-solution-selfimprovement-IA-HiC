# Run IA Next Local without Docker: the app on Windows, its render, reader and search services in the Ubuntu WSL
# distribution (scripts/setup_native_render.sh and scripts/setup_native_search.sh, run once as root). This is the main
# way to run IA Next Local (owner, 5 Dec 2026); its own Docker stack (ia-next-local.compose.yml) is the second way and
# uses the same port, so only one of the two runs at a time. Nothing here reads or calls the suite or HiC.
#
#   powershell -File scripts\start_native.ps1 [-Action Start|Status|Stop]
#
# Keys: only the lines in this checkout's own .env (the free search and Reddit application keys) reach the app.
[CmdletBinding()]
param(
    [ValidateSet('Start', 'Status', 'Stop')][string]$Action = 'Start',
    [ValidateRange(1024,65535)][int]$Port = 9460,
    [string]$Runtime = 'D:\IA-Next-Runtimes\ia-next-native',
    [string]$DataDir,
    [string]$Models = 'D:\ia-next-local-models',
    [string]$Distro = 'Ubuntu'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $DataDir) { $DataDir = Join-Path $Runtime 'data' }
$python = Join-Path $Runtime 'venv\Scripts\python.exe'
$pidFile = Join-Path $Runtime "app-$Port.pid"
$keepFile = Join-Path $Runtime 'wsl-keepalive.pid'
$base = "http://127.0.0.1:$Port"
$services = [ordered]@{ renderer = 'http://127.0.0.1:9501/health'; reader = 'http://127.0.0.1:9511/health'; search = 'http://127.0.0.1:8891/healthz' }

function Test-Up($url) { try { $null = Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 3; $true } catch { $false } }

function Get-NativeProcess {
    if (-not (Test-Path -LiteralPath $pidFile)) { return }
    $serverId = Get-Content -LiteralPath $pidFile -ErrorAction Stop
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue |
        Where-Object LocalAddress -eq '127.0.0.1' | Select-Object -First 1
    if (-not $listener) { return }
    $owner = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
    if ($owner -and ($owner.ProcessId -eq [int]$serverId -or $owner.ParentProcessId -eq [int]$serverId) -and
        $owner.CommandLine -match " -m uvicorn ia_next\.app:app --host 127\.0\.0\.1 --port $Port\s*$") {   # the venv's python starts the base python, whose command line ends in a space
        $owner
    }
}

function Get-NativeHealth {
    try { Invoke-RestMethod "$base/health" -TimeoutSec 2 } catch { $null }
}

function Get-KeepAlive {
    if (-not (Test-Path -LiteralPath $keepFile)) { return }
    Get-Process -Id ([int](Get-Content -LiteralPath $keepFile)) -ErrorAction SilentlyContinue | Where-Object ProcessName -eq 'wsl'
}

if ($Action -eq 'Status') {
    $health = Get-NativeHealth
    if (-not $health -or -not (Get-NativeProcess)) { throw "Native IA Next Local is unavailable at $base." }
    $health
    foreach ($s in $services.Keys) { Write-Output ("{0,-9} {1}" -f $s, $(if (Test-Up $services[$s]) { 'up' } else { 'down' })) }
    return
}

if ($Action -eq 'Stop') {
    $process = Get-NativeProcess
    if ($process) {
        $tasks = Invoke-RestMethod "$base/api/tasks" -TimeoutSec 3
        if (@($tasks.tasks | Where-Object { $_.status -in @('queued','running','stopping') }).Count) {
            throw 'IA Next Local has active tasks. Stop them from the workspace or let them finish first.'
        }
        Stop-Process -Id $process.ProcessId
        Remove-Item -LiteralPath $pidFile
    }
    $keep = Get-KeepAlive
    if ($keep) { Stop-Process -Id $keep.Id; Remove-Item -LiteralPath $keepFile }   # WSL then idles its services out
    return
}

if ((Get-NativeProcess) -and (Get-NativeHealth)) {
    Write-Output $base
    return
}
if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {
    throw "Port $Port is already in use (IA Next Local's Docker stack? stop it with: docker compose -f ia-next-local.compose.yml stop)."
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "Create the Python environment at $Runtime\venv and install requirements.txt first (see README, Run without Docker)."
}
$null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5
$null = New-Item -ItemType Directory -Force -Path $Runtime

# WSL stops a distribution a minute after its last process ends, and the render, reader and search services stop with
# it. One hidden `sleep` keeps it running while IA Next Local is up (Stop ends it).
if (-not (Get-KeepAlive)) {
    $keep = Start-Process wsl.exe -ArgumentList @('-d', $Distro, '--exec', 'sleep', 'infinity') -WindowStyle Hidden -PassThru
    Set-Content -LiteralPath $keepFile -Value $keep.Id -Encoding ascii
}
for ($i = 0; $i -lt 60 -and -not (Test-Up $services.renderer); $i++) { Start-Sleep -Seconds 1 }
foreach ($s in $services.Keys) {
    if (-not (Test-Up $services[$s])) {
        $setup = if ($s -eq 'search') { 'setup_native_search.sh' } else { 'setup_native_render.sh' }
        Write-Warning "The $s service is not answering at $($services[$s]). Install it once with: wsl -d $Distro -u root -- bash <this checkout>/scripts/$setup"
    }
}

# This checkout's own .env: KEY=VALUE lines, values never printed
$envFile = Join-Path $root '.env'
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
            $value = $Matches[2] -replace '^"(.*)"$', '$1' -replace "^'(.*)'$", '$1'
            [Environment]::SetEnvironmentVariable($Matches[1], $value, 'Process')
        }
    }
}
$env:IA_NEXT_PORT = [string]$Port
$env:IA_NEXT_DATA = [IO.Path]::GetFullPath($DataDir)
$env:IA_NEXT_HOST_DIR = $root
$env:IA_NEXT_OLLAMA_URL = 'http://127.0.0.1:11434'
$env:IA_NEXT_SEARCH_URL = 'http://127.0.0.1:8891'
$env:IA_NEXT_RENDER_URL = 'http://127.0.0.1:9501'
$env:IA_NEXT_READER_URL = 'http://127.0.0.1:9511'
$env:IA_NEXT_COMFY_URL = 'http://127.0.0.1:8189'
$env:IA_NEXT_SPEECH_DIR = $Models
$env:IA_NEXT_WHISPER_DIR = Join-Path $Models 'whisper'
$env:IA_NEXT_WHISPER_MODEL = 'large-v3'
$env:IA_NEXT_HOST_PROBE = Join-Path $Models 'host-probe'
$env:HF_HUB_OFFLINE = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUNBUFFERED = '1'

$log = Join-Path $Runtime "app-$Port"
$server = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','ia_next.app:app','--host','127.0.0.1','--port',$Port) `
    -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err" -PassThru
Set-Content -LiteralPath $pidFile -Value $server.Id -Encoding ascii
for ($i = 0; $i -lt 60; $i++) {
    if (Get-NativeHealth) { Write-Output $base; return }
    if ($server.HasExited) { break }
    Start-Sleep -Seconds 1
}
throw "IA Next Local did not answer at $base. See $log.err."
