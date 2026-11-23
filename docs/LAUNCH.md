# CS2 Narrative: your launch instructions

Prepared November 23, 2026. Start here; no hosting purchase has been made.

Validation: setup completed in a fresh `.venv-staging` on the development Windows
machine; package consistency and environment checks passed, as did 14 targeted
review/upload/staging tests. Both PowerShell scripts parsed successfully. This is
not a clean remote-machine or remote-rendering test; those remain Step 3 below.

## The next milestone

You can open the full app on a rented computer, upload a demo, and get a review
without your own PC doing the processing. This is **private staging**: a rehearsal
for launch. It is not yet the public subscription service.

The scripts in `deploy/` install the exact package versions currently tested here.
They do not configure cloud accounts, remote access, public DNS, payments or an
always-running Windows service. They deliberately bind the app to localhost.

## What Jacob needs to decide

1. Pick the business/domain name. Register it in an account you own, enable MFA,
   and check the renewal price as well as the first-year price. A domain is the
   address; it does not include the computers that process demos.
2. Choose a monthly spending ceiling and an initial beta size. Start with a small
   invited group; concurrent browsing and simultaneous replay capture are different
   capacity requirements.
3. Create the hosting account and enter payment details yourself. Keep credentials
   out of chat and Git. Invite collaborators through the provider's normal access
   controls when needed.

You do not need to configure DNS before the remote test works. Do not buy a long
server contract to resolve an untested rendering requirement.

## What I can implement

- Reproducible installation, deployment configuration and compatibility tests.
- Sign-in integration and account ownership for every match, report, frame and export.
- PostgreSQL persistence, private object storage and resumable uploads.
- Durable background jobs, worker recovery, progress reporting and cost measurement.
- Subscription checkout integration, verified billing events and membership checks.
- Health checks, deployment automation, backups, restore tests and launch testing.

Those product changes are future work, not capabilities supplied by these setup scripts.

## Step 1: select a private test host

Our bundled patched parser currently supports **Windows x64 / Python 3.12**.
Use Windows for the first compatibility test. A Linux web service is a later option
after we build/test the same parser patch there, or split Windows processing from
the web application. Do not install the unpatched parser to make Linux setup pass.

Ask a prospective host this before paying for a rendering machine:

> I need a private Windows machine to run CS2 offline demo playback using Steam,
> CS Demo Manager and FFmpeg. Does your service support the necessary graphics
> acceleration, an interactive desktop that remains usable after remote disconnect,
> and the Windows licensing for this setup? Can I trial it on hourly or monthly
> billing and retain its files across restarts?

Tool installation alone is not proof that rendering works. CPU-only Windows hosting
may establish parsing/AI compatibility but does not establish replay parity.
Record the provider, region, CPU, RAM, graphics hardware, disk and measured timings.
Choose capacity from the real-demo test rather than a promised users-per-server number.

## Step 2: install this repository on that machine

Using the provider's private desktop/console, install Git and **64-bit Python 3.12**
from their official distributions. Use a normal working directory outside OneDrive.
Clone the repository with your authorized GitHub login; do not paste tokens into URLs:

```powershell
git clone --branch codex/readable-evidence https://github.com/EvandersEar/cs2-narrative.git C:\CS2Narrative
Set-Location C:\CS2Narrative
git rev-parse HEAD
.\deploy\setup-staging.ps1
```

If the repository is private, GitHub must grant that login access. If PowerShell
blocks a script, review it and use your organization's approved script policy;
these scripts do not disable execution restrictions. If `py` is unavailable, supply
the actual Python 3.12 executable, for example:

```powershell
.\deploy\setup-staging.ps1 -Python 'C:\Path\To\Python312\python.exe'
```

Setup creates `.venv-staging`, verifies the bundled parser checksum, installs pinned
packages, checks dependencies and creates `.env` from the template only if absent.
It preserves an existing `.env`. It does not copy local customer data to the host.

Open `.env` on the host and configure your provider key for written coaching. Keys
stay on the server. A credential-presence check does not prove validity or funding.
Never commit `.env`. Recorded coaching can be tested without a paid model call.

```powershell
.\.venv-staging\Scripts\python.exe scripts/check_staging.py
.\.venv-staging\Scripts\python.exe -m pytest tests/test_guided_reviews.py tests/test_demo_upload.py tests/test_staging.py -q --basetemp=output/pytest-staging
.\deploy\start-staging.ps1
```

On the **remote computer's browser**, open `http://127.0.0.1:8001/coach`.
Localhost means the computer where that browser is running. Start with the synthetic
test match, then upload a representative real demo. The startup terminal must stay
running for this rehearsal; Ctrl+C stops it. Do not open port 8001 to the internet.

If you need your own browser instead, an administrator can configure private access
or an SSH tunnel. With OpenSSH already configured and authenticated on the host:

