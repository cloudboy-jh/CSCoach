# Product refresh — October 28, 2026

Baseline saved and pushed before editing: `ee5b997`, branch `codex/readable-evidence`.

## Delivered

- Neutral monochrome website and Coach surfaces, clearer typography and controls, responsive practice section.
- Byte-based upload progress, indeterminate parsing/model activity, and completed-window progress for visual analysis. No invented completion percentage for opaque work.
- Local parse cache keyed by demo contents, installed demoparser2 version and application Python sources. Corrupt cache entries are reparsed. This is local prototype storage, not a multi-user authorization mechanism.
- Crosshair separation remains an observation; it no longer automatically grades placement as needing attention. Clearing order, unexpected heights and off-angles are part of coaching instructions and practice.
- Existing image detection readings remain reusable when deterministic coaching changes. Measurement version changes invalidate stale conclusions.
- Player practice endpoint and UI: recent pre-death utility inventory with source IDs, conditional alternatives for grenades actually present, and seven drills covering clearing order, aim, utility quality, game sense, buys and both pistol sides.

## Validation

- Full Python suite: 389 passed, 4 skipped. Focused post-edit suite: 61 passed.
- JavaScript suite: 40 passed, including upload-to-parsing progress transition and error preservation.
- Browser: integrated website, Coach practice endpoint/UI, expanded drill and 390px viewport. No horizontal overflow observed.
- One real 109,432,348-byte, 13-round demo: first parse 10.78 seconds; repeated cached parse 0.65 seconds. These are local worker timings, excluding upload/copy, AI analysis and replay rendering. Not a general latency guarantee.
- No new paid model generation was run. Prompt quality changes still need evaluation on a varied recorded-match set.

## Remaining product work

Economy and pistol content is practice guidance, not a new automatic strategic grade. Inventory immediately before death is not proof of inventory at the exact death tick or a safe missed opportunity. Exact better destinations and lineup execution still require map-specific verification. This pass does not reconstruct visibility, communications or player intent.

The site still uses the existing local backend. Accounts, payments, production storage retention, durable jobs and server-side replay capture remain deployment work. First-time parsing and AI generation require further profiling. Saved written reports are preserved; new generation uses the revised coaching instructions.

## Coaching reference review

The existing reference catalog includes [Refrag on entry timing, support and pre-aim](https://refrag.gg/blog/4-of-the-worst-cs2-entry-fragging-mistakes-that-you-probably-make/) and [Leetify on utility quantity and quality](https://leetify.com/blog/utility-ratings/). Rechecked October 28. Exercises and repetition counts in this pass are our practice suggestions, not validated benchmarks or copied scoring formulas.
