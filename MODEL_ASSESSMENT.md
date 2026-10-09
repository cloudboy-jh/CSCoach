# Assessing narrative and coaching quality

Model choice is only one variable. The observed problems span extraction, input construction, prompt guidance, review behavior and presentation. A validated JSON response is not a successful story or a useful coaching report.

## Reader perspectives

Evaluate a story as a Counter-Strike viewer who understands the bomb objective but has not watched this match. They need the event, map and series stakes, a chronological match arc, the selected player's meaningful contribution, and readable scenes. They should not need to decode weapon codes or sort a list of timestamps. Cinematic quality comes from selection, pacing and observable consequences; invented emotions or tactical intent are not acceptable.

Evaluate feedback as the selected player reviewing their own performance, or a team analyst reviewing the stable roster across side swaps. They need a concrete observation, its consequence in that round, a supported overall pattern, and a specific playback question. A generic request to inspect positioning is weak. A list of kills is also weak. Tactical prescriptions require opportunity, economy, visibility and support evidence that this prototype does not yet reconstruct.

An experienced spectator and a player seeking actionable coaching have different needs. Score their outputs separately rather than combining them into a single acceptance percentage.

## Assessment dimensions

| Dimension | Inspect | Current evidence |
|---|---|---|
| Input correctness | Round boundaries, score, side identity, event meaning, missing state | Professional demo exposed parser bugs; fixed and cross-checked with HLTV. Alive/bomb-state consequences now computed in code. |
| Input relevance | Repetition, evidence volume, selected moments, context completeness | Overall analyst requests reached about 64k OpenAI input tokens. Removing verbose source references from generation facts cuts the overall sections' serialized size by 53.2%, with canonical evidence retained. |
| Prompt guidance | Audience, scene selection, chronology, required coverage, observation versus interpretation | Whole-passage synthesis beats per-fact rewriting, but mandatory coverage and conservative reviews still create log-like fallbacks. Specific scene and coaching rubrics are needed. |
| Model | Writing and insight quality on identical facts | GPT-5.4, GPT-6 Luna, GPT-6.1 Sol and Claude Sonnet 5.5 tested. No universal winner established. |
| Parameters | Effort, schema, length instructions, output budget | GPT writer/reviewer low effort; analyst medium. Sonnet initial trial uses provider defaults. These are different configurations, not equivalent reasoning levels. |
| Output limits | Completion status, thinking tokens, generated length, omitted coverage | Initial OpenAI trials completed; largest output was 3,516 of 10,000 tokens. No truncation observed. The 50–90-word life and 100–160-word overview instructions are a separate constraint. |
| Validation | Correct rejection versus false rejection; errors that pass | Numeric and movement checks can reject supported prose. A Luna overview incorrectly sequenced rounds 9–11 after halftime despite passing model review. |
| Reader outcome | Readability, significance, specificity, corrections needed | Some model passages flow well, but routine inventory details and cautious generic interpretations remain. Overall feedback frequently falls back. |

The 53.2% reduction measures JSON characters, not a token reduction or quality improvement. The compact-input follow-up uses the same frozen report, role models, effort settings, prompts and output limits as the full-input mixed-role run. Sampling variability and different retry paths mean this single comparison cannot establish causation.

The completed compact trial reduced overall analyst input to about 29k tokens and accepted 7/8 feedback sections versus 5/8 with full references, but accepted only 6/7 writer sections versus 7/7. Its final-round scene reads better, while one accepted feedback sentence incorrectly calls the complete recording partial. This motivated explicit scope guidance and a local contradiction check, not a declaration that the model or packet is now reliable. The final completeness prompt change is regression-tested but has not been live-evaluated.

## Reproducible controls

`scripts/evaluate_models.py` accepts `--packet` to reuse exact canonical inputs, `--packet-mode full|compact`, separate writer/analyst/review models, `--writer-effort`, `--analyst-effort`, `--review-effort` and `--max-output-tokens`. Fix the reviewer when comparing generators. Freeze prompts as well as facts. New request logs record role, model, returned model, effort, instruction hash, input bytes, output budget, completion status, usage and latency. Rejections and drafts remain available for manual inspection.

OpenAI effort variables are `OPENAI_{WRITER,ANALYST,REVIEW}_EFFORT`; Claude effort variables are `ANTHROPIC_{WRITER,ANALYST,REVIEW}_EFFORT`. Provider effort labels are behavioral settings, not comparable quantities of reasoning. Role output limits are `CS2_{WRITER,ANALYST,REVIEW}_MAX_OUTPUT_TOKENS`. Increasing a limit only helps when it is constraining the response; it does not add missing state or make a prompt more specific.

## Next controlled evaluations

1. Hold model/settings fixed and compare full versus compact factual packets, then ranked insight candidates versus exhaustive facts.
2. Hold input/model/settings fixed and compare present prompts with prompts centered on the two reader rubrics. Check a longer scene target separately from a higher API output ceiling.
3. Hold input/prompts/judge fixed and sweep analyst effort, then output limits. Record complete but shallow answers separately from truncation.
4. Compare model candidates on the strongest fixed configuration. Use several professional demos, annotated playback and multiple runs. Include losses, saves, economic disadvantages, utility after death and post-round events.

These are pending evaluation steps, not claims of completed experiments. Human playback annotation remains necessary before claiming tactical insight accuracy.

## Model recommendations supplied by the user

The supplied guide's task-specific evaluation and two-tier routing advice fits this project. GPT-6 Luna is a provisional inexpensive renderer; GPT-6.1 Sol is a provisional analyst/reviewer. Claude Sonnet 5.5 is now an implemented and tested cross-provider candidate, not an assumed upgrade. Its first trial did not eliminate fallbacks or generic feedback. Higher-tier models should be tested against identified failures after improving inputs and prompts, rather than used automatically to compensate for missing game state. Gemini and Grok have not been evaluated here.

Official provider references: [OpenAI model guidance](https://developers.openai.com/api/docs/guides/latest-model), [Claude structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), [Claude effort guidance](https://platform.claude.com/docs/en/build-with-claude/effort). Actual executions and artifacts are recorded in `TEST_RESULTS.md`.
