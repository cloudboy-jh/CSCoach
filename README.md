# CS2 Narrative

Preparing to host the app? Start with [the launch instructions](docs/LAUNCH.md).
The `deploy/` scripts prepare private Windows staging; they do not enable public multiuser access.

A local prototype for readable, cinematic and factual stories from a CS2 demo, with player and team performance review. The current reader uses model-generated passages. It does not substitute a local timeline when generation fails.

New reviews use concise CS2 language for readers who already know the game. Busy
rounds target 3–5 bullets (60–100 words), quiet lives 1–2 bullets (20–50 words),
and whole-match reviews 4–6 bullets (120–200 words).
These are editing targets, not truncation limits: decisive action, team context,
useful uncertainty, citations and actionable drills remain intact. Writer and
reviewer share the same vocabulary guidance. Saved reports display as bullets with their original
wording intact; tighter wording applies when generating a new review. Text exports
also use bullets, with evidence and phase labels preserved.

## Clone and set up

The bundled reader fix for recent CS2 `fixed8` replays targets **Windows x64,
Python 3.12**. The launcher installs the prebuilt wheel without compiling it.
Build provenance and the source patch are in `vendor/demoparser2-fixed8`.
Windows parser workers are capped at 3 GB of committed memory and 20% CPU.

```bash
git clone https://github.com/EvandersEar/cs2-narrative.git
cd cs2-narrative
python3 start_local.py
```

On Windows use `py -3.12 start_local.py`. Copy `.env.example` to `.env` and add your own API credentials before generating narratives; generation incurs API charges. The launcher creates a local `.venv`. Run tests with `.venv/bin/python -m pytest -q` (Windows: `.venv\Scripts\python.exe -m pytest -q`).

Raw demos, normalized professional-demo data, generated output and credentials are excluded from Git. The saved professional browser example requires the local `data/` and `output/` artifacts described below; a fresh clone does not include them. The approved review can be read immediately in [examples/katowice-match-review.md](examples/katowice-match-review.md). The synthetic fixture is included, and optional demo integration tests skip when their inputs are absent. See the demo acquisition and generation commands below to produce your own artifacts.

## Read the current output

Start the server and open http://127.0.0.1:8000/?example=current. **Read Vitality–Spirit · Nuke** opens the saved professional example without another API call: a scene-setting introduction, both team rosters, all 18 rounds opening on ZywOo’s action and closing with the team outcome, and a closing conclusion. Read straight through; no round selector is required. Player/team coaching appears as visible bullets below each round and in an overall match review. Evidence expands on demand.

```bash
.venv/bin/python -m cs2story.cli serve --port 8000
```

The example comes from Vitality–Spirit, Nuke, map two of the IEM Katowice 2025 grand final. Its source and validated broadcast context are in `examples/contexts/katowice-2025-nuke.json`. The full generated report is `output/vivid-trace/report.json`, with a readable export beside it. Narrative time uses relative transitions; precise timestamps remain in the source evidence. Player passages use a conversational caster voice and integrate teammates’ action, with a short team coda. The reader refuses older local reports in place of that example.

## Keep your review while exploring

Key moments now opens a continuous coaching feed. Each card keeps its takeaway,
practice cue, utility comparisons, and expandable replay together. Use **Make this
my practice focus** to update the desktop practice rail; on smaller screens it
appears below the feed. Jumping to a round leaves the other moments visible.
Background replay completion preserves the practice selection, open replay
sections, and selected frame. Existing local replay preparation and caching are
unchanged; this UI update does not claim faster model generation or demo parsing.

The neutral conversation layout keeps the round story and utility feedback in one
reading flow. **Home · return to review**, the brand link, and **Read the round
story** return to the existing narrative and reading position after opening the
utility lab or library. They do not regenerate the story or load another match.
The completed narrative, evidence, match review and selected perspective are saved
in IndexedDB on this browser/device and restored on reload. Starting another match
replaces the current saved reading session. If browser storage is unavailable, a
footer notice recommends exporting the review. After a server restart, saved reviews remain readable. Parsed matches are also
retained under `output/match-sessions`; if those files are removed, import the
original demo again before starting fresh analysis.

Browser regression (local server on port 8000, Playwright and Edge installed):
`node scripts/check_reader.cjs`. It creates a synthetic fixture, intercepts narrative
generation, checks both utility return paths, reload, reading position, intentional
match reset and mobile overflow, and saves screenshots under
`output/reader-validation/`. It makes no paid model requests.

