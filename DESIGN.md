# System design and evaluation

Current presentation design: [REBUILD.md](REBUILD.md) supersedes the earlier event-polishing and replacement-prose workflow below. The model receives a reader dossier and whole-passage review; generation failure is explicit and never publishes local prose in its place. The older sections remain design history and extraction detail.

The analyst now receives separate, scoped reference criteria rather than relying entirely on model recollection. [TACTICAL_CONTEXT.md](TACTICAL_CONTEXT.md) describes provenance, coverage gates and the extraction needed before assigning tactical grades.

The current ranked insight implementation and remaining state gaps are described in [INSIGHTS_ARCHITECTURE.md](INSIGHTS_ARCHITECTURE.md). `insights.py` publishes its editorial weights and retains all candidates while bounding writer/analyst inputs. Exact opening equipment/economy snapshots and recorded objective intervals are now supported; absent fields in legacy artifacts remain unknown.

The system should turn observable match actions into readable scenes, with a checkable connection between every description and the demo. Treat narrative quality and factual correctness as separate questions: fluent prose is not evidence of an accurate account.

## Pipeline

```mermaid
flowchart LR
    A[Extracted CS2 demo] --> B[Versioned parser]
    B --> C[Players, rounds, events, sampled state]
    C --> D[Stable rosters and life passages]
    D --> E[Observable narrative facts]
    E --> F[Local factual writer]
    E --> G[Optional cinematic model writer]
    F --> H[Overview and round scenes]
    G --> H
    H --> I[Text export and evidence review]
```

The prototype implements this pipeline in `parser.py`, `models.py`, `story.py`, and `writer.py`. The browser and CLI share the same story engine. Parsing and narration are separate so one demo can support many selections without repeated decoding.

The demo's game time determines tick rate where possible. Timestamps are relative to freeze-end and have demo tick precision; the system does not pretend to reconstruct CS2 subtick ordering. Match-completion markers distinguish a recorded portion from an observed match end. Round-result counts are described as recorded results, not a verified final series score.

## Evidence and prose

The normalized schema contains player IDs and roster identity, round intervals and result, events with actors and victims, and sampled position, place, health, weapon, and side. Evidence IDs remain stable within the parsed artifact.

Each narrative fact has its own ID, source IDs, time, phase, and text. A movement fact references a sample; a kill references a death event; a survival statement references the round metadata and the exact end sample. Raw grenade coordinates are retained, but a thrower's location is never reused as the grenade's impact location.

The current writer describes position observations, weapon in hand, grenade throws and effects, hits, kills, assists, flashes, reloads, plants, defuse attempts and completions, survival, and disconnects. Standard and compact modes select fewer minor beats; full mode retains all supported event descriptions and sampled place transitions. Repeated shots without combat are summarized. This is not a literal transcription of every tick or input.

A model should receive the fact layer, not millions of raw ticks. It should polish language while preserving actors, actions, quantities, chronology, and uncertainty. Canonical fact IDs and source citations remain unchanged. Generated sentences cite supporting fact IDs, while structural checks require key facts to be covered and reject invented references, unsupported numeric claims, phase mixing and some ordering or position-inference errors. A separate model pass reviews claims against their cited facts. This review is fallible; a reversed actor/victim relationship or another semantic error could still pass, so manual review remains necessary.

For a production writer, add an independent sentence-to-evidence verification pass that extracts claimed actors, targets, actions, weapons, locations, and quantities. Unsupported sentences should fall back to the original factual beat. Preserve the original prose and any rejected candidate for evaluation.

## Passage boundaries and tricky cases

| Case | Required behavior |
|---|---|
| Player dies in live play | Close the active passage at the death event. |
| Player survives | Close at the round result and explicitly state survival when the end sample confirms it. |
| Player survives the result but dies afterward | Preserve both facts; label the later death as post-round. |
| Grenade damage or a kill arrives after its owner dies | Preserve credit in an after-death beat, without describing fresh actions by the dead player. |
| Team switches sides | Keep roster identity; update the side in the next passage. |
| Surrender during freeze time | Report the result and missing live start; do not invent active passages. |
| Demo ends mid-round | Mark the passage and result as incomplete. |
| Duplicate names | Select by stable player ID. |
| Friendly fire or self-kill | Describe the event; do not add an enemy elimination. |
| Overkill | Count health removed, capped against the victim's prior health. |
| Smoke detonates away from its owner | Do not use the owner's current place as the smoke location. |
| Missing locations or end state | Describe only available action and retain uncertainty. |

The current roster method follows overlap across rounds and uses clan labels when available. Team changes are surfaced as warnings and selection uses the original roster. Substitutes usually inherit identity from known players on their side; a completely new lineup can remain ambiguous. Production ingestion should allow roster correction without changing original evidence.

## Match overview

The overview is generated from observed events: eliminations, deaths, assists, health damage, headshots, plants, defuses, survival counts, and the highest-elimination live passage. Team mode includes each selected player's overview and passages. Match data cannot by itself justify claims like “he lost confidence,” “she anticipated the rotation,” or “they coordinated over voice.”

