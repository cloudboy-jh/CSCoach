# Development walkthrough preparation

The user's latest request adopts the boss's five-checkpoint walkthrough as the next deliverable. This follow-up implements one small improvement; it does not imply the entire earlier backlog is complete. One whole-match generation is now complete following the budget discussion. Do not launch another paid run without agreed scope. The earlier no-commit/push instruction remains in effect. Do not email the boss or publish a recording automatically.

## Current readiness

| Checkpoint | Ready evidence | Remaining work |
|---|---|---|
| 1 Setup | Repo open in Codex; local server responds at port 8000; Python 3.12.14 `.venv`; fresh baseline 103 passed, 6 skipped, 0 failed | Arrange clean recording tabs; never expose `.env` or credentials |
| 2 Own demo | Mirage demo parsed; mustbeinsane2 identified; 20 rounds, extracted 13–7 win; source event chosen for evidence comparison | Generated review saved and fully read; one weapon wording issue flagged in `output/pilot-demo/review-check-notes.md`; user review remains |
| 3 Transcript | Full transcript, 63-point register, code comparison and prioritized backlog already saved | Explain E15/B02 in your own words, including what already existed |
| 4 Improvement | Local branch `codex/readable-evidence`; readable evidence cards implemented with raw records retained | User review of change; commit/push/PR still pending authorization |
| 5 Retest | 104 passed, 6 skipped, 0 failed after change; six offline JavaScript checks; browser before/after on the same real-demo source record | Actual generated-report evidence interaction completed; record/watch the Loom after reviewing the documented limitations |

This is **not yet a completed submission**. The port-8001 evidence preview is a clearly labeled UI test fixture using real extracted data, not a generated match narrative. Do not present it as satisfying checkpoint 2 or the full app-output portion of checkpoint 5.

## Chosen improvement and acceptance

Small presentation slice of **B02**, grounded in **E15, 00:08:41–00:09:29**: the reader wants the opening opponent and weapon/context, rather than only the winner of a contest. Current extraction already supplies much of that information. The verified gap is that the evidence dialog makes a reader inspect raw JSON and resolve player IDs themselves.

Before: the passage links to JSON containing Steam IDs and event fields. After: the same reference opens labeled source fields with names from the active report's roster, recorded event sides, actor/target locations, weapon, round/tick and explicit phase. Raw JSON remains one expansion away. This does not complete B02's broader sequence selection/conversion work or explain tactical intent.

Acceptance: given the same cited event and roster, show correct readable identities and source fields; keep raw IDs/data, distinguish passage phase from event phase, retain unknown states, and avoid changing narrative text, evidence exports or team identities across side swaps. A whole-match review must use its own roster even when a different player report was previously open.

Tested real event: selected Mirage demo, round 2, tick 16158, `e:player_death:8`. The actor is mustbeinsane2, T; target side CT; weapon code `galilar` displayed as Galil AR; both recorded locations are BombsiteB; credited assister recluse; headshot true. The opponent's name is a combining-character string in the source; it is preserved rather than renamed. These are extraction observations, not playback-verified tactical conclusions.

## Files and checks to have ready

- Code: `cs2story/static/evidence.js`; dialog integration in `app.js`, `index.html` and `style.css`.
- Regression checks: `tests/evidence.test.cjs`, invoked by `tests/test_evidence_ui.py`.
- Baseline command: `.venv\Scripts\python.exe -m pytest -q -rs` → 103 passed, 6 skipped, 0 failed, 1 deprecation warning before changes.
- Focused command: `.venv\Scripts\python.exe -m pytest -q tests/test_evidence_ui.py` → 1 passed (runs six JavaScript checks).
- Full retest: `.venv\Scripts\python.exe -m pytest -q -rs` → 104 passed, 6 skipped, 0 failed, 1 warning. Saved in `output/loom-check/after-tests.txt`.
- The six JavaScript checks cover side swaps and separate actor/target locations, missing identity/source/weapon, effective damage and ambiguous weapon codes, snapshot zero/dead state, round result labels, active-review roster selection, passage/event phases, 25-record preview disclosure, raw citations and safe text rendering.
- Before/after browser fixture: `http://127.0.0.1:8001/before/index.html` and `/after/index.html`, served only from ignored `output/loom-check/`. Click Inspect evidence, then its observation. Both use the identical source event. Screenshots: `output/loom-check/before.jpg` and `after.jpg`.
- If the preview server stops: from `output/loom-check`, run `..\..\.venv\Scripts\python.exe -m http.server 8001 --bind 127.0.0.1`.

