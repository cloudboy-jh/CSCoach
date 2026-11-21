# Guided review validation — 2026-11-20

Baseline was committed and pushed as `8499b92` before implementation.

## Six changes

1. One primary Review my match action with an optional written recap; detailed tools remain accessible.
2. Immediate recorded overview, independently checkpointed coaching/moments/recap, visible stage progress and retry of unfinished work. Double clicks deduplicate; switching player invalidates stale browser responses.
3. Up to three recorded-event or previously reviewed-image cards with a situation-specific exercise. Utility retention is an observation, not proof of a missed safe throw.
4. Source records remain inspectable. Missing-context/wrong-observation/not-useful feedback withholds the disputed exercise; withdrawing feedback restores it. Feedback does not retrain the model.
5. Persistent review history, selected focus and idempotent practice logs. Comparisons require different complete recordings for the same player, map and mode, and display observation coverage rather than a skill score.
6. Compressed demo imports, remembered player selection, plain stage labels and a refreshable saved-review URL.

## Verification

- Full Python suite: 406 passed, 4 skipped before the final compact-history/feedback hardening. Final focused review, upload and practice suite: 15 passed (includes one additional history regression).
- Existing browser-logic and Steam bot suites: 57 passed. Three new browser-logic regressions cover single-flight/stale responses, feedback drafts during polling and URL restoration.
- Interactive browser: start, save goal, log practice, refresh restoration, disputed advice and player isolation checked using explicitly synthetic test data.
- Retained 20-round Cache recording: overview in 0.374 s; recorded coaching and key moments complete in 1.996 s in one local run.
- One real configured `gpt-6.1-sol` written recap completed in 33.32 s with five validated items. Coaching stage 0.23 s, moments 0.86 s, written recap 30.19 s. Reviewed its cited flash-exposure and assist evidence. This is a successful sample, not a latency or accuracy guarantee.
- These timings start after parsing and exclude new replay capture. No claim of faster native parsing or capture is made.

Run focused checks from the repository:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_guided_reviews.py tests/test_demo_upload.py tests/test_practice.py -q --basetemp=output/pytest-guided-final
node --test tests/*.test.cjs
```

## Operational limits

Use one server worker. SQLite checkpoints survive restarts, but the executor is not a distributed job queue. Interrupted work requires explicit retry. Two reviews can execute concurrently, with at most eight queued/running. Review cache identity includes normalized match data, player, model and workflow version. Accepted completed stages are reused; model calls interrupted before checkpointing may incur a repeated charge when retried.

The app still needs authentication, per-account access controls, durable remote job execution and a tested replay-rendering host before public hosting. Replay capture continues through the existing local workflow; guided overview uses available cached images and does not silently launch capture. Backup `output/reviews.sqlite3` consistently with its WAL (prefer stopping the server or SQLite's backup API), match sessions and replay assets.

Comparisons are descriptive counts, practice logs are self-reported, and unobserved intent/communication remain unknown. This release does not claim reliable automatic assessment of every lineup, economy decision, angle-clearing decision or pistol strategy. Missing evidence should remain ungraded.
