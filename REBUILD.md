# Reassessment: start with the reading experience

The previous implementation passed evidence tests while failing its product purpose. Its input and review contract encouraged cautious event paraphrases and labelled stat summaries. Adding more facts and stronger models did not change that underlying contract. Local replacement prose concealed incomplete generation and made the reader experience unpredictable.

The parser and immutable evidence store remain useful. The presentation and review layers have been replaced. A complete parser rewrite would not solve these particular failures; richer opportunity extraction remains a separate requirement for tactical grading.

## Current flow

1. Normalize the demo and reconstruct stable rosters, round state and contributions.
2. Build a reader dossier: subject, sourced stakes, named teams, chronological scoreboard, side assignments and round/overall contributions.
3. Select decisive life actions before generation; keep the full source timeline for inspection. Inventory and sampled position catalogues are not mandatory story beats.
4. Give the writer a clear audience, section purpose, rhythm/length guidance and a short illustrative example. Give the analyst a separate, natural coaching contract.
5. Review each full passage against the same shared dossier and selected evidence. Check factual meaning and reader usefulness separately. Preserve evidence and phase constraints locally.
6. Revise concrete errors within a bounded attempt count. Publish the requested report only when generation succeeds. Persist diagnostics on failure; never insert local prose.

`presentation.py` owns the dossier and current instructions. Generation sections have `contract_version: 2`. The old sentence validator remains for legacy regression tests, but its broad movement-word and number-word rejection rules no longer control the current writer/analyst. Those rules falsely rejected conditional playback questions, ordinary arithmetic and continuity. The new reviewer still checks chronology, quantities, actors, objective state and claims of actual movement or tactical opportunity.

## Specific findings

The first replacement pilot produced much more coherent life passages, including the round-eight clock loss, but its round introductions duplicated the full overview. A 35-word framing limit now prevents that failure. Quiet lives can remain brief; dramatic length is not required.

The pilot also exposed a stale prompt conflict: the reviewer required labelled interpretations after the analyst had been instructed to stop using those labels. The current contract removes that legacy instruction. Unlabelled ordinary interpretation is permitted; invented tactical grades remain unacceptable.

The full-map writer retained real review corrections: it removed an unsupported attribution of a team kill to the period after the player's death, an unsupported opening-exchange claim and an invented intent clause. These are useful rejections. The goal is informed generation and accurate corrections, not disabling factual checks or requiring an artificial zero-rejection count.

## Success criteria

Judge the output as a CS2 viewer who did not see the match and as the selected player/team seeking useful feedback:

- The overview establishes the match stakes and explains the score arc rather than listing metrics.
- A life identifies the important exchange and its consequence; quiet lives do not become padded logs.
- Round framing is short and does not repeat the overview or life.
- Feedback explains what the contribution achieved and gives a specific, evidence-informed review priority without manufacturing a tactical mistake.
- Unsupported circumstances are expressed naturally as conditions, not repeated audit disclaimers.
- Evidence is available on demand, team identity survives side changes, and deferred action is explicitly labelled.
- Failed generation cannot appear as successful local replacement prose.

Review acceptance and unit-test counts do not establish these qualities. The professional example must be read directly, and human playback annotation remains necessary. The current full-map evaluation uses Sol for writer, analyst and reviewer at medium reasoning; this is a quality-first test configuration, not proof of model superiority. Independent groups can run concurrently, retaining their request logs and deterministic output order.

