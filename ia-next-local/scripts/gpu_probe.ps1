# IA Next Local: the host GPU probe (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md).
#
# The IA Next container cannot see the GPU (no nvidia-smi, and Windows programs sit outside the Docker VM), so this
# script reads it on the host and writes one small JSON file that the container reads (mounted read-only at
# /host-probe). Scheduled heavy work waits while the GPU is busy, too hot, or the laptop is on battery.
#
# What it writes, every IntervalSeconds, to <OutDir>\gpu.json:
#   ts, util_pct (nvidia-smi, the average of three quick samples), mem_used_mb, mem_total_mb, temp_c, power_w,
#   on_battery, top: [{name, pid, pct}] (the processes using the GPU most, from Windows' "GPU Engine" counters).
# It reads nothing else and sends nothing anywhere.
#
# Run by hand:      powershell -NoProfile -ExecutionPolicy Bypass -File scripts\gpu_probe.ps1
# Or at logon:      scripts\register_schedule_helpers.ps1   (and -Unregister to remove)
param(
    [string]$OutDir = "D:\ia-next-local-models\host-probe",
    [int]$IntervalSeconds = 20,
    [switch]$Once
)
$ErrorActionPreference = "SilentlyContinue"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$out = Join-Path $OutDir "gpu.json"
$tmp = Join-Path $OutDir "gpu.json.tmp"
Add-Type -AssemblyName System.Windows.Forms

function Read-Gpu {
    $samples = @()
    $row = $null
    for ($i = 0; $i -lt 3; $i++) {
        $line = & nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,name --format=csv,noheader,nounits 2>$null
        if ($line) {
            $row = ($line | Select-Object -First 1).Split(",") | ForEach-Object { $_.Trim() }
            $samples += [double]$row[0]
        }
        Start-Sleep -Milliseconds 400
    }
    if (-not $row) { return $null }
    return @{ util_pct = [math]::Round(($samples | Measure-Object -Average).Average, 1); mem_used_mb = [double]$row[1];
              mem_total_mb = [double]$row[2]; temp_c = [double]$row[3]; power_w = [double]$row[4]; name = $row[5] }
}

function Read-Top {
    $c = Get-Counter '\GPU Engine(*)\Utilization Percentage'
    if (-not $c) { return @() }
    $by = @{}
    foreach ($s in $c.CounterSamples) {
        if ($s.CookedValue -lt 1) { continue }
        if ($s.InstanceName -notmatch 'pid_(\d+)') { continue }
        $p = [int]$matches[1]
        if (-not $by.ContainsKey($p) -or $by[$p] -lt $s.CookedValue) { $by[$p] = $s.CookedValue }   # the busiest engine of each process
    }
    $top = @()
    foreach ($k in ($by.Keys | Sort-Object { -$by[$_] } | Select-Object -First 5)) {
        $n = (Get-Process -Id $k -ErrorAction SilentlyContinue).ProcessName
        $top += @{ pid = $k; name = $(if ($n) { $n } else { "pid $k" }); pct = [math]::Round($by[$k], 1) }
    }
    return $top
}

while ($true) {
    $g = Read-Gpu
    $power = [System.Windows.Forms.SystemInformation]::PowerStatus
    $rec = @{ ts = [double][DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); source = "gpu_probe.ps1";
              on_battery = ($power.PowerLineStatus -eq "Offline"); battery_pct = [math]::Round($power.BatteryLifePercent * 100);
              top = @(Read-Top) }
    if ($g) { foreach ($k in $g.Keys) { $rec[$k] = $g[$k] } }
    ($rec | ConvertTo-Json -Depth 4 -Compress) | Set-Content -Path $tmp -Encoding utf8
    Move-Item -Force -Path $tmp -Destination $out
    if ($Once) { break }
    Start-Sleep -Seconds $IntervalSeconds
}