The next useful additions are a team-wide round opening describing observed bomb state and remaining players, explicitly defined trade windows, and clutch situations calculated from observed alive-state changes. Any rule should be visible in the evidence layer: for example, a “trade within five seconds” is a defined statistic, not proof of tactical intent. A richer team arc should be written from those verified facts.

## Evaluation plan

The automated suite covers boundaries, survival, after-death utility, post-round deaths, roster swaps, overkill, friendly fire, partial recordings, source references, invalid uploads, and structural model validation. It also exercises a pinned real demo through the parser.

To establish quality for HLTV matches, assemble a manually reviewed evaluation set: full regulation, halftime swaps, overtime, close and one-sided maps, clutches, double kills on one tick, delayed grenade kills, incomplete recordings, and different recent game builds. Use at least three maps from each relevant format and record exact demo hashes and parser versions. Do not assume a matchmaking fixture proves professional-demo compatibility.

Choose 30–50 representative player lives across that set. Review them in the game or a trusted viewer and record a reference timeline with players, events, weapon, location, and result. Have reviewers score both the local baseline and a model-polished version without seeing which produced each one.

| Dimension | Measure and initial acceptance target |
|---|---|
| Event extraction | Exact actor/victim, weapon, objective, and result match against reviewed event records. |
| Segmentation | Every reviewed life closes at the correct boundary; no live action after its death. |
| Grounding | Every factual sentence has supporting evidence; zero invented kills, deaths, objectives, or winners. |
| Coverage | All selected-player kills, deaths, completed objectives, and round results appear in full mode. |
| Chronology | No reversed or unsupported ordering; ties at one tick stay explicitly approximate. |
| Style | Human ratings for vividness, clarity, rhythm, and repetitive phrasing, aiming for at least 4/5. |
| Usefulness | A reader can describe the player's round correctly after reading it. |
| Runtime | Record parse time, peak memory, prose time, and optional model token cost separately. |

Report accuracy and unsupported-claim rate with their reviewed sample counts. Passing ID checks is not a grounding score. Retain error categories to decide whether to improve parsing, segmentation, beat selection, or prose.

## Product path

First test an extracted professional demo end to end and review the output against playback. Then improve paragraph rhythm and team-level context using that evaluation set. For hosting, move parsing to a bounded job queue with isolated workers, object storage, content-hash caching, progress reporting, and per-user access. Add safe archive extraction only when required, with file-count, size, and path limits. Treat a series as an ordered collection of map artifacts and add a separate series overview.

A source URL importer should distinguish a match page from a demo download and respect the site's normal access requirements. Manual upload remains the reliable fallback. Current ingestion performs no scraping and no automatic archive extraction.

## Context and feedback increment (2026-10-01)

`context.py` builds recording-derived geography and round framing. `m:context` identifies map metadata and the observed place inventory, while `rules:bomb` explicitly identifies general objective rules rather than pretending they are demo events. Game type is optional metadata or an inference from live bomb events. No map-prefix heuristic establishes format. Round context facts cite roster-side metadata, sampled opening positions, bomb events and results.

`feedback.py` provides descriptive player and stable-roster team performance observations per live round and overall. Contributions are separated by live play, after-death credit and post-round action before aggregation. Review prompts are labeled coaching questions requiring playback. These are a foundation for coaching, not an evaluation of decision quality.

The OpenAI adapter receives this context alongside fact IDs, and covers overview, round context and life beats. It preserves mandatory phase labels as well as IDs, explicit numbers and observation qualifiers; conservative verb checks reject some movement/spawning claims inferred from pure position samples. These heuristics do not constitute semantic verification. Failed section validation retains local text and saves the candidate and rejection reason in `writer_review`; accepted prose still requires semantic review. Draft-request transport failures remain errors; a failed review prevents accepting the affected section. The project loads `.env` without overriding process variables, and uses verified TLS with a CA bundle (or `SSL_CERT_FILE`).

The next development step is event-derived team state: alive-player changes, explicitly defined trade windows, pre/post-plant states, economy and equipment where available. Those should supply verified consequences to a separate cinematic synthesis and coaching layer. Review a professional demo against playback before assigning ratings or claiming tactical quality.

## Readability correction — narrative synthesis

The per-fact rewrite adapter produced an event log with slightly different verbs. The current model writer instead creates separate overview, round-context and life passages. Canonical facts are unchanged. Each prose sentence cites one or more fact IDs and resolves their evidence; mandatory core facts must be covered. Routine timestamps and optional minor beats can be omitted. After-death and post-round prose uses explicit labels and separate paragraphs.

Structural validation checks citations, phase separation, required coverage, chronology and retained numerical claims. A separate model request reviews each sentence using only its cited facts, with sample-backed facts explicitly identified. Rejected sections get at most two revision attempts, then retain local prose; drafts and review verdicts remain available for inspection. This reviewer is fallible and uses the same configured model: it is an additional filter, not independent evidence or a semantic accuracy guarantee. Performance reviews move to an optional export appendix so they do not interrupt scenes.

### Match progression and model analysis

