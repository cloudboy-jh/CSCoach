# Architecture

## Flow

```mermaid
flowchart LR
    A[.dem upload] --> B[parser.py\ndemoparser2]
    B --> C[Match model\nmodels.py]
    C --> D[Plain-code analysis\nstats, utility, movement,\nmechanics, key moments]
    D --> E[Browser]
    D --> F[AI writing + AI review\nwriter.py, coach.py,\nreview_article.py]
    F --> E
    C -.-> G[CS2 replay capture\nvisual_capture.py]
    G -.-> H[Image model\nvisual.py]
    H -.-> D
```

One FastAPI process (`cs2story/server.py`) serves the API and the static browser app.
The CLI (`cs2story/cli.py`) calls the same functions.

## Components

| Area | Modules | Notes |
|---|---|---|
| Upload and parsing | `demo_upload`, `parser`, `parse_cache`, `resource_limits`, `models` | Uploads are size-capped and decompressed with a byte limit. Parsing runs in a separate process (one worker) capped at 3 GB and 20% CPU on Windows. |
| Match facts | `story`, `analysis`, `context`, `round_state`, `feedback`, `insights`, `match_stats` | Turn events into lives, rounds, facts and evidence IDs. `story.select` picks players. |
| Coaching (no AI) | `review_coaching`, `practice`, `mechanics`, `movement`, `moments`, `utility*` | Utility setups and pro throws come from `knowledge/*.json`. |
| AI writing | `writer`, `presentation`, `narrative`, `coach`, `review_article`, `match_review`, `player_summary`, `writing_style` | All model calls go through `writer._send` (plain HTTPS to OpenAI or Anthropic). |
| Replay capture | `visual_capture`, `visual`, `visual_state`, `utility_replay`, `utility_examples` | Windows only. Drives CS Demo Manager's CLI, which launches CS2 and FFmpeg. |
| Guided review | `review_service`, `review_store` | Staged jobs saved in SQLite. |
| Browser | `static/*.js`, `static/*.css`, `static/index.html`, `static/match.html` | Plain JS, no build. All page text is set with `textContent`. |
| Preview site | `static/site/` | Static marketing pages; no forms or accounts. |
| Steam watcher | `steam-bot/` | Separate Node app; uploads demos to `/api/matches`. |

## Background work

Three mechanisms exist today:

1. **Guided reviews:** `ReviewService` thread pool with every stage saved to SQLite.
   Survives restarts.
2. **Visual, utility-capture and key-moment jobs:** in-memory dicts on `app.state`,
   polled by the browser. Lost on restart; finished captures are still on disk.
3. **`/api/story`:** runs every AI call inside the request and replies when done (minutes).

Parsing and capture each use a global lock, so they run one at a time. A second upload
while one is parsing gets HTTP 409. Only the last 3 matches stay in memory; others load
from `output/match-sessions/` when needed.

## Evidence rules

Every generated sentence cites fact IDs, and every fact cites demo events or samples.
Timestamps are relative to freeze-end at tick precision; subtick order is not reconstructed.

| Case | Behaviour |
|---|---|
| Player dies in live play | Passage ends at the death event. |
| Player survives | Passage ends at the round result; survival is stated only when the end sample confirms it. |
| Dies after the round result | Both kept; the death is labelled post-round. |
| Grenade damage after its thrower died | Credited in an after-death beat, with no new actions by the dead player. |
| Teams swap sides | Roster identity stays fixed; side updates next passage. |
| Demo ends mid-round | Passage and result marked incomplete; no invented winner. |
| Duplicate names | Players selected by SteamID64. |
| Friendly fire or self-kill | Described, never counted as an enemy kill. |
| Overkill | Damage capped at the victim's remaining health. |
| Smoke lands away from its thrower | Thrower's position is never used as the landing spot. |

Match data cannot show intent, communication or confidence. Prose and coaching must
not claim them.

## Known gaps

- **No accounts:** any match or review ID gives full access, and `GET /api/reviews`
  lists everyone's reviews.
- **Model choice from the browser:** the story, match-review and recap endpoints accept
  a model name from the browser and run it on the server's key. No spending cap.
- **Windows only:** the bundled parser wheel is Windows/Python 3.12; capture needs a
  desktop running CS2.
- **Disk grows without limit:** every match load writes a new copy to
  `output/match-sessions/`; caches and captures are never cleaned up.
- **Stats in four places:** kills, deaths and damage are computed in `story`,
  `match_stats`, `match_review` and `review_coaching` with slightly different time
  windows, so screens can disagree.
- **Old v1 code:** the v1 prompts and validators in `narrative.py` and the v1 branches
  in `writer.py`/`coach.py` remain, although every production path uses v2.
