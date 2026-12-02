# Features and their limits

Each feature reports only what the demo records. Missing data stays "unknown"; the
app never fills gaps with guesses or swaps in local text when AI generation fails.

## Guided review (`/coach`)

Load a match, confirm your player, choose **Review my match**. Three stages run in
order and are saved as they finish: recorded coaching (stats and up to three practice
focuses), key moments, and an optional written recap (AI, off by default).

- Saved in `output/reviews.sqlite3`: reviews, flagged advice, practice goals and
  practice log. Reopening the same match, player and model reuses saved stages.
- A failed stage retries on its own; finished stages are not rerun or re-billed.
- After a restart, unfinished reviews wait for an explicit retry (no automatic paid calls).
- At most 8 reviews can be queued. Run one server worker only.

## Round story and whole-match review

**Round story:** one passage per player life per round, a team wrap-up per round, an
opening and a conclusion, plus coaching bullets per round and for the whole match,
ending with a five-point "next-match plan".

**Whole-match review:** a separate article covering both teams, ending with three
bullets each for the winner's advantages, the loser's problems and improvement priorities.

How generation works:
- The model gets a compact evidence packet, not raw ticks. Every sentence must cite
  evidence IDs.
- Code checks citations, phases (live / after death / post-round), numbers and length,
  then a second model pass reviews the claims. Failed sections get up to two revisions.
- If a section still fails, the request fails. Drafts and reasons go to
  `output/generation-failures/`.
- The review pass is itself an AI and can miss errors. Treat it as a filter, not proof.

The saved pro example (Vitality–Spirit, Nuke, IEM Katowice 2025) opens at
`/?example=current` without new AI calls, but only if its local files exist in
`data/` and `output/`. A fresh clone does not include them;
`examples/katowice-match-review.md` has a readable copy.

## Utility review and library

**Review utility & opportunities** groups a player's throws and firearm contacts into
sequences and shows timing, effects (damage, flashes, friendly exposure) and alternatives.
It runs locally with no AI calls.

- **Missed chance:** flagged only when inventory recorded about two seconds before
  contact showed the grenade, and it wasn't thrown. It is a review prompt, not proof
  the throw was safe.
- **Library:** 54 photographed setups (110 photos) on Cache, Nuke, Inferno, Dust II,
  Mirage, Ancient and Anubis, with source links. T-side HE is missing on Cache,
  Inferno and Mirage.
- **Matching a setup to your throw:** needs the same map, side and grenade, plus a
  nearby position. Nuke allows 512 horizontal / 64 vertical units; other maps 128/48
  and are labelled "nearby setup only".
- **Pro comparisons:** 319 throws from all ten players of one Nuke match. They need the
  same map, side, grenade, area and bomb phase. They are historical examples, not
  prescribed lineups.

## Movement and mechanics

- **Movement at shot:** speed before, at and after each rifle shot (AK-47, M4A4,
  M4A1-S, FAMAS, Galil AR, AUG, SG 553). Above 34% of weapon speed counts as moving.
  A drill is suggested only after three moving shots across two rounds with the same weapon.
- **Mechanics drills:** pre-aim, cover and stopping drills picked from recorded
  view-angle and damage patterns, each with a repetition target.
- Both run locally. They can't see walls, smoke or head position; the visual review
  covers that.
- Older parsed `.json` files lack the dense shot data. Load the original demo again.

## Visual aim review and replay pictures

Needs Windows, CS2 (closed before starting), CS Demo Manager with recording set up,
FFmpeg, the original `.dem` and an OpenAI key.

- **Aim review:** records each firearm fight window at 16 fps, samples 8 fps, and
  sends the frames to an image model twice (separate readings). Code then measures
  crosshair-to-head distance.
- **Not graded:** flashes, smoke, reloads, weapon switches and unclear frames.
- **Cost and speed:** image calls are paid, and one recording runs at a time.
  Finished windows are saved in `output/visual-analysis/` and reused.
- **Utility replay pictures:** captured the same way, with no AI calls, saved per throw.
  If capture tools are missing, the practice diagrams still work.

## Data on disk

| Path | Contents |
|---|---|
| `output/local-inputs/` | Original demos, named by SHA-256, for restore and capture |
| `output/match-sessions/` | Parsed matches, so reviews survive restarts |
| `output/parsed-cache/` | Parser cache keyed by demo and code version |
| `output/reviews.sqlite3` | Guided reviews, goals and feedback |
| `output/visual-analysis/`, `output/utility-examples/` | Captured frames and diagrams |
| `output/generation-failures/` | Rejected AI drafts with reasons |

Nothing is cleaned up automatically. Back up the database together with
`output/match-sessions/`.