```powershell
# Run on YOUR computer, replacing YOUR_USER and SERVER_IP.
ssh -N -L 8767:127.0.0.1:8001 YOUR_USER@SERVER_IP
```

Then visit `http://127.0.0.1:8767/coach` on your computer. This is private developer
access, not a customer deployment. Restrict administration access to approved users
and source addresses. Microsoft's [Windows OpenSSH guide](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse)
describes setup; the launch scripts do not install it or alter firewall rules.

## Step 3: prove the features on the remote host

Install/configure Steam, CS2, CS Demo Manager and FFmpeg for the worker account.
Use supported maps and game builds. Set `CS2_CSDM_EXECUTABLE` and
`CS2_FFMPEG_EXECUTABLE` in the host's `.env` if using custom locations.

```powershell
.\.venv-staging\Scripts\python.exe scripts/check_staging.py --require-capture
```

That command checks tool files only. Complete these actual acceptance checks:

| Check | Passing result |
|---|---|
| Same real demo locally and remotely | Matching players, rounds, event counts and cited facts with the same parser version |
| Written recap | Completes with supported source citations; record duration, retries and actual provider usage |
| Existing visual-review action | New remote frames from the correct player, round and ticks; no reliance on files from Jacob's PC |
| Disconnect remote desktop | Capture still works or its desktop/session requirement is documented and resolved |
| Restart the app | History returns; unfinished jobs remain recoverable; accepted model output is reused |
| Open on another browser/device | Same saved review and evidence remain accessible through private staging access |

Do not interpret identical AI wording as the definition of repeatability. Compare
facts, evidence support and stable coaching priorities. Keep an evidence log of
successful and failed demos, map/build versions and capture timing.

## Step 4: changes required before customer access

These are implementation tasks for me, not cloud-console chores for you:

1. **Accounts and privacy:** select a managed identity service; add sign-in and
   server-verified sessions. Add account IDs and ownership checks to every read,
   mutation, download and background job. Review IDs are not authorization. Test
   that account B cannot access account A's data, even with its exact URL.
2. **Durable data:** migrate local records to PostgreSQL with tested migrations.
   Store demos/frames privately in object storage. Use time-limited upload/download
   authorization, validate upload completion/size, and define retention and deletion.
3. **Concurrent processing:** replace process-local job dictionaries/executors with
   persistent jobs, worker leases, crash recovery and bounded retries. Isolate native
   parsing/capture in limited worker processes. Retain completed stages and deduplicate
   requests; do not let retries silently multiply paid calls.
4. **Always-on operation:** run the web service and workers under supported process
   supervisors with restart policies. Test reboots, deployment draining and rollback.
   Capture has a separate interactive-session constraint that must be proven first.
5. **Memberships:** integrate hosted checkout and a billing portal. Verify payment
   webhooks and process them idempotently. Entitlements come from verified server
   records, not the browser's checkout success page. Test renewals, failures and
   cancellations in the provider's test mode before enabling real charges.
6. **Support and visibility:** working support contact, clear processing status,
   privacy/retention disclosures, usage and cost monitoring, alerts and restore-tested
   backups. Agree on what happens during outages before inviting paying customers.

Deploy to a private staging environment first. At least two separate test accounts
must complete simultaneous workflows without data crossover. Load-test representative
jobs to establish capacity before advertising a turnaround time or unlimited service.

## Step 5: connect your domain once the deployment is ready

Suggested address structure: `www.YOURDOMAIN` for marketing and `app.YOURDOMAIN`
for the authenticated Coach service. The web host supplies the actual DNS target.
There is deliberately no invented IP address or DNS value in this guide.

1. Add the chosen hostname in your hosting dashboard.
2. Copy its exact requested DNS record into the domain's DNS dashboard.
3. Wait for verification and HTTPS certificate issuance.
4. Set authentication callback URLs to the final HTTPS address; set payment webhook
   URLs and any origin restrictions to that address too.
5. Test sign-in, upload, analysis, billing test mode and sign-out from another device.

For example, Render documents [custom-domain verification](https://render.com/docs/custom-domains)
and provides managed TLS. It is a candidate for the web tier, not a validated host
for our Windows replay renderer. [R2 pricing](https://developers.cloudflare.com/r2/pricing/)
explains storage and operation charges; free egress does not mean no storage bill.

## When to start marketing

You can prepare a product video, permission-cleared sample review and beta invitation
now. Public signup/support forms must actually submit somewhere and show confirmation;
the current preview pages alone are not an account system. Start customer testing
after isolation and the full hosted workflow pass. Enable paid subscriptions after
measuring review costs and completing the billing/recovery checks above.

**Your immediate next action:** decide the domain name, monthly test-host budget and
beta size. **My immediate technical deliverable:** the staging kit in this commit.
The next engineering milestone is a real review on the selected remote host, followed
by account isolation and durable jobs. Nothing here purchases hosting or publishes
the local service automatically.
