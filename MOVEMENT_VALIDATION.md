# Movement-at-shot validation

Validated locally on 2026-10-12. This feature reports recorded movement around
shots and conservatively screens eligible rifle openings against a sourced
reference speed. It does not measure bullet accuracy, infer key presses, or
diagnose the cause of a miss. No model calls or publication were used for these
measurements and playback checks.

## Implementation and criterion

`demoparser2==0.42.0` requests every integer tick from 300 ms before to 200 ms after
each live firearm event, clipped to the round. Overlapping windows merge. Dense
shooter samples are stored separately from the existing narrative cadence, without
interpolation or duplicate evidence IDs. The analysis clips at death/disconnect
and checks a complete 125 ms history through the tick following the shot.

Only alive, upright, grounded, walking-mode rifle states with finite velocity,
stable weapon/scope state and no reload qualify. Missing ticks/state, ladders,
recent airborne state, vertical motion, crouching/transitions and unsupported
weapons remain unresolved. Speeds at ticks `fire-1`, `fire`, `fire+1` must all lie
above or below the reference with a 2 u/s deadband. Otherwise the result is timing
sensitive. Integer demo ticks do not provide subtick trigger timing, and these
three samples are not a guaranteed uncertainty bound on the true trigger instant.

The [versioned profile](cs2story/knowledge/movement_weapons.json) records weapon
data from GameTracking-CS2 commit `f68ba6aa2473367589e7cb249fc38814c9b90ff0`
(2026-10-08), checked on 2026-10-12. The full `weapons.vdata` download SHA-256 is
`46e7a84b46c620e8daf11c403ee9152a5faa1a033407748b527862aa3147236b`.
Its movement-inaccuracy fields are retained for provenance, not used as a spread
simulation. The demo build and server overrides have not been matched to this
profile.

