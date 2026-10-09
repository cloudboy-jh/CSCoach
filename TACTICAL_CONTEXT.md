# Tactical context and coverage

The analyst now receives a versioned reference packet in addition to demo facts. The packet is assembled from [reference.json](cs2story/knowledge/reference.json) by [knowledge.py](cs2story/knowledge.py). It includes source URLs, publication dates, scope, examples of useful play, review concerns, required evidence, exceptions and coverage gaps. The report exports it as `knowledge_context`; analyst and semantic reviewer receive applicable criteria separately from observed facts. Reference principles cannot be used as event citations or proof of an action.

This is a researched starting point, not comprehensive expertise. Nine conditional principles cover aim, movement, utility, entry support, objective conversion, defensive delay, Nuke outside responsibilities and Mirage lanes. Nuke coverage is specifically outside-oriented; it does not yet provide a complete upper/lower-site playbook. Mirage coverage is an initial coaching synthesis, not a validated geometry model. Sources published after a demo supply review ideas, not proof of that historical map's layout or mechanics.

## What good and bad mean

Feedback should connect recorded output to an objective consequence, then ask about a specific unresolved opportunity. Tactical success requires evidence of the opportunity and constraints, not merely the eventual outcome. A clock loss after several eliminations is a useful review target, but does not establish that an earlier plant was possible. A lost entry duel can still create value; a subsequent elimination does not establish a planned trade. Conditions and exceptions are part of each profile.

Shooting needs visible-target engagement intervals, shot attribution, view angles, weapon state and movement at firing. Current sparse position samples, damage events and headshot eliminations cannot establish accuracy, crosshair placement or counter-strafe quality. Utility assessment needs effects on enemies and teammates, timing, coverage and follow-up opportunities. Throw count is insufficient. These requirements are supplied to the API; the corresponding detailed measurements remain development work.

The baseline draws on primary practitioner sources: [Leetify's metric definitions](https://leetify.com/blog/leetify-stats-glossary/amp/), [CS2 benchmark methodology](https://leetify.com/blog/cs2-benchmarks/), [utility methodology](https://leetify.com/blog/utility-ratings/), [Refrag movement coaching](https://refrag.gg/blog/counter-strafing-the-key-to-precision-aim-in-counter-strike-2/), [entry coaching](https://refrag.gg/blog/4-of-the-worst-cs2-entry-fragging-mistakes-that-you-probably-make/), [Nuke outside coaching](https://refrag.gg/blog/cs2-101-how-to-play-outside-on-nuke-ct-side/) and [UpForge Mirage coaching](https://upforge.gg/blog/cs2-mirage-map-guide). They are references for conditional assessment, not universal numerical grading standards. No proprietary rating is reproduced.

## All maps and modes

Map identifiers are open-ended, so official, retired and workshop maps can receive profiles without changing the selector. Matching is exact: an older Nuke identifier or custom map does not silently inherit current Nuke advice. Profiles must eventually be keyed by map revision and relevant game build as well; that verification remains a reported gap.

Objective and mode are separate. Observed bomb events establish `bomb_objective`, not a competitive queue. Explicit `game_mode` metadata or a validated match sidecar can establish `professional_5v5`, `competitive_5v5` or `premier_5v5`; ten players do not establish any of those. The professional fixture's sidecar explicitly supplies its mode.

| Coverage | Current behavior |
|---|---|
| General aim and utility | Conditional review criteria; missing opportunity measurements are explicit |
| Bomb objective | Objective-conversion criteria when bomb play or metadata establishes the objective |
| Explicit standard 5v5 bomb modes | Partial team-support criteria |
| Nuke/Mirage in those modes | Partial map criteria |
| Other maps, unknown modes | Applicable general/objective criteria; map/mode strategy marked uncovered |
| Casual, Wingman, Deathmatch, Arms Race, hostage and custom modes | Planned dedicated profiles; no inherited 5v5 strategy |

The coverage plan is exported by `coverage_catalog()`. Its planned identifiers are a development taxonomy, not a claim about the current official playlist. Adding a profile requires sourced rules, objective-specific impact criteria, map callout/geometry mapping, necessary extraction, a real-demo regression fixture and human review. Respawn modes also need a revised passage/state model: the current round/life reconstruction is designed for the existing round-based fixtures and cannot be advertised as universal game-mode support.

Next: build visibility and utility opportunity measurements, map revision identification and a corpus of real demos across maps and modes. Then calibrate assessments against annotated playback, separately for professional and ranked populations. Until those exist, the system supports factual consequences and conditional review questions, not dependable tactical grades.

## Match-first review evidence — 2026-10-02

The whole-match packet now uses an enriched professional extraction, retaining native grenade throws, bomb pickup/drop events and combat flags (including explicit flash-assist attribution). It exposes direct utility health damage, friendly health damage, recorded assists with after-death credit separated, exact opening inventory/resources, alive counts at plants, recorded objective intervals and bomb custody. These are observed contributions and constraints, not tactical grades. The source has no `player_blind` events; missing blind-duration data stays missing. A zero native flash-assist count is not proof that flashes were ineffective.

Added conditional Nuke objective and utility-access criteria. [Valve's historical Nuke design](https://www.counter-strike.net/reintroducing_nuke) supports broad upper-A/lower-B orientation, with its age explicitly retained rather than claiming current-build geometry verification. [Refrag's smoke guide](https://test.refrag.gg/blog/start-learning-smokes-in-cs2/) explains the purpose of outside and door smokes; coverage still needs actual geometry and effect evidence. [Leetify's utility methodology](https://leetify.com/blog/utility-ratings/amp/) distinguishes quantity from enemy interference, blind effects, assists and friendly damage. These references supply interpretation criteria; they are not proof that either team used a particular tactic in the recording.
