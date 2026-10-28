# Mechanics practice validation

Validated locally on October 13, 2026.

- Offline Python suite: 157 passed, one skipped. Separate integration run: three
  passed, three skipped because their optional inputs were absent.
- Browser logic and evidence suite: 11 passed.
- Re-parsed the local 20-round Mirage demo with paired combat windows. The selected
  player had 31 firearm combat encounters, with complete paired horizontal aim
  measurements in 24. Seven windows lacked sufficient paired living-player states.
- A real model writer/reviewer run for round three accepted a concrete AK-47
  small-correction exercise: 30 repetitions and a 24/30 first-shot head-hit target.
  That target is a suggested practice goal, not the player's observed accuracy.
- Real-match inspection exposed a rear-attacker turn being selected as pre-aim
  practice. Selection now requires outgoing damage, starting bearing error between
  10 and 45 degrees, a final error of at most five degrees, and at least five degrees
  of reduction. These are editorial selection rules, not aim-grade cutoffs. The
  rear-attacker case has regression coverage.
- Sparse inputs still receive explicitly labelled situation-based practice. Missing
  ticks are never interpolated. Spray damage and same-encounter deaths do not count
  as independent encounters. Friendly fire, post-round and post-disconnect events
  do not support live aim measurements.
- Practice cards and generated takeaways retain evidence references. Raw movement
  diagnostics remain available under collapsed details; practice stays visible.

Reproduction: `python -m scripts.validate_practice DEMO --player PLAYER --out OUTPUT`.
The optional `--coach --round 3` makes paid model requests. Local results are saved
under `output/practice-validation/`, excluded from Git.

## Remaining acceptance gap

This implementation adds actionable exercises and horizontal combat geometry. It
does **not** complete automatic grading of visible threats, crosshair height,
first-visible-frame pre-aim, micro-correction quality or the cause of a lost duel.
An angular bearing is available through walls and smoke and therefore cannot
establish a visible-target error. The current parser retains view angles and player
origins, not validated per-frame rendered head hitboxes and line-of-sight evidence.
The upstream [parser field reference](https://github.com/LaihoE/demoparser) documents
view angles and approximate spotting, which are not interchangeable with that evidence.

Completing that acceptance criterion requires a validated visibility/hitbox
reconstruction or time-aligned first-person visual analysis covering smoke,
occlusion, flash impairment, recoil and target ambiguity. It also requires labelled
real-demo examples that distinguish sensible turns and deliberate moving fire from
actual mechanics errors. Current practice prescriptions must not be presented as
those unimplemented diagnoses.
