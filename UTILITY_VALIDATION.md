# Utility review validation — updated 2026-10-15

## October 15: decision coaching and professional examples

- Added `utility_pro.json`: 319 native live releases across all ten players in the
  hash-verified Katowice 2025 Nuke fixture. Exact fire variants, release positions,
  sides, bomb phase and any personal firearm contact within six seconds are retained.
  Source date, URLs, original demo SHA-256 and native records travel with examples.
  This is one historical match, not representative current-meta frequency data.
- `scripts/build_utility_pro.py` reproducibly rebuilds/extends sources after checking
  demo/extraction/context hash agreement and map/roster/score. The regenerated
  serialized examples were compared with the bundled database and match exactly.
- Retrieval requires map, side, exact weapon, known matching origin, same bomb
  phase, <=512 horizontal and <=96 vertical units; excludes the player's own round
  in the source recording. At most two distinct player/round examples per card.
  It does not equate these examples with photographed recipes or infer destinations.
- Added exact-opponent flash interval relationships for self flashes, received and
  provided support, and friendly exposure. Future, expired, zero/invalid-duration,
  wrong-side and unrelated-target blinds do not establish support. Unknown duration
  is explicit. Contacts after selected-player death do not produce live support advice.
  Existing support changes the recommendation to preserve that timing rather than
  demanding another self flash. The real fixture lacks blind events; those paths
  are tested with synthetic evidence, not claimed as observed in this fixture.
- Added conditional site-take/retake/defense smoke guidance, separate self-pop and
  teammate-entry flash exercises, and late-throw/held-option accounting. HE and
  exact Molotov/incendiary continue to use sourced practice recipes. Firearm contact
  excludes grenade, knife, C4 and missing-weapon events.
- Round and overall feedback include bounded utility priorities, source-linked
  model facts, visible comparison cards and matching text/JSON exports. Saved
  older reports are unchanged until regeneration. No paid model call was made;
  model integration was checked through packet construction and offline tests.

Validation: full suite **313 passed, 4 optional skips** (one existing Starlette/httpx
deprecation warning). The focused utility/reader suite passed **105 tests** after
the final copy cleanup. Checked the live browser with the original normalized
fixture and filtered smoke coaching. No JavaScript errors were found.

Rebuilt all ten players' reports: every selected-demo evidence reference resolves.
ZywOo: 44 sequences, 27/27 assessable inventory windows and **37 cards with pro
examples**. Throw totals remain 8 smoke / 7 flash / 5 HE / 10 fire. Held options are
9 / 17 / 0 / **6**; the additional fire option was thrown after contact. His 18 round
entries plus overall story entry also have resolvable utility fact evidence.
Reports are under `output/utility-validation/zywoo-v3.json`,
`story-utility-priorities.json` and `pro-corpus-check.json`. The bundled professional
facts are distributable; original demos and full normalized matches stay ignored.

The following sections retain the October 14 baseline and its earlier counts.

Implemented a local end-to-end utility review: parser inventory retention → deterministic
sequence analysis → `/api/utility` and `utility` CLI → player UI → evidence and text exports.
No model request, external publication or game launch is needed. Existing movement,
mechanics, visual analysis and narrative generation remain available.

## Real demo

Input: `data/vitality-vs-spirit-m2-nuke.dem`, the existing Vitality–Spirit Katowice
2025 Nuke fixture. It is a historical validation recording, not a claim about the
October 2026 professional meta. The original file was not modified.

Re-parsed locally into `output/utility-validation/match.json` with inventory at every
retained state. ZywOo has 44 review sequences and 27/27 combat sequences with a
recent pre-contact inventory snapshot. Native live throw counts agree exactly:

| Family | Recorded throws | Held options to review |
| --- | ---: | ---: |
| Smoke | 8 | 9 |
| Flashbang | 7 | 17 |
| HE | 5 | 0 |
| Molotov/incendiary | 10 | 5 |

