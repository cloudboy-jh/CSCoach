# Rebuilding the insight layer

The parser and evidence store are useful foundations. The insight architecture should be rebuilt around recorded round state before further prompt tuning. Event-to-template-to-LLM is sufficient for a recap, but it gives a coach neither an opportunity model nor the context needed to judge a decision. Better language models cannot reconstruct facts that were discarded or never collected.

## What the professional test exposed

Vitality–Spirit on Nuke, IEM Katowice 2025, parses to the HLTV result: 13–5, 8–4 before the side swap, ZywOo 26–6, 127.0 ADR. The newer demo also exposed missing synthesized round boundaries, string result codes and incremented round counters. These parser issues are fixed and covered by regression tests.

The first model comparison used identical evidence for the complete-map overview and overall player/team feedback, with rounds 1, 13 and 18 as scene tests. It showed that readability, factuality, citation completeness and review sensitivity are different problems. Model self-review acceptance is not a grounding score. Some rejections were correct; others rejected ordinary arithmetic or grammatical paraphrases. A fluently phrased but generic question is also a poor coaching result, even when every citation passes.

Two attribution issues illustrate the need for typed semantics: a bomb-explosion actor's place is not the bomb's location, and a `player_hurt` M4-family weapon code need not distinguish M4A4 from M4A1-S. The current renderer avoids those unsupported details.

## Proposed flow

```mermaid
flowchart LR
  D[Demo and sourced match metadata] --> E[Versioned normalized events and samples]
  E --> S[Event-sourced round state]
  S --> F[Deterministic features and consequences]
  F --> I[Evidence-linked insight candidates]
  I --> A[Analyst: bounded interpretations and hypotheses]
  A --> W[Writer: scene and match arc]
  F --> V[Validation and evaluation]
  A --> V
  W --> V
  V --> R[Reader with evidence and uncertainty]
```

1. **Normalize without losing semantics.** Keep raw codes, tick precision, roster identity, event phase and provenance. Distinguish actor location, victim location, projectile position and objective position. Store parser/schema version and source checksum.
2. **Reconstruct state.** Track living players, health, weapons/equipment, money, bomb carrier/site/timer, elapsed time, sides and score. Collect exact event-adjacent state when available. Sampled positions require explicit time resolution; they cannot establish continuous movement or exact visibility. Keep unknown fields unknown.
3. **Compute features in code.** Derive opening advantages, response windows, untraded deaths under an explicit time definition, player-count transitions, objective outcomes, side splits and equipment-adjusted comparisons. Define each metric and retain the events/state supporting it. A five-second response is not proof of a planned trade; an opening followed by a win is not a causal estimate.
4. **Build insight candidates.** Each has `observation`, `consequence`, `supporting_event_ids`, `coverage`, and `missing_context`. An opportunity to change an action requires a separate state/visibility hypothesis. Rank moments by verified consequence, not kill count alone.
5. **Separate analyst from storyteller.** The analyst explains bounded meaning and conditional playback checks. The writer selects a match arc and turns verified observations/consequences into readable scenes. Neither stage should invent tactical claims to fill gaps. Keep story and coaching outputs distinct.
6. **Evaluate each layer.** Cross-check parsed score/statistics with HLTV; test state invariants; annotate representative rounds against playback; evaluate individual claim entailment separately from prose quality and coaching usefulness. Include lost rounds with high kills, saves, eco mismatches, retakes, side swaps, after-death utility and post-round action. Use a fixed external rubric/judge across model candidates; self-review is only an extra guard.

## First implemented slice

`round_state.py` now reconstructs alive counts and bomb-state transitions from an exact live-start sample plus live events. Counts remain unknown if any participant lacks the opening sample or a respawn is observed. State stops at the recorded round result; post-round events remain in their separate evidence/feedback phase. Consequence facts enter the analyst packet without changing canonical metrics.

The final professional round provides a concrete example. apEX first kills donk. ZywOo's subsequent kills reduce Spirit's recorded living players from 4 to 3, 3 to 2, and 2 to 1. sh1ro kills ropz, changing the live state from 5v1 to 4v1. ZywOo kills sh1ro at the round-result tick, leaving Spirit with no living players and completing Vitality's recorded win. Those consequences are reproducible facts; “excellent positioning” or “a better decision would have won” still require additional evidence.

This slice is deliberately narrower than a tactical coach. Its coverage label describes an observed no-respawn reconstruction, not proof that the recording captured every state change. Equipment, economy, bomb timers and visibility are the next substantial implementation work. They should precede tactical grades or prescriptive alternative plays.

## Implemented ranked layer

`insights.py` now constructs typed observation/consequence candidates from recorded state, outcome, opening resources and objective events. Each records subject, round, phase, salience, supporting fact IDs, raw evidence IDs, coverage, missing context and a conditional review question. A published weight table defines editorial importance; the recorded complete-map ending receives a small bonus. Deterministic selection caps each round at three candidates and the overall packet at eight, with diversity limits. Full candidates and analysis facts remain available in JSON.

The parser retains exact opening cash, equipment value, inventory, armor, helmet and kit state plus the raw round-time setting. Team valuation comparisons require every participant's exact opening sample and nonmissing values. Legacy artifacts do not acquire inferred economy. Observed bomb intervals come from the plant and subsequent recorded resolution or ending; they never become an assumed countdown. Model generation receives only the selected candidate facts, relevant score/side context and phase-separated aggregate metrics. The writer receives selected consequences as background to its unchanged life timeline. Local feedback also exposes selected factual observations.

Round 8 is an implemented adversarial example: ZywOo records two live eliminations, Vitality records four, a 2-against-1 advantage appears after 113.3 seconds, and Spirit wins at clock expiry. The round time setting is 115 seconds. Vitality's recorded opening valuation is $25,300 versus Spirit's $28,150; those numbers describe opening resources rather than purchase spend or tactical difficulty. A playback question can target when a plant opportunity existed, but the demo extraction does not establish that it did.

Remaining work includes event-adjacent inventory/health, purchase history and loss bonuses, bomb-carrier transitions, configured bomb countdown/defuse state, continuous geometry/visibility, an explicit opportunity model and human playback annotations. Current insights support factual explanations, not tactical grades or alternative-play prescriptions.

## Model selection

Use role-specific configurations and a frozen, versioned evaluation packet. Measure accepted factual claims, unsupported claims found by human annotation, citation omissions, readability, specificity of coaching questions, latency, retries and cost. A cheap model can be an effective prose renderer after insight extraction; a stronger reasoning model may be useful for analysis. Neither should choose the underlying tactical facts.

The initial comparison and final follow-up results are recorded in `TEST_RESULTS.md`. Model aliases and one-map results are provisional. Do not call any candidate “best” from JSON acceptance alone, or increase reasoning effort without measuring a benefit.
