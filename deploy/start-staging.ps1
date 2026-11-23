param([ValidateRange(1024,65535)][int]$Port = 8001)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $repo '.venv-staging/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Run deploy/setup-staging.ps1 first.' }
Push-Location $repo
try {
    & $pythonExe scripts/check_staging.py
    if ($LASTEXITCODE -ne 0) { throw 'Resolve the failed staging checks before starting.' }
    Write-Host "Private staging: http://127.0.0.1:$Port/coach (one worker; Ctrl+C stops it)."
    & $pythonExe -m uvicorn cs2story.server:app --host 127.0.0.1 --port $Port --workers 1
    if ($LASTEXITCODE -ne 0) { throw 'The staging server stopped with an error.' }
} finally { Pop-Location }