The approach follows official guidance on clear context/instruction boundaries and task-specific evaluation: [prompt engineering](https://developers.openai.com/api/docs/guides/prompt-engineering), [evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices). These sources support the workflow, not claims about CS2 expertise or this implementation's accuracy.

## Remaining architecture work

Visibility, aim attribution, utility effects and support opportunities still need better extraction. Map revision and objective/mode-specific profiles must expand beyond the initial references. The current model cannot supply missing observations by knowing CS2. A broader real-demo corpus and human annotations are needed to distinguish supported impact assessments from plausible advice. This redesign addresses presentation and review first without claiming those measurement gaps are solved.


## Continuous match story

The reader now opens with game/objective, match format and stakes, map, named teams and both complete rosters before the selected perspective. An opening section receives pre-match setting facts without this map's final score. Each round has selected life passages followed by a model-written team contest ending. It receives live team events with actor/target roster identities, the named scoreboard and objective facts; deferred actor credit stays in explicitly labelled life paragraphs. All rounds render in chronological order without a scene selector. A distinct conclusion closes the result, selected contribution and series significance after the final round. Evidence and coaching remain expandable.

The same opening, rosters, team passages and conclusion appear in Markdown exports. The saved real-demo example was upgraded with 20 new reviewed sections while retaining its reviewed life passages and feedback; it was not regenerated from local prose. New full generations request these sections together with the existing writer sections. A scoped section upgrade uses the same generation, citation validation, semantic review and bounded repair path.


## Player observation trace and extraction

The earlier life contract selected mostly eliminations/endings and imposed an 85-word target. That produced outcome recaps even with a stronger writer. The current contract follows setup, contact, exchange and life ending in 2–4 short paragraphs. Player/team action opens the round; the wider team result closes it. Relative timing, a heavy hit, a reload or a health checkpoint can pace the scene without turning every bullet into a stat line. Exact timestamps remain in evidence; narration uses supported waits and transitions, never fractional-second clock narration.

Extraction now defaults to 0.25-second state and adds event anchors. The parser queries two preceding ticks as support for native velocity and exports the requested snapshots only. Captured state includes pitch/yaw, velocity, duck amount, walking/scoped/airborne flags, weapon ammunition, reload and weapon-inspection state. These are supported by the [upstream parser's documented fields](https://github.com/LaihoE/demoparser/blob/main/README.md) and tested against installed demoparser2 0.42.0. The published extractor records its cadence, fields and limits. Old normalized inputs remain valid with missing state explicitly unknown.

`player_trace.py` produces bounded camera-state facts and combat exchanges directly from normalized evidence, before the older detail filter removes minor events. It retains the fatal damage record alongside the death, incoming damage, the target's separate location, and smoke/penetration flags. Selected snapshots show actual state at that tick; they do not establish the route between named locations, a visibility ray, an animation, audible footsteps or intent. An inspection input and an active inspection state remain separate observations. No positive inspection state was captured in the current professional extraction, so a knife-flick animation cannot be supplied as a fact.

The pistol pilot exposed two review problems: a smoke-kill flag existed in canonical extraction but was absent from the player packet, and the reviewer treated a useful large hit as unwanted accounting. The packet now carries those shot details and shared team context; the review distinguishes a passage dominated by numeric accounting from a selected damage/health detail. A provider timeout also interrupted a completed revision; the request timeout is configurable and defaults to 180 seconds. Actual post-round events remain distinct from score/result recaps, which must not be relabelled as post-round action.


### User-directed caster voice

The earlier writer rules still separated the selected player from the team's round and imposed a two-damage-number cap. That conflicted with the requested observational caster narrative. The revised prompt reads the path, then exchanges, then team observations before composing one player-centered round. Teammate kills, plants and casualties now appear inside that passage when they explain the situation; the team section is a short coda. Busy rounds have room for up to seven paragraphs and 420 words, with short sentence clusters rather than long mechanically connected sentences.

The user reference sets a conversational, occasionally profane voice with fragments and grounded asides. Exact elapsed times stay in evidence; supported verbal intervals remain useful. Headshot/smoke flags, actor-versus-target locations, remaining ammunition and event-phase boundaries still constrain the writing. The reference was corrected before inclusion in the prompt: sh1ro dies on B to shots from Ramp, and the B reload starts with seven rounds, not an empty Glock. Knife boredom, quiet movement and unobserved sitting are not treated as match evidence.

Two live round-one pilots preceded the full rewrite. The first showed the desired voice but excessive arithmetic and incidental assist credit. A second tightened the editorial guidance, then passed semantic review. This is a qualitative comparison against the user's reference, not proof of literary quality from an automated score. The full rewrite retains the opening, conclusion and coaching.