## Guided player review

Open `/coach`, load a match and confirm your player, then choose **Review my match**.
Recorded stats, up to three evidence-backed practice options and key moments arrive
in stages. **Include a written coaching recap** opts into model generation; it is off
by default. **Explore all review tools** retains the existing detailed tools.

Reviews, feedback, practice goals and self-reported sessions persist on the server
in `output/reviews.sqlite3`. Opening the same match/player/model reuses saved stages.
A failed stage can be retried without repeating completed work. After a restart,
interrupted work waits for an explicit retry; restarting does not trigger paid calls.
Match history reopens reviews, including their selected player. Keep the database
and parsed match/replay files together when backing up this local installation.

Imports accept `.dem`, normalized `.json`, `.dem.bz2`, `.dem.gz`, and a ZIP containing
exactly one demo. Decompression is bounded and does not extract archive paths.

This remains a **single-server, single-user local app**: run one Uvicorn worker.
The review queue is process-local and the database has no account isolation.
Do not expose this build as a public multiuser service. See
[guided review validation](docs/guided-review-validation.md) for checks and limits.

## Review why a match went this way

**Review the whole match** opens a separate compressed review of both teams, independent of the selected player and round story. It builds an analytical brief from the match setting, both complete rosters, resources, support and the full match arc. A separate writer composes one article; an annotation stage attaches evidence without a prose field, and factual and unfamiliar-reader audits run separately. The review loads independently of the selected-player report. Both rosters are introduced. In Player mode, the selected player also receives a short closing recap; the article itself still covers both teams. The perspective controls remain available to choose another player. The existing map/mode reference guides interpretation; missing visibility, communication, utility coverage and tactical intent remain unknown. Chance is considered through concrete volatile events without inventing luck probabilities.

The review ends with three evidence-backed bullets each for the winner’s key advantages, the loser’s key problems, and three improvement priorities for the losing team. These summarize the article without rewriting it. Priorities are grounded in recorded weaknesses rather than claims about unseen tactical mistakes.

The saved Vitality–Spirit example includes a reviewed match analysis, so opening it does not incur another API call. For a newly loaded demo the review is a separate paid model request. Text and evidence export follow the currently displayed view. **Read the round story** returns to the detailed narrative.

```bash
.venv/bin/python -m cs2story.cli review data/katowice-nuke-review.json \
  --context examples/contexts/katowice-2025-nuke.json \
  --out output/match-review/review.md --json-out output/match-review/review.json
```

The review packet covers every roster member and round, with whole-map and per-side player metrics, direct utility/friendly damage, phase-separated assist credit, native grenade deployments and combat flags, opening resources, bomb custody, exact plant-tick positions and alive counts, and observed objective intervals. It excludes post-round cleanup, labels after-death credit and preserves all cited source records. Partial or tied recordings do not get a fabricated winner. API: `POST /api/match-review` with `match_id` and optional `model`. Failed generation publishes no replacement review.

## Generate a story

Load an extracted `.dem` or normalized `.json`, select a player or stable roster, and generate. The model receives a reader briefing, chronological scoreboard, team/side relationships, a bounded player trace and supporting evidence. The extractor captures quarter-second state plus event-time snapshots: view angles, native velocity, walking/crouching/airborne state, scope/reload state, ammunition and weapon inspection state. Fatal damage and shooter/victim locations remain distinct. Player passages follow the action in short paragraphs; the wider team account closes each round. Narrative and performance analysis use separate instructions. Evidence is available on demand, rather than being repeated in every paragraph.

The browser requires an OpenAI key in the project's `.env`; credentials stay on the server. Generation sends the selected match material to the provider and incurs API charges. The saved professional example can be read without a new generation request.

Evidence references open a readable source-record view: player names, recorded sides and locations, weapon, round/tick and phase where available. Passage phase and event phase remain separate (an after-death contribution can occur during a live round). Missing fields remain unrecorded, and raw source data stays available in the same dialog. This is a display of evidence, not a tactical diagnosis or substitute narrative.

The offline evidence-reader checks run with `node --test tests/evidence.test.cjs tests/coaching.test.cjs`. The Python test suite runs them too when Node.js is on PATH; otherwise it reports an explicit skip. They do not call model APIs.

