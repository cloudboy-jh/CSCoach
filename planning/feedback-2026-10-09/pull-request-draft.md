# Proposed pull request

Title: Make narrative evidence references readable without losing raw sources

Evidence references currently expose JSON and player IDs, making it difficult to check who acted, where and with which weapon. This change presents named source fields before expandable raw data, using the active report's roster and recorded event sides. Passage and event phases remain separate; missing fields remain unknown. Narrative text and evidence exports are unchanged.

This is a small presentation slice of feedback backlog B02, linked to E15 (00:08:41–00:09:29), rather than new extraction or tactical inference.

Validation: project `.venv` baseline 103 passed/6 skipped; after change 104 passed/6 skipped. The new test runs six offline JavaScript checks covering side swaps, missing sources, damage, active-roster identity, phases and citations. A browser comparison used the same extracted event from a personal Mirage demo and verified raw-data access. Missing historical fixtures account for all six skips; the existing deprecation warning remains.

Additional validation: generated a whole-match review from the personal Mirage demo, saved/read the full output and opened its evidence in the live app. Manual review found an unsupported held-weapon generalization in the model output; it is preserved and documented separately. Broad citations also expose the limitation of a first-25-record preview. The UI change does not fix narrative grounding or source selection. The earlier before/after preview remains explicitly a diagnostic fixture. Paid generation was a separate validation run (11 internal requests, about $1.04 estimated).

Local branch: `codex/readable-evidence`. Not committed, pushed or opened as a PR yet. Keep personal demos/output, credentials and local planning materials out of the code PR unless separately requested.