Held-option counts are review candidates, not mistake counts or a player rating.
The native event list lacks `player_blind`; the UI explicitly marks flash effectiveness
unavailable. The version-2 JSON includes 383 evidence records including shared match context and per-release position samples.
All sequence evidence references resolve. Raw extraction and report stay under ignored
`output/`; no large demo or generated data was added to Git.

The parse command wrote its full JSON successfully, then its existing terminal success
message hit the Windows console's Unicode arrow encoding limitation. The normalized
file was subsequently loaded, validated and used successfully by the utility CLI and UI.

## Analysis boundaries

- Sequence anchors are the selected player's native grenade throws and enemy firearm
  damage/death contacts, with four seconds on each side; overlapping windows merge.
- Only live-round events are graded. Grenade effects after death remain explicitly
  marked inside the sequence. Freeze time, post-round cleanup and decoys are excluded.
- Native `grenade_thrown` counts releases; `weapon_fire` and detonation records do
  not create duplicate throws. No input technique is inferred for the player's throws.
- Inventory uses a living snapshot at or before contact minus two seconds, at most
  0.5 seconds old. There is no interpolation or round-start carry-forward.
- Alternatives include the recorded place, named opponents, combat damage/result,
  throw-to-contact timing, friendly/self damage and recorded flash exposure where available.
- Team utility in the same window is inspectable, but is not called nearby support
  without spatial/visibility evidence. Unknown side relations stay unknown.
- Damage/blinds are sequence observations grouped by actor and family, not projectile
  effectiveness scores. Missed-shot-only exchanges are not currently anchors. Missing
  visibility, intent, communications, safe throw time and enemy knowledge stay unknown.
- Repetition counts and success targets are editorial practice prescriptions.

## Sources and recipe coverage

Source inspection date: **2026-10-14**. Bibliography and execution records are versioned
in `cs2story/knowledge/utility.json`, included in every exported report and visible in the UI.