```bash
.venv/bin/python -m cs2story.cli parse match.dem --out output/match.json
.venv/bin/python -m cs2story.cli roster output/match.json
.venv/bin/python -m cs2story.cli narrate output/match.json --player PLAYER \
  --writer openai --llm-feedback --feedback \
  --out output/story.md --json-out output/story.json
```

Use a Steam ID or an exact unique display name. Stable team IDs A/B follow roster identity through side swaps. An optional `--context` sidecar provides sourced event/series information after validation against the map, roster and result. Unknown event context stays unknown.

`narrate` now defaults to model generation. Explicit `--writer local` remains a diagnostic evidence export; it is not used by the current reader or as replacement prose. Anthropic is available through `--writer anthropic --model claude-sonnet-5-5` with `ANTHROPIC_API_KEY`. Reviewer selection must match available provider credentials.

## Generation and review

The default writer, analyst and reviewer are `gpt-6.1-sol`. Explicit model arguments and existing environment overrides remain respected. Roles can be configured independently:

```dotenv
OPENAI_WRITER_MODEL=gpt-6.1-sol
OPENAI_WRITER_EFFORT=medium
OPENAI_ANALYST_MODEL=gpt-6.1-sol
OPENAI_ANALYST_EFFORT=medium
OPENAI_REVIEW_MODEL=gpt-6.1-sol
OPENAI_REVIEW_EFFORT=medium
CS2_GENERATION_WORKERS=3
```

Generation uses a bounded output budget (10,000 tokens by default per request) and retries with specific correction instructions. Whole-passage review receives shared context and all selected section facts. Structural checks retain evidence IDs, required decisive actions, bounded passage length and explicit life phases. Numerical/semantic claims and readability are reviewed against the passage, not through isolated keyword rejection.

Round and team coaching is requested as three short, source-linked takeaways per subject: contribution, consequence or limitation, and a concrete review priority. Round takeaways appear below each round; overall takeaways summarize the whole recorded match. Existing reviewed entries display as bullets without truncation or rewriting, so older reports may have longer lists. The browser text export includes these lists. If coaching was not generated, the reader says so instead of substituting a diagnosis.

The overall player review closes with **Your next-match plan** after the narrative
conclusion. Its five source-linked points are **Focus first**, **What you do well**,
**How to improve**, **Stay consistent**, and **Build on your strength**. The recap
uses the selected player's full recorded match, stays within 120 words total and
35 per point, and is independently reviewed. Improvement practice addresses the
chosen priority; consistency and expansion advice build on the named strength.
Thin evidence stays qualified rather than becoming invented praise or a flaw.
The recap is included in text and evidence exports, and is saved with the review.

New narratives with performance review enabled generate the recap in their existing
overall-coaching request. Older saved narratives retain their original prose and
show a missing-recap notice. **Review the whole match** reuses an available recap
for the selected player, or requests only that player's recap through
`POST /api/player-summary` (`match_id`, `player`, optional `model`). It reuses saved
visual findings without launching a new capture. Adding/changing a recap does not
regenerate an existing whole-match article. Recap failure leaves that article
readable and retryable. New recap generation uses the configured model and incurs
API charges; reopening an existing recap does not.

Coaching may cite measured durations to identify playback review windows; the factual reviewer checks their values and endpoints. Cinematic story prose keeps relative timing. Coaching retries retain earlier correction instructions for unresolved subjects.

If a section still fails, the request fails: no mixed model/local report is published. Rejected drafts and reasons are saved under `output/generation-failures/`. CLI output files are written only after the requested generation stages succeed. The browser clears the previous result when starting a new generation so stale output is not presented as the new result.

The independent model review is fallible. Successful review is not a human accuracy certificate or a readability score. See [REBUILD.md](REBUILD.md) for the reassessment, acceptance criteria and remaining work.

## Evidence and assessment scope

### Utility and opportunities

Select one player and choose **Review utility & opportunities** for local analysis
without model charges. It groups live throws and firearm damage/death contacts into
contextual sequences, shows grenade timing and observed effects, and compares the
sequence with sourced high-level training principles. Smoke, flashbang, HE and
Molotov/incendiary are covered; decoys are excluded. Round and grenade filters,
source-record inspection, text export and full JSON export are available.

