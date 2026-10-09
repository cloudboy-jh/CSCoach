# CS2 Narrative

A local prototype for readable, cinematic and factual stories from a CS2 demo, with player and team performance review. The current reader uses model-generated passages. It does not substitute a local timeline when generation fails.

## Clone and set up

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

## Review why a match went this way

**Review the whole match** opens a separate compressed review of both teams, independent of the selected player and round story. It builds an analytical brief from the match setting, both complete rosters, resources, support and the full match arc. A separate writer composes one article; an annotation stage attaches evidence without a prose field, and factual and unfamiliar-reader audits run separately. The review loads independently of the selected-player report. Both rosters are introduced and player-only controls disappear in this view. The existing map/mode reference guides interpretation; missing visibility, communication, utility coverage and tactical intent remain unknown. Chance is considered through concrete volatile events without inventing luck probabilities.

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

Coaching is requested as three short, source-linked takeaways per subject: contribution, consequence or limitation, and a concrete review priority. Round takeaways appear below each round; overall takeaways summarize the whole recorded match. Existing reviewed entries display as bullets without truncation or rewriting, so older reports may have longer lists. The browser text export includes these lists. If coaching was not generated, the reader says so instead of substituting a diagnosis.

Coaching may cite measured durations to identify playback review windows; the factual reviewer checks their values and endpoints. Cinematic story prose keeps relative timing. Coaching retries retain earlier correction instructions for unresolved subjects.

If a section still fails, the request fails: no mixed model/local report is published. Rejected drafts and reasons are saved under `output/generation-failures/`. CLI output files are written only after the requested generation stages succeed. The browser clears the previous result when starting a new generation so stale output is not presented as the new result.

The independent model review is fallible. Successful review is not a human accuracy certificate or a readability score. See [REBUILD.md](REBUILD.md) for the reassessment, acceptance criteria and remaining work.

## Evidence and assessment scope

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
