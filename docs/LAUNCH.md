# Launch plan

The app is a single-user local tool today. This guide covers the next milestone,
**private staging** (the full app on a rented Windows machine, used only by the team),
and what still has to change before anyone else can use it.

The `deploy/` scripts install the tested package versions and bind the app to
localhost. They do not set up cloud accounts, remote access, DNS, payments or an
always-on service.

## Decisions needed

1. **Name and domain:** register it in an account you own with MFA on. Check the
   renewal price, not just the first year.
2. **Budget and beta size:** a monthly spending ceiling and a small invited group to start.
3. **Hosting account:** create it and enter payment details yourself. Keep credentials
   out of chat and Git.

DNS isn't needed until the remote test works. Don't sign a long server contract
before replay capture is proven on that host.

## Step 1: pick a test host

The bundled parser supports **Windows x64 / Python 3.12** only, so start on Windows.
A Linux web server is possible later, once the parser patch is built for Linux
(or upstream `demoparser2` includes the fix). Don't install the unpatched parser to
make Linux work: it misreads recent demos.

Ask the provider before paying for a capture machine:

> I need a private Windows machine to run CS2 offline demo playback using Steam,
> CS Demo Manager and FFmpeg. Does it have the graphics acceleration, an interactive
> desktop that keeps working after remote disconnect, and the Windows licensing for
> this? Can I trial it hourly or monthly and keep files across restarts?

A CPU-only machine can prove parsing and AI review, but not replay capture. Note the
provider, region, CPU, RAM, GPU, disk and measured timings.

## Step 2: install on the host

Install Git and 64-bit Python 3.12. Use a folder outside OneDrive. Clone with your
GitHub login (never paste tokens into URLs):

```powershell
git clone https://github.com/cobe1305/CSCoach.git C:\CS2Narrative
Set-Location C:\CS2Narrative
.\deploy\setup-staging.ps1          # or -Python 'C:\Path\To\Python312\python.exe'
```

Setup creates `.venv-staging`, verifies the parser wheel checksum, installs pinned
packages from `deploy/windows-tested.txt`, and creates `.env` from the template if it
doesn't exist. Add the AI provider key to `.env` on the host.

```powershell
.\.venv-staging\Scripts\python.exe scripts/check_staging.py
.\.venv-staging\Scripts\python.exe -m pytest tests/test_guided_reviews.py tests/test_demo_upload.py tests/test_staging.py -q --basetemp=output/pytest-staging
.\deploy\start-staging.ps1
```

Open `http://127.0.0.1:8001/coach` **in the host's own browser**. Try the sample match,
then a real demo. Don't open port 8001 to the internet. To use your own browser
instead, tunnel over SSH:

```powershell
ssh -N -L 8767:127.0.0.1:8001 YOUR_USER@SERVER_IP   # then open http://127.0.0.1:8767/coach
```

## Step 3: prove it works on the host

Install Steam, CS2, CS Demo Manager and FFmpeg for the account that runs the app.
Set `CS2_CSDM_EXECUTABLE` / `CS2_FFMPEG_EXECUTABLE` in `.env` for custom locations.
`scripts/check_staging.py --require-capture` checks the tools exist, not that they work.

| Check | Pass |
|---|---|
| Same demo locally and on the host | Same players, rounds, event counts and cited facts |
| Written recap | Finishes with valid citations; note time, retries and provider cost |
| Visual review | New frames for the right player, round and ticks, captured on the host |
| Disconnect remote desktop | Capture still works, or the session requirement is solved |
| Restart the app | History returns; unfinished jobs can be retried; finished AI output is reused |
| Another browser or device | Same saved review and evidence |

Compare facts and coaching priorities between runs, not exact AI wording.

## Step 4: before anyone else uses it

1. **Accounts:** sign-in with server-checked sessions. Every read, change, download and
   background job checks the owner. Test that account B can't open account A's data
   even with the exact URL.
2. **Costs:** the server picks the AI model (today the browser can send one), with a
   per-account spending limit and retry on rate limits.
3. **Jobs:** replace the in-memory job dicts with saved jobs that survive restarts, and
   queue uploads instead of rejecting them while another parses. Keep "finished stages
   are never re-billed".
4. **Storage:** SQLite and local disk are enough for a small invite-only beta on one
   server. Add retention and cleanup for `output/`. Move to PostgreSQL and object storage
   only when you need more than one server.
5. **Always on:** run the app under a process supervisor with restart, backups and a
   tested restore. Capture needs a logged-in desktop session, which has to be proven first.
6. **Payments (when charging):** hosted checkout, verified webhooks handled once each,
   and membership read from server records, not the checkout success page. Test
   renewals, failures and cancellations in test mode.
7. **Support:** a working contact, clear job status, privacy and retention notes, cost
   monitoring and alerts.

Before inviting users, have two test accounts run reviews at the same time with no
data crossover, and measure real job times and costs before promising turnaround or pricing.

## Step 5: connect the domain

Use `www.` for the preview site and `app.` for the signed-in coach.

1. Add the hostname in the hosting dashboard.
2. Copy the exact DNS record it gives you into the domain's DNS settings.
3. Wait for verification and HTTPS.
4. Point sign-in callback and payment webhook URLs at the final HTTPS address.
5. Test sign-in, upload, review, billing test mode and sign-out from another device.

## Marketing

A product video, a sample review (with permission) and beta invites can be prepared
now. The signup and support pages in `cs2story/static/site/` are previews; they don't
submit anywhere. Open signups after Step 4 passes, and charge only after measuring
real review costs.
