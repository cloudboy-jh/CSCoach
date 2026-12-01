# Selected individual-player demo

The user supplied this recording after choosing individual-player coaching and identifying themselves as **mustbeinsane2**. This selects a local evaluation example; it does not authorize implementation or paid narrative generation.

- Source: [match730_003845753808210624663_0006552559_389.dem](<C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/replays/match730_003845753808210624663_0006552559_389.dem>)
- SHA256: `df7b954bd844d799ec817b9f756eb9e9acc5a2d225aa759cc3d8ed1a97c16d7a`
- Size: 197,063,878 bytes
- Local parser: `demoparser2==0.42.0`, invoked with the project's `.venv` interpreter and existing `parse_demo` implementation.
- Map: **Mirage** (`de_mirage`).
- Player: **mustbeinsane2**, Steam ID `76561198387492117`, normalized roster A.
- Extracted result: **13–7 for roster A**, across 20 rounds.
- Match-end marker detected (`complete=true`); this does not certify complete event or roster coverage.
- Normalized data: [local extracted JSON](<C:/Users/jacob/OneDrive/Documents/ChatGPT/cs2-narritive/cs2-narrative/output/pilot-demo/match730_003845753808210624663_0006552559_389.normalized.json>) in ignored `output/pilot-demo/`.

## Checks before coaching

Parsing and model validation succeeded. The normalized roster contains **nine players**, which requires comparison with raw roster/state and disconnect events before assuming a complete ten-player match. No cause has been established. Game type and mode are null in this output; do not infer ranked/Premier/cohort or enable mode-specific reference rules merely from the map and score. Movement samples are 0.25 seconds apart, so short movements may be missed; visibility, routes and intent are not established.

This demo supports the next fixture/coverage investigation, but is not yet an independently annotated coaching benchmark. It does not replace the six absent historical demo/JSON fixtures or resolve the exact report discussed in the transcript. No new baseline claim is made from parsing one demo.

The individual coaching pilot should use Mirage context appropriate to this recording; keep Nuke as the original transcript/professional-reference example rather than applying Nuke guidance to this match. The user will review eventual suggestions alongside their evidence. No tactical verdicts, paid calls, application edits, commits or pushes were made during intake.
