param([string]$Python = 'py')
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Push-Location $repo
try {
    # Use a separate environment so setup never replaces a working local install.
    if ($Python -eq 'py') { & $Python -3.12 -m venv .venv-staging }
    else { & $Python -m venv .venv-staging }
    if ($LASTEXITCODE -ne 0) { throw 'Install 64-bit Python 3.12, then run setup again.' }
    $pythonExe = Join-Path $repo '.venv-staging/Scripts/python.exe'
    & $pythonExe -c "import sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8, '64-bit Python 3.12 required'"
    if ($LASTEXITCODE -ne 0) { throw 'The supplied Python does not match the bundled parser.' }
    $wheel = Join-Path $repo 'vendor/demoparser2-fixed8/demoparser2-0.42.1+cs2fixed8-cp312-cp312-win_amd64.whl'
    $expected = ((Get-Content (Join-Path $repo 'vendor/demoparser2-fixed8/SHA256SUMS') -TotalCount 1) -split '\s+')[0]
    if ((Get-FileHash -LiteralPath $wheel -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) { throw 'Bundled parser checksum mismatch.' }
    & $pythonExe -m pip install --find-links vendor/demoparser2-fixed8 -r deploy/windows-tested.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency install failed. Keep the error output; do not substitute a different parser.' }
    & $pythonExe -m pip install --no-deps -e .
    if ($LASTEXITCODE -ne 0) { throw 'App installation failed.' }
    & $pythonExe -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency consistency check failed.' }
    if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
    & $pythonExe scripts/check_staging.py
    if ($LASTEXITCODE -ne 0) { throw 'Resolve the failed staging checks above.' }
    Write-Host 'Private staging installed. Configure .env on this machine, then run deploy/start-staging.ps1.'
} finally { Pop-Location }