The parser now keeps inventory at all retained snapshots. A possible missed
opportunity requires a recent, alive inventory snapshot about two seconds before
contact and no intervening recorded throw of that grenade family. This is a
conditional review option, not proof that throwing was safe or preferable. Old
normalized matches without recent inventory keep their observed throws but do not
inherit guessed inventory from round start. Re-parse the original demo for coverage.
Friendly/self damage and flash exposure can change the suggested practice priority.
Effects are sequence totals, not reconstructed projectile attribution.

Choose **Browse utility · 7 maps** to open the library without a demo. It contains
54 photographed setups: Cache (7), Nuke (8), Inferno (8), Dust II (8), Mirage (7),
Ancient (8) and Anubis (8). Filter by map, side and exact grenade, including separate
Molotov and incendiary choices. Every map includes all four grenade families and
both sides; T-side HE coverage is still missing on Cache, Inferno and Mirage.
The 110 bundled source photos distinguish setup, aim, release and zoomed landmarks.
Each recipe preserves source links, inspection dates, practice coordinates and
explicit controls, including walking, running, crouch jump and forward-tap jump.

Exchange cards require map, side, exact grenade and a recent position. Nuke also
checks mapped origin/contact regions within 512 horizontal and 64 vertical units.
The six added maps use a stricter 128/48-unit proximity check and explicitly label
matches as nearby setups only: their tactical fit and demo-callout mapping are
unverified. Each release is matched separately; held options use the pre-contact
snapshot. Matches explain distance, evidence tick and matching basis. The eye-height
adjustment (+64 standing, +46 crouching) is approximate. No route, safe throw time,
prior enemy knowledge or exact execution is inferred. Contact matching is hindsight.
No recipe has been rethrown on the current build. Right-button-only coverage remains
absent. `GET /api/utility/library` returns all seven maps and derived coverage gaps;
individual review reports include only their recorded map's recipes.
Utility decisions now also appear in newly built round and overall player coaching,
and in text/JSON exports. Each priority says **What you did**, **What to try instead**,
why it may help and how to practise it. New model coaching receives the same cited
facts and professional references. The saved professional example is enriched with current utility cards locally on load; its generated prose and original cited facts stay intact. Round review retains every utility sequence, with release times measured from live-round start. The match summary remains bounded. Feedback identifies useful recorded damage or flash support, flags friendly exposure, and leaves unmeasured effects open for replay review. Matching professional examples prefer different players where available.

The database additionally includes **319 recorded professional releases** from all
ten players in Vitality–Spirit, Katowice 2025, Nuke. Comparisons require the same map,
side, exact grenade, origin area and bomb phase, within 512 horizontal/96 vertical
units. Examples retain match/date, player, round, tick and original source records.
A player's own round in that demo cannot benchmark itself. These are historical
position/timing analogues, not verified identical destinations, prescribed throw
inputs, or a current-meta ranking. Professional examples currently cover Nuke only;
the photographed practice library still covers seven maps.

Flash coaching distinguishes self-flash timing, teammate support received, support
provided and friendly exposure. A support link requires the actual combat opponent
and a recorded blind interval overlapping contact; a throw elsewhere in the same
time window is only timing context. Unknown duration cannot establish overlap.
The pro fixture has no blind-event stream, so it cannot verify professional pop
flashes or enemy blindness. Self pop flashes and coordinated entry flashes remain
explicit practice alternatives. Smokes get site-take/retake/defense alternatives
from recorded contact area and bomb phase; HE and exact Molotov/incendiary recipes
retain their existing effects, safety checks and photographed instructions.
Throwing a grenade after contact no longer hides its pre-contact held option.

Extend/rebuild the professional database from a complete normalized extraction and
its original demo. The builder checks the demo hash against extraction and source
context, validates roster/map/score, and replaces only the named source ID:

```powershell
.venv/Scripts/python.exe -m scripts.build_utility_pro --match output/utility-validation/match.json --context examples/contexts/katowice-2025-nuke.json --demo data/vitality-vs-spirit-m2-nuke.dem --id katowice-2025-nuke --title 'Vitality vs Spirit · Katowice final, Nuke' --played-on 2025-02-09 --out cs2story/knowledge/utility_pro.json
```

```powershell
.venv/Scripts/python.exe -m cs2story.cli utility match.dem --player PLAYER --out output/utility.json
```

