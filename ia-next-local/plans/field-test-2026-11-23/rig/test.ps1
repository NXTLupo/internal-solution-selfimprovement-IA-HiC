# Offline tests against the working tree, no rebuild needed. Usage: test.ps1 [-Docker] [pytest args]
# Example: test.ps1 tests/test_currency.py -x
# Native first (owner, 5 Dec): the tests run in the native app's own venv (scripts/start_native.ps1 makes it; set
# IA_NEXT_NATIVE_RUNTIME for another folder). -Docker runs them inside the ia-next-local:0.1 image instead.
$root = Split-Path (Split-Path (Split-Path $PSScriptRoot))
$a = @($args)
$docker = $a.Count -and $a[0] -eq '-Docker'
if ($docker) { $a = @($a | Select-Object -Skip 1) }
if (-not $a.Count) { $a = @('tests') }
if ($docker) {
  docker run --rm -u root -v "${root}\tests:/app/tests:ro" -v "${root}\ia_next:/app/ia_next:ro" -v "${root}\web:/app/web:ro" `
    -v "${root}\docs:/app/docs:ro" -v "${root}\scripts:/app/scripts:ro" -v "${root}\regression:/app/regression:ro" -v "${root}\render:/app/render:ro" `
    -v "${root}\workflows:/app/workflows:ro" -v "${root}\ia-next-local.compose.yml:/app/ia-next-local.compose.yml:ro" `
    ia-next-local:0.1 python -m pytest -q -p no:cacheprovider -W ignore @a
  exit $LASTEXITCODE
}
$runtime = if ($env:IA_NEXT_NATIVE_RUNTIME) { $env:IA_NEXT_NATIVE_RUNTIME } else { 'D:\IA-Next-Runtimes\ia-next-native' }
$python = Join-Path $runtime 'venv\Scripts\python.exe'
if (-not (Test-Path $python)) { Write-Error "No native venv at $python; run scripts/start_native.ps1 once, or pass -Docker"; exit 2 }
$env:PYTHONDONTWRITEBYTECODE = '1'
Push-Location $root
try { & $python -m pytest -q -p no:cacheprovider -W ignore @a; $code = $LASTEXITCODE } finally { Pop-Location }
exit $code
