# Visual-analysis validation — 2026-10-13

The implemented path runs from original demo upload to first-person rendering,
image readings, deterministic head-relative measurements, cited coaching and
annotated evidence in the browser. It is separate from the older yaw-only drill
layer. The app performs the visual review before narrative generation when the
visual option is selected (default for uploaded original demos).

## Real replay

- Map: Mirage, 20 rounds; selected player `mustbeinsane2`.
- Original demo SHA-256: `df7b954bd844d799ec817b9f756eb9e9acc5a2d225aa759cc3d8ed1a97c16d7a`.
- Renderer: installed CS Demo Manager 3.20.1, player-focused CS2 playback, x-ray
  disabled, 1920×1080 at 16 fps. All planned combat windows rendered successfully.
- Image input: 646 sampled frames at 8 fps across 47 windows; complete images and
  enlarged central inspection crops, two separate OpenAI image readings per window.
- Final measurement contract: `head_separation_v3`; detection: `visible_aim_v2`.
- 14 windows contain measurable aim-preparation frames (28 frames). The other
  windows are not silently turned into aim failures.
- Findings: three sideways-offset windows, one high-placement window, one low-
  placement window, three near-head preparation windows, and one multiple-enemy
  visibility window. These are local observations, not a recurring-fault score.

Manual image checks included the round-1 high-crosshair case, simultaneous visible
enemy models in round 1, a friendly model and smoke in round 5, and a weapon-draw
animation in round 17. The draw case initially passed a reload-only check; adding
native next-attack-time gating correctly removed its aim diagnosis. Knife-held
frames also cannot produce a gun-aim diagnosis. No invisible positions or radar
markers are treated as visible targets. The HTML evidence view shows the real
frame, agreed head rectangle and measured reticle position.

Capture writes raw images to local temporary storage because moving recorder
files directly into OneDrive failed. It checks numbered-frame continuity and
expected frame count before publishing a receipt. JPEG evidence and source hashes
are retained. Full review caches require the same recording, player, complete
planned-window set, measurement version and intact image hashes. Partial scoped
reviews never replace a full-match cache.

## Verification

- Full Python suite: **209 passed, 4 skipped** (the skips are existing optional
  fixture checks).
- JavaScript suite: **12 passed**, including visual findings, image overlays,
  coverage, exports and the prior coaching/evidence behavior.
- Tests cover disputed/unknown/x-ray views, wrong camera identity, friendly and
  unresolved targets, small heads, head/body bounds, recoil and trigger timing,
  repeated versus isolated offsets, target switches, image identity/hash changes,
  weapon draw/reload/bolt/knife/readiness gaps, source matching, safe frame routes,
  cache reuse and mandatory visual citations in coaching.
- Real paid coaching/reviewer calls exercise round 1 and overall feedback with
  the visual facts and concrete practice prescriptions attached before generation.
- Browser verification covers loading the matching normalized demo, reopening the
  completed visual job without rendering or image calls, displaying the findings
  and practice cards, and opening the annotated source frames.

Generated validation artifacts are local and ignored by Git:
`output/visual-validation/{match,review,report,coaching-check}.json`,
`output/visual-validation/coaching-check.md`, and the source receipts/readings in
`output/visual-analysis/`.

Reproduce the pilot using `scripts/validate_visual.py --demo PATH_TO_DEMO
--player mustbeinsane2 --coach-round 1`. Image and coaching calls use the configured
API key and incur charges when uncached. Production CLI usage is documented in
README.md.

## Bounds of the assessment

Two agreeing model readings are not a calibrated detector or two statistically
independent judges. Check the annotated pixels when evaluating a finding. Replay
rendering may differ from the original client's view; legacy demos may lack
TrueView. Coverage is sampled combat windows, not every view throughout a round.
The layer does not infer intended targets, exact reaction times, invisible threats,
hitbox intersections, or causes of misses/deaths. Drill targets are suggested
practice goals. Unassessable windows retain scenario-based exercises.

Interfaces used: [CSDM CLI](https://cs-demo-manager.com/docs/cli),
[OpenAI image inputs](https://developers.openai.com/api/docs/guides/images-vision),
and the [demoparser field reference](https://github.com/LaihoE/demoparser).


## Capture recovery (2026-10-15)

The Dust2 review stopped at round 14, ticks 68587-68698: the batched renderer returned 70 frames for an expected 27.75 frames at 16 fps. The timing check correctly rejected that clip, but the failure also prevented the narrative from being generated.

Rejected sequences are now retried once in a separate game launch, after every valid sequence in the batch has been saved. A persistent mismatch keeps its expected/actual frame counts and renderer log for diagnosis; it is never trimmed or treated as verified footage. An isolated rerender of the affected clip passed the existing timing check (28 raw frames, 15 retained samples).

If visual review remains unavailable, narrative generation proceeds from recorded events with a visible notice also retained in JSON/text exports. Failed regeneration retains the previous report. Visual review can be retried separately. This does not publish an aim grade for the rejected capture.

Validation: 337 Python tests passed, 4 skipped; 19 JavaScript tests passed. Regression cases cover excess frames, saving valid clips after a rejected sequence, one bounded isolated retry, persistent rejection, narrative fallback, and preserving the previous report.

Live verification completed: all 45 combat windows for mustbeinsane2 in the uploaded 22-round Dust2 recording now have validated, cached captures. No image-model or narrative-generation calls were made for this repair. The browser was restored to the same player and Full detail, with the mechanics report visible.