The criterion comes from [Leetify's own glossary](https://leetify.com/blog/leetify-stats-glossary/),
which documents a 34%-of-weapon-speed screen, rifles only, excluding crouching and
filtering for spotted enemies. Our analysis does not establish spotted-enemy
visibility and is not that statistic. The seven supported rifles use these
reference speeds:

| Weapon | Unscoped u/s | Scoped u/s |
| --- | ---: | ---: |
| AK-47 | 73.1 | 73.1 |
| M4A4 / M4A1-S | 76.5 | 76.5 |
| FAMAS | 74.8 | 74.8 |
| Galil AR | 73.1 | 73.1 |
| AUG | 74.8 | 51.0 |
| SG 553 | 71.4 | 51.0 |

Recurrence uses one opening per burst, separated by more than 0.5 seconds or a
weapon change. A practice candidate needs at least five eligible openings with
enemy firearm damage/death within 0.75 seconds, including three above reference
in at least two rounds for the same weapon. This is an editorial evidence minimum,
not statistical significance. Nearby damage is only combat context: it neither
proves a particular bullet hit nor detects every duel. Damage-free engagements
remain in the full shot list but cannot produce a practice pattern by themselves.

Supported patterns include a conditional 30-repetition standing strafe-stop drill,
a 27/30 practice target, and a comparison against the next 20 eligible combat-linked
openings. Those numbers are proposed practice goals, not professional benchmarks.
The analyst and reviewer receive the profile, evidence, coverage and limits, and
are instructed to distinguish observed movement, recurrence and causal diagnosis.

## Real-demo measurements

| Selected player / demo | Live firearm shots | Burst openings | Eligible openings | Above-reference openings | Eligible with nearby combat | Recurring patterns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mustbeinsane2 / Mirage | 172 | 38 | 8 | 2 | 4 | 0 |
| ZywOo / Vitality–Spirit Nuke | 267 | 61 | 15 | 3 | 10 | 0 |

These denominators must travel with any result. For mustbeinsane2, 150 shots were
unresolved, 3 timing sensitive, 16 below and 3 above reference (including follow-up
shots). Unresolved reasons: 100 crouched/transitioning, 26 unsupported weapon,
20 vertical motion, 2 missing tick/velocity, 2 airborne/recent landing.

For ZywOo, 192 were unresolved, 13 timing sensitive, 58 below and 4 above reference.
Unresolved reasons: 102 crouched/transitioning, 60 unsupported weapon, 24 vertical
motion, 5 missing tick/velocity, 1 reload. This large exclusion set means that no
qualifying recurring pattern is not evidence of flawless movement. The narrow
combat-context subset can also miss recurring behavior in engagements without damage.

Mirage source: `match730_003845753808210624663_0006552559_389.dem`, SHA-256
`df7b954bd844d799ec817b9f756eb9e9acc5a2d225aa759cc3d8ed1a97c16d7a`.
Professional source: `vitality-vs-spirit-m2-nuke.dem`, SHA-256
`679efc6ae7d750e98124149ce5462956d7694b1c0936a655621475c7ed864136`.

The refreshed extractions retained 71,955 regular plus 19,861 dense-only samples
for Mirage and 98,330 regular plus 24,163 dense-only samples for Nuke, across all
players. Parse plus selected-player report took about 14 and 16 seconds locally;
these are observations on this machine, not performance guarantees.

## Actual CS2 playback spot checks

The Mirage demo was opened in the installed CS2 client, mustbeinsane2's first-person
camera selected, and the following three windows sought and played at 0.02 speed.
CS2 distinguishes demo ticks from game ticks; seeks used the parser's demo ticks.

| Round / shot tick | Telemetry speeds before / at / after (u/s) | Recorded result | Playback observation |
| --- | --- | --- | --- |
| 5 / 33292 | 91.162 / 83.742 / 76.942 | Above 73.1; first below-reference transition 33293–33294 (15.62–31.25 ms after event tick) | Correct player and Galil, A-site corner/smoke sequence, 20-round opening magazine and subsequent burst firing. |
| 5 / 33452 | 189.987 / 157.366 / 126.137 | Above 73.1; transition 33454–33455 (31.25–46.88 ms) | Correct Galil A-site sequence with lateral scene displacement, teammate and smoke; magazine decreases from 15 to 13 during the opening burst. |
| 3 / 22005 | 7.169 / 0 / 0 | Below 73.1 | AK on catwalk facing connector; first muzzle flash and magazine change from 30 to 29 captured. |

Both flagged Galil openings have no nearby damage event. Playback still shows
firing in a scene with enemy presence around smoke; absence of damage cannot be
described as absence of a duel. Spectator x-ray does not establish what the player
could see. The first Galil sequence also transitions into crouching shortly after
the opening; those follow-up states remain excluded rather than treated as repeated
standing movement mistakes.

**Playback validation is limited to scene and firing sequence.** The client displays
`TrueView: Disabled - old demo`. The visual checks do not validate exact trigger
timing, the millisecond slowdown brackets, key inputs, a movement-caused miss, or
the accuracy cutoff on the original game build. The professional fixture was parsed
and tested but was not visually played back. Generated reports retain
`playback_status: not_reviewed`; this manual check is a separate, source-specific
record and must not silently certify future analyses.

Local evidence in the ignored `output/movement-validation/` directory:

- `pilot-movement.json`, `zywoo-movement.json`: complete selected-player reports and cited raw evidence.
- `telemetry-validation.json`: hashes, coverage and extraction counts.
- `playback-validation.json`: source-specific playback observations and limits.
- `r5-t33280-before.jpg`, `r5-first-burst-firing.jpg`, `r5-t33440-before.jpg`, `r5-second-burst-firing.jpg`, `r3-t21993-before.jpg`, `r3-first-shot-playback.jpg`: inspected playback frames. Running frames are sequence observations, not exact tick-labelled measurements.
- `movement-desktop.png`, `movement-mobile.png`, `evidence-desktop.png`: actual rendered UI.

## Reproduction and checks

Load a demo in the local UI, select one player, then choose **Check movement at
shot**. Expand shot windows, inspect source evidence, or export JSON/text. This
path does not call a model. Older normalized files need re-parsing for dense state;
missing information stays unresolved.

```powershell
.venv/Scripts/python.exe -m cs2story.cli movement PATH_TO_DEMO --player mustbeinsane2 --out output/movement.json
.venv/Scripts/python.exe -m pytest -q -rs
node --test tests/*.test.cjs
```

Final suite: **145 passed, 4 skipped**, with one Starlette/httpx deprecation warning;
**10 JavaScript tests passed**. Skips are existing tests requiring separately named
downloaded/normalized/enriched fixtures. The new real Nuke dense-window integration
test ran and passed. Focused cases cover weapon/scope criteria, unknown state,
ladder mode, missing ticks, NaN velocity, burst grouping, life/round boundaries,
slowdown endpoints, recurrence evidence minima, source-reference resolution,
legacy sparse inputs, parser retention and the no-model API.

A Playwright smoke check against the real local server uploaded the 51 MB normalized
Mirage extraction, selected mustbeinsane2, ran the movement report and opened the
33292 evidence dialog. Desktop (1280 px) and mobile (390 px) screenshots were inspected.
No JavaScript errors or mobile horizontal overflow were observed. No paid analyst
or writer generation was run; prompt integration is covered by packet/reference
tests, not a claim that generated prose has been manually validated.