See [UTILITY_VALIDATION.md](UTILITY_VALIDATION.md) for real-demo results, source
provenance, exact scope and changed files.

### Mechanics practice

**Get mechanics drills** gives the selected player a local practice plan without
model charges. Round stories also include a practice card for each player with
recorded firing or firearm combat, followed by expandable measurements. Cards
provide a reason, concrete setup and repetitions, and a measurable practice goal.
The text export includes the same exercises. New model coaching must include a
cited drill with a repetition count or measurable goal; a playback question alone
does not satisfy the player coaching contract. Saved older prose is not rewritten
until it is regenerated.

The parser retains paired quarter-second windows for damage participants. Analysis
measures horizontal view-angle alignment to a recorded combat opponent, handles
yaw wrapping, and leaves gaps, dead states and partial windows ungraded. Large
recorded corrections can select pre-aim practice; nearby damage from multiple
opponents can select cover/isolation practice; supported movement patterns can
select stopping drills. Other recorded exchanges receive a clearly labelled
situation-based precision exercise. Single events do not establish recurring flaws.

**The visual review adds visible-target and head-placement assessments.**
The local geometry-only analysis still cannot resolve walls, smoke or head position;
use the image review below for those findings. Exercises are editorial prescriptions,
and their success goals are practice targets rather than professional benchmarks.
Re-upload the original demo to extract the new paired windows; old normalized data
can still yield scenario exercises but is never silently treated as dense evidence.

Reproduce on a local demo with `python -m scripts.validate_practice DEMO --player
PLAYER --out output/practice-validation`. Add `--coach --round 3` to make paid
writer/reviewer calls for that round. Offline coverage is in `tests/test_mechanics.py`
and `tests/coaching.test.cjs`.

### Visible threats and crosshair placement

Upload the original `.dem`, select a player, and choose **Analyse visible threats
and aim**. For original demos the **Review visible threats and crosshair placement
before writing** option is checked by default: narrative generation waits for the
visual job, then incorporates its findings and exercises. The same completed review
appears in **Get mechanics drills**, round reviews, the overall review and exports.
Each finding opens its actual replay frames with head boxes and reticle overlays.