- [Refrag support-player training](https://refrag.gg/blog/using-refrag-as-a-support-player/)
  (2025-08-01): coordination of flashes, smoke/fire for space, and readiness to join the fight.
- [Refrag NADR guide](https://refrag.gg/blog/getting-started-with-nadr-utility-hub/)
  (2026-07-14): test damage and flash exposure with practice opponents at multiple positions.
- [A Main smoke from T Roof](https://csnades.gg/nuke/smokes/a-main-from-t-roof):
  stationary, both-button middle-strength jump throw; source updated 2025-01-26.
- [A Site flash from T Roof](https://csnades.gg/nuke/flashbangs/a-site-from-t-roof-b):
  stationary left-button throw; live page updated 2025-02-05 (search index differed by one day).
- [Hut Roof Molotov from Silo](https://csnades.gg/nuke/molotovs/hut-roof-from-silo):
  stationary left-button throw; source updated 2024-01-19.
- [T Red HE from Under Silo](https://csnades.gg/nuke/hegrenades/t-red-from-under-silo):
  stationary left-button throw; source updated 2023-11-10.

Four CT recipes were added:

- [Trophy HE from Ramp](https://csnades.gg/nuke/hegrenades/trophy-from-ramp-a):
  running left-button release; source updated 2023-11-10. Numeric run duration is
  not supplied; the source video remains the release reference.
- [B Dark incendiary from Ramp](https://gonade.app/nade/nuke-b-dark-from-ramp-incendiary):
  standing left-button release, explicitly documented as an incendiary.
- [A Site flash from Heaven](https://gonade.app/nade/nuke-a-site-from-a-heaven-flash):
  standing left-button release.
- [Hut smoke from Heaven](https://gonade.app/nade/nuke-hut-from-a-heaven-smoke):
  standing left-button release.

GO NADE does not expose an exact publication/update date on these pages; it remains
null instead of treating the inspection date or image cache version as publication.
The original eight Nuke recipes have **16 locally bundled photographs** under
`cs2story/static/utility-reference/`. Each photo has a source media URL, inspection
date, SHA-256 and, for CSNADES video frames, a timestamp. Source watermarks and
crosshairs remain intact. The images were visually inspected; no images were generated.
CSNADES standing/aim frame times in seconds respectively: T smoke 6/12, T flash 5/12,
T Molotov 2/7, T HE 2/8, CT HE 2/4. GO NADE photos retain their published first/last
setup/aim roles. Package data includes the nested image directory.

### Nuke situation matching

- Require map, recorded side and exact canonical grenade. An incendiary cannot
  match a Molotov recipe; unknown inferno effect types cannot supply that identity.
- Use each release's own at-or-before sample, no more than 0.5 seconds old. Held
  options use the existing two-second pre-contact decision snapshot. Preserve all
  chosen sample IDs as resolvable evidence, including those outside the sequence pad.
- Require a known matching origin area and at most 512 horizontal units. Source
  console Z is treated as standing-eye height; compare demo origin +64 with a
  64-unit vertical tolerance. This is an explicit approximate coordinate convention,
  not a proven exact floor, route or executable position. The setup photo is authoritative
  for practice. Missing/nonfinite positions fail closed.
- When firearm contact occurs within four seconds of a release (or first contact
  for held options), require a related contact region. This is labelled hindsight,
  never player knowledge. Deployments without nearby contact only get nearby setup
  practice; no target intent is inferred. Rank by distance, retain at most two.
- No-match reasons distinguish absent evidence, missing exact-variant coverage,
  distance/height/origin mismatch and unrelated contact. The full library remains
  separately browsable and is never promoted into an exchange by map/side alone.

The real ZywOo fixture produces **one matched practice reference**, round 17 CT HE
from Ramp: 497 horizontal units from the published start, anchor tick 144882.
This is explicitly repositioning practice with unknown route/time/safety, not a
claim that he executed that lineup. His outside incendiaries do not match the
lower-Ramp incendiary. No match was forced to increase coverage. Origin nav-area
names were checked against nearby samples in the real fixture (Roof, Silo, Outside,
Ramp and Heaven).

**Remaining limits:** no current-build rethrow validation or right-button-only recipe.
The six-map expansion below adds walking, forward-tap jump and crouch-jump recipes. No professional adoption frequency,
meta ranking, prior enemy knowledge or guaranteed tactical superiority is asserted.

## Tests

The original Nuke implementation passed 237 tests with four optional tests skipped.
Expansion validation results are recorded below.
One existing Starlette/httpx deprecation warning remains. No paid generation calls
were made. New checks cover wrong side/map/floor, far/unknown/nonfinite positions,
exact grenade identity, multiple release positions, future/stale evidence, held
snapshot choice, retrospective context, image hashes and CT family coverage.

Coverage includes stale/future/missing/dead inventory, all four families and decoy
exclusion, deduplicated native throws, side-separated damage, after-death effects,
missing blind streams, unknown blind durations, evidence integrity, map scoping,
API expiry/selection errors, real-demo counts, safe DOM rendering, filters, image
failure fallback and text export provenance.

```powershell
.venv/Scripts/python.exe -m pytest -q
node --test tests/evidence.test.cjs tests/coaching.test.cjs tests/utility.test.cjs
.venv/Scripts/python.exe -m cs2story.cli utility output/utility-validation/match.json --player ZywOo --out output/utility-validation/zywoo.json
```

## Browser verification and local artifacts

The final app was exercised at http://127.0.0.1:8000 with the freshly parsed
professional fixture. Selected ZywOo, rendered the review, expanded the real
exchange/source-record dialog, inspected the paired local standing/aim photos and explicit throw
controls, and downloaded the text export. Browser error logs were empty.

Local deliverables in `output/utility-validation/`: `zywoo.json`, `review.md`,
`preview.html`, `matched-lineup-preview.jpg`, `review-preview.jpg` and `lineup-preview.jpg`. The portable HTML
contains the report, UI code and all 16 photos embedded for offline viewing.

## Files changed for this implementation

- `cs2story/utility.py`: sequence analysis, observations, conditional coaching and evidence report.
- `cs2story/knowledge/utility.json`: source/version/date manifest and 54 execution recipes.
- `cs2story/static/utility-reference/`: 110 attributed setup/aim/release/detail photographs.
- `pyproject.toml`: include nested image assets in packaged installations.
- `cs2story/parser.py`: all-retained-snapshot inventory and available-event metadata.
- `cs2story/server.py`: local utility endpoint.
- `cs2story/cli.py`: utility command.
- `cs2story/static/utility.js`: UI, filters, photos, source links and text export.
- `cs2story/static/app.js`: utility action, active view and export integration.
- `cs2story/static/evidence.js`: display recorded inventory and blind duration.
- `cs2story/static/index.html`: utility control and content container.
- `cs2story/static/style.css`: utility layout and responsive styling.
- `tests/test_utility.py`, `tests/utility.test.cjs`, `tests/test_evidence_ui.py`: regression coverage.
- `README.md`, `UTILITY_VALIDATION.md`: usage and validation scope.

The repository already had substantial uncommitted movement/visual work. Those files
were edited only at the integration points above; unrelated changes were preserved.


## Seven-map expansion (2026-10-14)

| Map | Setups | T | CT | Remaining side/family gap |
| --- | ---: | ---: | ---: | --- |
| Cache | 7 | 3 | 4 | T HE |
| Nuke | 8 | 4 | 4 | None |
| Inferno | 8 | 3 | 5 | T HE |
| Dust II | 8 | 4 | 4 | None |
| Mirage | 7 | 3 | 4 | T HE |
| Ancient | 8 | 4 | 4 | None |
| Anubis | 8 | 4 | 4 | None |

46 additional GO NADE source pages and all 94 associated photos were inspected.
The catalog now contains 54 recipes and 110 local images. Every new recipe retains
its exact page URL, source image URLs, image hashes, controls and console coordinates.
Source pages did not provide exact update dates; these remain null. Single-photo
candidates and a Car recipe with suspect coordinates were excluded.

Moving throws preserve initial and release images separately. Cache White Box has
three steps (setup, aim, release); Inferno Coffins has setup, aim and a zoomed aim
landmark. Source boilerplate calling every final image a release was checked against
the actual photograph. Middle-strength means both mouse buttons. No physical
middle-mouse binding or unspecified movement duration is invented.

The new maps have no verified demo-callout mapping. They require the correct map,
side and exact weapon plus <=128 horizontal / <=48 vertical units, with approximate
+64 standing or +46 crouching eye-height adjustment. Matches are explicitly
`nearby_setup_only`, including when combat is recorded: no tactical fit is asserted.
Nuke's origin and contact-region checks remain intact. No actual demo from the six
added maps was used; coordinate/side/weapon/floor rejection tests use synthetic
samples for every added recipe. Current-build landing and reachability are unverified.

`GET /api/utility/library` and **Browse utility · 7 maps** work without a loaded demo.
Map, side and exact-grenade filters retain visible coverage gaps; text and JSON
exports include the source attribution and all photo steps. Review reports still
filter the catalog to the recorded map, so another map's recipes cannot leak into
an exchange. No new model calls or game launches are required.


Expansion checks passed: **285 tests passed, four optional tests skipped** in the
full Python suite; focused utility/API/reader tests passed 77; the six standalone
utility JavaScript tests passed. The existing Starlette/httpx deprecation warning
remains. Browser checks exercised all seven map filters, CT/exact-incendiary
selection, Cache's three-step throw and Inferno's zoomed crouch-jump alignment.
Anubis source images loaded at 2560 pixels wide. No browser warning/error was
recorded. Downloaded text export contains all 54 console setups and 110 photo
source citations. Saved preview: `output/utility-validation/seven-map-library.png`;
actual browser export: `output/utility-validation/seven-map-library.md`.

## Photo-led utility review — 15 October 2026

The utility reader now opens with an actual first-person throw frame beside a source-attributed professional tutorial, with setup/result photographs and ordered instructions. Measurements, timelines and the earlier conditional utility review are collapsed. Missing photographs are explicit; reference photos are never shown as the selected player's replay.

Validated end to end on the local Mirage recording (SHA-256 df7b954bd844d799ec817b9f756eb9e9acc5a2d225aa759cc3d8ed1a97c16d7a), player mustbeinsane2, round 2. CSDM rendered the setup and aim before smoke release. The smoke's native projectile and detonation establish a 7.797-second flight. Nearby native navigation samples agree on SnipersNest. The published Window tutorial lists a 6-second flight and supplies standing, aim and landing photographs, running jump-throw instructions, and professional usage attributed to magixx and sh1ro. This is a same-target-area practice candidate, not proof of identical coverage or faster overall setup.

Tutorial source: https://nades.ai/mirage/smoke/window-from-t-spawn-run-jump-throw (inspected 2026-10-15). Images remain source-hosted and credited; an internet connection is required. Its usage data has not been independently replay-verified. The new photographed professional tutorial catalog currently contains ONE Mirage Window smoke. The existing 54 source recipes and 319 professional release records are separate datasets and are not relabeled as verified visual alternatives. Flashes, HE and fire throws can be captured, but need additional photographed pro tutorials before same-target comparisons can be shown. Held utility cannot have an actual throw screenshot; its conditional review remains in the expanded analysis.

Newer demos lacking grenade_thrown are handled by uniquely pairing grenade weapon input with a native projectile spawn within 32 ticks. Native spawn time is retained separately from input time; ambiguous ownership/type/pairings are rejected. This is partial release recovery and does not prove absence of a throw. The Mirage validation recording yields 24 selected-player releases.

Local capture requires the original matching demo, CS Demo Manager, FFmpeg and a replay-compatible CS2 build. Cached photos bind to demo hash, player, throw ID and release time, and file hashes are checked. The older February 2025 Katowice Nuke demo cannot render in the installed build (NETWORK_DISCONNECT_REPLAY_INCOMPATIBLE; network version 14065); no substitute image was used.

Validation: full Python suite 320 passed / 4 skipped before the final additional API/cache checks; targeted utility replay tests and UI tests cover rejected pairings, floor/side/weapon mismatches, missing references, player-specific image integrity, capture validation, safe media URLs and collapsed evidence. Real Mirage screenshots were visually inspected.


## Spawn timing correction — 15 October 2026

The prior 7.8s-versus-6s flight comparison was an invalid basis for recommending a faster opening. It is superseded. Mirage round 2 starts at 13945; release 13973 is +0.4375s; smoke detonation 14472 is +8.234375s. The exact live-start sample is (1216, -115, -163.96875), matching CSNADES spawn #4 in XY and within the documented eye/origin vertical tolerance. The player's aim is a different variant from the published guide; no aim error is inferred. The tutorial landing photo was inspected and shows mid Window above underpass, not B Market Window.

The visual and narrative review now preserve early spawn-release timing, remove flight-only upgrade claims, and show the matched spawn guide separately from professional alternatives. Detonation is explicitly not full bloom or proof of CT visibility denial. No CT/AWP arrival threshold is guessed.

New knowledge: ten Mirage T spawn positions, source-specific IDs, practice angles, individual tutorial URLs and forward/jump/release instructions from https://csnades.gg/guides/mirage-instant-window-smokes (source updated 2025-02-24; inspected 2026-10-15). Spawn #4 has a source-hosted aim photograph. Guides are not current-build rethrows or independently verified pro-use records. Eligibility requires exact freeze-end native state, standing/grounded posture, correct map/side, <=2 horizontal units and <=8 vertical units after the documented standing-eye offset. Early release recognition additionally requires <=1s and <=32 horizontal units from spawn at the recorded release. These thresholds describe observed early execution, not guaranteed optimal timing.

Regression checks cover late/missing snapshots, wrong floor/map/side, movement away, delayed release, ambiguous destination, retained working variants, narrative evidence and photo/guide presentation.
