# Local Steam match watcher

This is a single-player, Windows-local watcher for Valve matchmaking. It polls every 60 seconds, discovers matches newer than the configured match code, requests replay details from the CS2 coordinator, downloads and unpacks the demo, uploads it to the local app, and sends the recipient a stats/review link. It does not track FACEIT or community-server games.

## Setup and start

Run `setup-and-start.ps1 -Setup` interactively in PowerShell. Subsequent runs omit `-Setup`. Setup asks for the dedicated bot Steam login, the main account's SteamID64 (it receives the review links), that account's Game Authentication Code, a Steam Web API key, and the main account's most recent match sharing code. Both Steam accounts must have accepted the friendship; the bot needs access to CS2 for the coordinator connection.

The setup stores SecureString credentials with Windows DPAPI in `%LOCALAPPDATA%\CS2Narrative\steam-watcher\profile.clixml`, outside the repository and OneDrive. Only this Windows account on this PC can normally decrypt them. The Node process receives them in its environment and removes those environment entries after reading them. Steam Guard is prompted locally; Steam sessions/tokens are not persisted by the library. Do not copy the encrypted profile to another machine expecting it to work.

The launcher starts the local server on 127.0.0.1:8000 if needed. Leave the watcher window open while playing; Ctrl+C stops tracking. It is not installed as an auto-start service. The last supplied match is the starting cursor, not an initial test message. The next completed Valve matchmaking game is the live test. No successful live send is implied by passing the offline tests.

## Recovery

The per-recipient JSON file in the same LocalAppData folder holds the cursor and queue. Discovery and queue updates are saved together. Replay/parse failures back off from one minute to one hour, up to 12 attempts. Later matches can proceed while an earlier match waits. `failed` jobs require investigation. `unknown` deliveries are deliberately held: inspect Steam chat before changing an uncertain job to `ready`. Never delete this state to retry one message; that can lose queued matches or duplicate messages. A stored `sending` job becomes `unknown` on restart.

Run setup again to replace revoked credentials or an expired starting code. A changed seed resets discovery to that seed while retaining existing jobs. The process lock prevents simultaneous watchers. A stale lock is recovered only when its recorded process no longer exists.

Downloads only accept known Valve CDN domain families, refuse unexpected redirects and cap compressed/decompressed content at 512 MB. These are the existing app's limits. Stats links work on the PC running the local app; publishing/subscriber authentication is not implemented. Steam delivery acceptance is not proof that the recipient read the message.

## Validation

`node --test message.test.cjs watcher.test.cjs`

From the repository root: `.venv\Scripts\python.exe -m pytest tests/test_watcher_unpack.py tests/test_match_stats.py tests/test_match_sessions.py tests/test_website_routes.py`