`analysis.py` derives roster scores from round winners and records the side mapping independently. It supplies starting sides, score at a side change and recorded win streaks to the overview, plus opening eliminations, explicit response windows, multi-elimination passages and objective outcomes to feedback. External broadcast context has separate `m:broadcast` provenance. Sidecar loading checks map, roster and score; it never changes stable roster identity or supplies tactical observations.

`coach.py` uses a dedicated analyst prompt and structured output. Observations describe recorded contributions; interpretation explains bounded consequences; review questions propose conditional playback checks. The canonical metrics and evidence remain immutable. Sentence references resolve through analyst fact IDs to raw event/round evidence. Numeric/reference validation and an advisory semantic review gate acceptance. Failed sections retain local feedback with rejection records. This does not constitute a tactical grading system or prove a counterfactual decision would succeed.

Writer, analyst and reviewer have separate model/effort settings. The current starting profile uses low effort for prose/review and medium for analysis. Requests capture usage and latency, with bounded output tokens. `scripts/evaluate_models.py` compares unedited outputs on a real professional recording and preserves failures; one map and one self-reviewing candidate per profile are insufficient to establish a general grounding rate or optimal model.

The professional fixture exposed synthesized round boundaries absent from `list_game_events()`. Parsing now requests supported `round_start`/`round_end` boundaries explicitly, normalizes numeric and string winner/reason codes, and uses the live-start round counter to avoid the incremented result counter. Regression coverage includes both formats and the complete Nuke fixture.


## Compressed whole-match explanation

`match_review.py` is independent of selected-player narration and coaching. It builds a whole-map packet from both rosters: chronological round outcomes and objective events, opening groups including simultaneous ties, five-second response pairs (sequence counts, not coordination), exact opening equipment values, exact end survivors when available, and whole-map/per-side player output. Only live-round events contribute; credited output after actor death is explicitly flagged. Final winner claims require a complete contiguous recorded map with a unique leader.

The model synthesizes one compressed argument about the winner and loser, using scoped `tactical_reference` criteria as conditional strategy background. Mechanisms such as elimination and bomb completion can explain the outcome; locations and metrics alone cannot diagnose communication, coverage, aim, buys, intent or luck. Structural validation requires source IDs, contrasting rounds and individual performance from both rosters. The independent semantic reviewer checks the full explanation, causal calibration and style; failed bounded revisions return an error with diagnostics and never publish prose substitutions. The browser and CLI use the same generator. Saved review artifacts are separate from the detailed narrative.


## Whole-match coherence correction — 2026-10-02

The first compressed review passed factual checks but read as a montage: short beats, mandatory examples, player totals and a chance aside competed for 400–650 words. The review writer now plans one explanatory argument and composes the complete prose before dividing it into citation entries. Paragraphs develop or qualify the preceding point, player contributions appear where they affect the objective, and examples have an explicit explanatory connection. The caster voice remains conversational, with fragments used sparingly.

Guidance is usually 650–900 words, with a 1,100-word structural ceiling and no minimum quota. This ceiling applies only to match reviews. Independent review now assesses the assembled argument and transitions as well as factual grounding; it can reject a disconnected montage even when its individual claims are supported. This is still a fallible model judgment, and automated tests do not measure human readability. No fallback text is published.


## Match-first article pipeline — 2026-10-02

The previous one-call prompt asked the model to compose before citing, but composition and citations still shared a generation contract. It also mixed standalone review with selected-player controls and depended on loading that player's report. The new pipeline is implemented in `review_article.py`: a match-level dossier and analytical brief, a complete article whose schema contains only paragraphs, a citation-only annotation whose schema cannot alter text, factual audit and a separate unfamiliar-reader comprehension/flow audit. Rejections retain the brief, complete drafts, annotations and reasons; a failed stage publishes no prose. The brief uses a hierarchy of supported explanations and competing accounts rather than a paragraph outline or an itinerary of rounds.

The enriched parser retains grenade throws, bomb custody and native combat flags. Review evidence additionally includes support credit with after-death classification, direct utility and friendly damage, opening resources, first-casualty locations, exact plant-tick states and objective timing. These measurements support comparison; they do not establish visibility, coordination, utility coverage, aim quality or tactical intent. Strategy references remain separate, scoped background.

The saved whole-match review has its own `/api/examples/current-review` endpoint, independent of the detailed player report. The reader introduces the match and both rosters, displays the unchanged complete article, hides irrelevant single-player controls and moves to the beginning when switching views. Contract version and source-signature guards prevent serving an older composition as the new example. The original player story remains a separate view.

Development publication additionally requires the primary agent's full-article reading and, at the user's request, a separate subagent critique. That critique can reject an article which passed model audits. This is an explicit development gate, not a claim of validated human readability for arbitrary future demos.

The match review now concludes with three lists of exactly three concise bullets: win reasons, loss reasons and losing-team improvement priorities. A separate closing stage receives the complete accepted article and match facts, preserves its prose, validates source references and audits all nine bullets before returning a complete review. Unsupported closings fail transactionally without fallback. Bullet evidence remains available in the reader and JSON; Markdown exports include all three lists. An unresolved result uses neutral headings rather than fabricated winner/loser labels.