This needs Windows, CS2, CS Demo Manager with a working database/recording setup,
its FFmpeg installation and the configured OpenAI API key. Close CS2 before starting;
the app launches offline playback and closes the recording instance afterward.
The original demo stays local; sampled images go to the configured OpenAI model.
Image API charges apply. `OPENAI_VISION_MODEL` and `OPENAI_VISION_EFFORT` optionally
override the analyst model and medium reasoning effort. `CS2_VISUAL_WORKERS` controls
concurrent windows (1–3). Custom recorder paths use `CS2_CSDM_EXECUTABLE` and
`CS2_FFMPEG_EXECUTABLE`. See [CSDM recording setup](https://cs-demo-manager.com/docs/guides/video).

The renderer covers every live firearm burst opening and firearm damage/death
window for the selected player. It focuses that Steam ID with x-ray disabled,
records at 16 fps, checks frame sequence continuity, and samples at 8 fps. Two
separate image requests locate visible enemy models, heads and the actual reticle;
deterministic code measures separation in head dimensions. A repeated pre-shot
offset outside firing/recoil can select head-height or pre-aim practice, a supported correction reversal
selects precision practice, and simultaneous visible enemies select cover practice.
The readers are not statistically independent judges, and their agreement is not
proof of detection accuracy; the annotated images remain inspectable.

Camera/identity disagreements, x-ray, unclear heads, flash/smoke obstruction,
ambiguous target priority, weapon switching/drawing, knives/utility, reloads, empty guns,
and firing/recoil intervals cannot become negative gun-placement diagnoses.
Frames without enough evidence remain unassessable while the situation-based
practice plan remains available. These are sampled rendered-view assessments,
not original-client perception, reaction-time scores, all-round visibility coverage,
hitbox reconstruction or proof of why a shot missed. Legacy demos may differ from
the original client view. No invisible opponent positions are sent to image readers.
Native game-time and next-attack-time fields, weapon identity, ammunition, reload,
bolt and life state are extracted at every tick in each frame's timing bracket.
This catches draw lockouts that a reload flag alone misses; missing readiness data
excludes aim grading without hiding the reviewed visible-threat counts.

```powershell
.venv/Scripts/python.exe -m cs2story.cli visual-review match.dem --player PLAYER --out output/visual-review.json
.venv/Scripts/python.exe -m cs2story.cli narrate match.dem --player PLAYER --visual-review --llm-feedback --feedback
```

The standalone visual CLI supports `--rounds 1 3` for a scoped review. Partial scope
never masquerades as a completed match review. Original uploads are retained in
`output/local-inputs`; image receipts, image readings and reviews are in
`output/visual-analysis`, bound to the demo hash, normalized match and player.
Interrupted jobs retain completed windows for retry. Complete matching reviews are
reused without new model calls. See `tests/test_visual.py` and `VISUAL_VALIDATION.md`.

### Ready utility pictures in Key moments

The review toolbar keeps Key moments, Utility, Mechanics, Round story and Match
recap accessible while reading. Key moments has a round jump list and direct
controls for good/bad comparisons, replay frames, available alternatives and
setup photos. The selected moment and panel survive gallery refreshes; saved
sessions reopen Key moments when that was the last reading view. Round utility
advice appears directly beneath the takeaways instead of inside supporting details.

Key moments automatically prepares and caches good/bad utility practice pictures
for the selected player and match. Cards show the recorded observation and how to
apply the example. Other grenade options are pictured only when the same sequence
records that grenade held before contact. These are schematic teaching diagrams,
not reconstructed map geometry or proof that a replacement would win the fight.
Matched photographic practice references are shown expanded.

When an adjustment, late throw or comparison needs replay evidence, generating a
player story or opening Key moments queues the shortlisted utility screenshots in local CS2, reusing saved
captures. The original demo and CS Demo Manager recording tools are required;
close CS2 before preparation. Pictures appear automatically when the batch finishes.
This capture does not call a paid image model. Missing tools or a capture failure
leave the practice pictures usable, with the reason shown and manual capture still
available. Diagrams are stored in `output/utility-examples`, keyed by match, player,
moment and coaching content.

### Movement at shot

Load a demo, select one player, and choose **Check movement at shot** for a local
report without model charges. The same measurements feed round/overall coaching
and the independent reviewer. The reader exposes source records, speed before/at/
after shots, excluded cases and exact demo review ticks. Re-parse older normalized
files from their demo for dense windows; sparse input is never interpolated.

```bash
.venv/bin/python -m cs2story.cli movement match.dem --player PLAYER --out output/movement.json
```

The parser retains every available recorded tick for the shooter from 300 ms before
to 200 ms after live firearm shots, separately from narrative samples. Overlapping
windows merge. Fire events have integer demo ticks, not subtick trigger instants.

Supported rifles: AK-47, M4A4, M4A1-S, FAMAS, Galil AR, AUG and SG 553. The versioned
[weapon profile](cs2story/knowledge/movement_weapons.json) preserves extracted CS2
speeds, scoped speeds, source commit and checksum. It uses Leetify's documented
34%-of-weapon-speed reference criterion with a 2 u/s deadband. This is a reference
screen, not a verified per-build accuracy simulator or Leetify's visibility-filtered
counter-strafing statistic. Other weapons, gaps, crouching/transitions, recent
airborne state, vertical motion, ladders/nonwalking modes, missing state, reloads
and scope changes remain unresolved.
Below reference does not mean accurate.

Recurrence counts burst openings separated by more than 0.5 seconds, not spray
bullets. A practice candidate needs three above-reference openings, five eligible
openings with nearby enemy damage/death context, and two rounds for the same weapon.
These are editorial minima, not statistical confidence. Damage is a combat-context
proxy: missed duels without damage stay in the full shot list and overall denominator,
but the narrower practice subset may miss patterns. Supported candidates specify
the weapon, a 30-repetition standing strafe-stop drill and a 27/30 practice target,
conditional on reviewing intentional moving fire. Key inputs and causes of misses
or losses are never diagnosed.

See [MOVEMENT_VALIDATION.md](MOVEMENT_VALIDATION.md) for real-demo measurements,
playback checks and remaining limits.

Lives begin with active play and end at death, disconnect or the round result; survival still gets a passage. After-death contributions and post-round events keep explicit labels and separate paragraphs. Warmup and match-end cleanup are excluded. Damage is capped health removed. Canonical events, facts and evidence references remain intact in JSON.

Exact opening inventory, cash, equipment value, armor and kits are retained when available. Missing fields stay unknown. Equipment value is not spend or proof of a buy classification. Recorded bomb event intervals are not configured countdown values. Sparse positions do not prove routes, visibility, communication or map control.

The analyst receives sourced conditional review criteria from [TACTICAL_CONTEXT.md](TACTICAL_CONTEXT.md). Current strategic coverage is partial: Nuke/Mirage and standard 5v5 bomb modes. Other official, retired and custom identifiers remain explicitly uncovered; they do not inherit guessed map advice. Detailed aim, utility effectiveness and support opportunities still require richer extraction and playback annotation.

## Test and reproduce

```bash
.venv/bin/python -m pytest -q
.venv/bin/python scripts/download_hltv_fixture.py
CS2_GENERATION_WORKERS=3 .venv/bin/python scripts/evaluate_models.py \
  data/katowice-nuke-vivid.json \
  --context examples/contexts/katowice-2025-nuke.json --player ZywOo \
  --models gpt-6.1-sol --analyst-model gpt-6.1-sol --review-model gpt-6.1-sol \
  --writer-effort medium --review-effort medium --full --out output/vivid-evaluation
```

The evaluation is paid. It preserves generated drafts, rejections, usage and checkpoints. `--writer-checkpoint PATH` resumes analysis from an already generated narrative; it never substitutes local prose. `--feedback-only` is an analyst diagnostic run whose narrative is explicitly local.

Read [DESIGN.md](DESIGN.md), [TEST_RESULTS.md](TEST_RESULTS.md) and [REBUILD.md](REBUILD.md). Older evaluation artifacts document previous designs and are not the current reader output. The parser remains pinned to `demoparser2==0.42.0`.

Photo comparison follow-up (2026-10-15): utility reviews now start with the selected player's actual replay aim frame beside a photographed professional tutorial. Use **Capture my setup and aim** for an uncaptured release; this needs the original matching `.dem`, local CS Demo Manager/FFmpeg and a compatible CS2 replay build. Setup and landing views expand beneath the photographs; timing/source records are collapsed. The first populated pro-photo comparison is Mirage Window smoke from T Spawn, sourced and credited to nades.ai. Same-area matching does not prove identical coverage. The earlier 54-recipe learning library remains separate. See `UTILITY_VALIDATION.md` for the recorded validation and remaining coverage.

New responses enforce per-bullet and total word limits before factual review. Overlong
drafts are revised, never cut off. Takeaways appear before expandable drills, utility
and supporting analysis; full details and evidence remain available and exported.
Saved reviews retain their original wording; generate a new review for shorter text.


## Key moments with replay images

Choose a player and open **Key moments · images** for up to six coaching moments.
Each card offers a sampled replay sequence with previous/next controls and a frame
slider. Cyan marks observed head positions; amber arrows illustrate a suggested
crosshair adjustment only where the image assessment supports one. Duel isolation
cards show visible threats without inventing a safe movement route. Utility cards
keep your replay separate from source tutorial photos and instructions.

Saved captures are reused. Missing combat images can be captured and reviewed one
round at a time; utility capture records setup, aim, around release and just after
release. This uses the original demo and local CS2 renderer. Combat image review
uses the configured model API. New player narratives include the selected moment
cards beside their rounds. Existing reviews can add them through the Key moments
button without regenerating their prose. Saved image links need their local capture
files; the JSON/text exports are references, not embedded image archives.


### Utility review recovery and alternatives

Saved demo sessions are retained locally in `output/match-sessions`, so utility and key-moment analysis survive server restarts and in-memory eviction. Older browser reviews automatically recover their original demo from `output/local-inputs` using the report's SHA-256 fingerprint; a missing original still requires reloading the demo. Recovery does not regenerate the written story or call a model.

Review util shows the recorded choice beside a proposed adjustment, its benefit, and a practice/check drill even before replay photos are captured. It prioritizes recorded friendly exposure, preserves useful damage/support and opening timing, and only marks a throw as a candidate for earlier timing when that release was actually after contact. Matching photographed setups and other map/side/grenade learning options retain their source and matching limitations. Empty throw lists still show held-utility opportunities. Key moments link directly to the selected throw's full comparison.

The catalog does not establish current-meta adoption or success rankings. The UI reports that limitation explicitly rather than treating an older source, missing damage, or an unmatched lineup as proof a throw is obsolete.
