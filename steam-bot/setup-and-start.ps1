param([switch]$Setup)
$ErrorActionPreference = 'Stop'
$trackerDirectory = Join-Path $env:LOCALAPPDATA 'CS2Narrative\steam-watcher'
$profileFile = Join-Path $trackerDirectory 'profile.clixml'
New-Item -ItemType Directory -Force -Path $trackerDirectory | Out-Null
function Reveal([Security.SecureString]$value) {
    return [System.Net.NetworkCredential]::new('', $value).Password
}
try {
    Write-Host 'CS2 Narrative - Automatic match summaries' -ForegroundColor Cyan
    Write-Host 'Leave this window open while playing. Ctrl+C stops tracking.'
    if ($Setup -or !(Test-Path -LiteralPath $profileFile)) {
        Write-Host 'Credentials are encrypted for your Windows account in LocalAppData, outside OneDrive.'
        Write-Host 'Use the BOT account below, not your main Steam account.'
        $botName = Read-Host 'Bot Steam LOGIN name'
        $botPassword = Read-Host 'Bot password' -AsSecureString
        Write-Host 'Main account match access: https://help.steampowered.com/en/wizard/HelpWithGameIssue/?appid=730&issueid=128'
        $auth = Read-Host 'Game Authentication Code' -AsSecureString
        Write-Host 'Steam Web API key: https://steamcommunity.com/dev/apikey'
        Write-Host 'Use your own registered key. This is different from the Game Authentication Code.'
        $apiKey = Read-Host 'Steam Web API key' -AsSecureString
        $seed = Read-Host 'Recent CSGO- match code (Enter uses the code you provided)'
        if (!$seed) { $seed = 'CSGO-GDFfK-J5bhG-OyXmA-yCzct-uMOcF' }
        if ($seed -cnotmatch '^CSGO(-[A-Za-z0-9]{5}){5}$') { throw 'Invalid match sharing code format.' }
        if (!$botName -or !$botPassword.Length -or !$auth.Length -or !$apiKey.Length) { throw 'All credential fields are required.' }
        $profile = [pscustomobject]@{
            Recipient = '76561198387492117'; Seed = $seed; BotName = $botName
            BotPassword = $botPassword; Auth = $auth; ApiKey = $apiKey
        }
        $profile | Export-Clixml -LiteralPath $profileFile
        Write-Host 'Encrypted setup saved. Future starts reuse it; Steam Guard may still be requested.'
    }
    $profile = Import-Clixml -LiteralPath $profileFile
    $repo = Split-Path -Parent $PSScriptRoot
    $python = Join-Path $repo '.venv\Scripts\python.exe'
    $node = (Get-Command node -ErrorAction SilentlyContinue).Source
    if (!$node) { $node = Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' }
    if (!(Test-Path -LiteralPath $node)) { throw 'Node.js was not found.' }
    $running = $false
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/openapi.json' -TimeoutSec 3
        if ($health.info.title -ne 'CS2 Narrative') { throw 'Port 8000 belongs to a different app.' }
        $running = $true
    } catch {
        if ($_.Exception.Message -like '*different app*') { throw }
    }
    if (!$running) {
        Write-Host 'Starting the local app...'
        Start-Process -FilePath $python -ArgumentList '-m cs2story.cli serve --port 8000' -WorkingDirectory $repo -WindowStyle Hidden -RedirectStandardOutput (Join-Path $trackerDirectory 'server-out.log') -RedirectStandardError (Join-Path $trackerDirectory 'server-error.log') | Out-Null
        for ($i=0; $i -lt 20; $i++) {
            Start-Sleep -Milliseconds 500
            try { $health=Invoke-RestMethod -Uri 'http://127.0.0.1:8000/openapi.json' -TimeoutSec 2; if ($health.info.title -eq 'CS2 Narrative') {$running=$true;break} } catch {}
        }
        if (!$running) { throw 'The local app did not start. Check server-error.log in the tracker folder.' }
    }
    $env:CS2_RECIPIENT=$profile.Recipient; $env:CS2_SEED=$profile.Seed
    $env:CS2_BOT_NAME=$profile.BotName; $env:CS2_BOT_PASSWORD=Reveal $profile.BotPassword
    $env:CS2_AUTH=Reveal $profile.Auth; $env:CS2_API=Reveal $profile.ApiKey
    & $node --use-system-ca (Join-Path $PSScriptRoot 'watcher.cjs')
} catch {
    Write-Host ('Setup/start failed: ' + $_.Exception.Message) -ForegroundColor Red
} finally {
    foreach ($name in @('CS2_RECIPIENT','CS2_SEED','CS2_BOT_NAME','CS2_BOT_PASSWORD','CS2_AUTH','CS2_API')) {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
}
Read-Host 'Press Enter to close'