The six existing skipped tests concern missing public/professional `.dem` and derived JSON fixtures; see the system assessment for exact paths. They are not passes. The Starlette/httpx deprecation warning remains. The historical browser-check script targets an older UI and includes generation actions; it was inspected, not used as a current paid smoke test.

## Suggested 10-minute recording outline

**0:00–0:20 — Opening.** “Here’s the demo I tested, the improvement I chose, and what I’ll show.” Identify Mirage, mustbeinsane2 and readable evidence references.

**0:20–1:40 — Setup.** Show Codex's repo folder and remote identity, running localhost app, `.venv` interpreter and baseline results. Explain that Codex helped install and run the project and that six fixture-dependent tests skipped. Keep `.env` closed.

**1:40–3:40 — First test.** Only after generation succeeds: show the loaded Mirage match and saved player narrative or whole-match review, read a meaningful excerpt and open its evidence. Explain one verified fact and a limitation. Reuse saved output rather than making another paid call for the video. Do not use local diagnostic text as a model-generated report.

**3:40–5:00 — Transcript to plan.** Show the original transcript and the request in this chat, then E15's timestamp link and B02/current-code comparison. Explain: “The data already included the opponent and weapon; the evidence view was hard to read. I chose to improve access to those facts rather than rebuild extraction.”

**5:00–7:00 — Change.** State the acceptance criterion before showing the before view and diff. Show the formatter, correct roster passed by whole-match review, separate passage/event phase labels and raw-data expansion. Explain that nothing here determines whether a tactic was good or bad.

**7:00–9:20 — Retest.** Show the focused test and full-suite results, then the same evidence from the same generated output in the improved app. Keep model/output fixed for this UI-only comparison. Open raw data and point to the unchanged ID. Mention regression coverage for side swaps, after-death/post-round labels, missing fields and stale roster identity. Read any passage you show yourself; no prose was changed by this improvement.

**9:20–10:00 — Limits and next step.** Acknowledge absent historical fixtures, nine recognized players in this selected extraction, unconfirmed mode and unavailable visibility/comms. Explain the failed-connection roster finding without inferring its cause; flag the held-weapon overstatement and broad first-25-record evidence preview before deeper coaching. Show the feature branch/PR once actually published; do not claim a link or commit that does not exist.

## Finish and send only when ready

The generated output and actual-app check are complete. Review `output/pilot-demo/generated-review.md` and `review-check-notes.md`; preserve the original and disclose the unsupported weapon wording. This whole-match report coaches losing Roster B, not mustbeinsane2 individually. Review the local diff, then obtain the user's approval to commit/push/open the PR because the earlier explicit no-push instruction has not yet been lifted. Exclude personal demos, generated artifacts, credentials and local planning material from the code PR unless separately intended.

Record the walkthrough in your own voice. Watch it once, check all five checkpoints, readable text/audio, credential-free tabs and working viewing access for the boss. A Loom has not been recorded or shared by this work. Sending an email requires the user's explicit instruction.

Draft reply, to finish later:

> Loom: [insert checked viewing link]
>
> Branch/commit/PR: [insert actual published links]
>
> I implemented a small part of B02: readable source evidence with player names, sides, locations and weapon while preserving raw citations and phase labels. I used my Mirage demo as mustbeinsane2. Baseline was 103 passed/6 skipped; retest was 104 passed/6 skipped, with six offline JavaScript checks included. The skips are missing historical fixtures. The generated output was saved/read and its evidence opened in the app. Manual checking caught an unsupported held-weapon generalization despite automated approval. Mode verification and targeted evidence selection remain follow-up work.
