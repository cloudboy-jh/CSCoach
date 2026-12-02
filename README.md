# CS2 Narrative

Turns a CS2 demo into a coaching review for one player: match stats, key moments,
utility and aim feedback, practice goals, and optional AI-written round stories and
match reviews. Every claim links back to the demo events it came from.

This is a **single-user local app**. Don't expose it to the internet: it has no
accounts and the AI calls run on your API key. Hosting plans are in
[docs/LAUNCH.md](docs/LAUNCH.md).

## Requirements

- **Windows x64 with Python 3.12.** The demo reader is a patched `demoparser2` wheel
  bundled in `vendor/demoparser2-fixed8`, built only for that platform.
- An OpenAI key (or Anthropic key) for AI-written text. Recorded stats, key moments,
  utility and movement reviews work without one.
- Optional, for replay images and the visual aim review: CS2, CS Demo Manager and FFmpeg
  on the same PC.

## Set up and run

```powershell
git clone https://github.com/cobe1305/CSCoach.git
cd CSCoach
copy .env.example .env      # then add your API key
py -3.12 start_local.py     # creates .venv, installs, starts http://127.0.0.1:8000
```

Open http://127.0.0.1:8000/coach, load a `.dem` (also `.dem.gz`, `.dem.bz2`, a ZIP
with one demo, or a parsed `.json`), pick your player and choose **Review my match**.

## What it does

- **Guided review** (`/coach`): stats, up to three practice focuses and key moments,
  saved in `output/reviews.sqlite3`. The written recap is opt-in.
- **Round story and match review**: AI-written passages, checked by a second AI pass
  against the cited evidence. If a passage fails checks, nothing is published.
- **Utility review and library**: your throws compared with 54 photographed setups
  across 7 maps and 319 pro throws from one Nuke match.
- **Movement and mechanics**: speed-at-shot checks and practice drills, no AI calls.
- **Visual aim review**: records your view in CS2 and has an image model check
  crosshair placement. Windows + CS2 only; uses paid image calls.
- **Steam watcher** (`steam-bot/`): downloads your new matchmaking demos automatically.
  See [steam-bot/README.md](steam-bot/README.md).

Details and limits of each feature: [docs/FEATURES.md](docs/FEATURES.md).

## Configuration (`.env`)

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` | Provider keys. Models starting with `claude-` use Anthropic. |
| `OPENAI_WRITER_MODEL`, `OPENAI_ANALYST_MODEL`, `OPENAI_REVIEW_MODEL`, `OPENAI_VISION_MODEL` | Model per role (default `gpt-6.1-sol`). |
| `OPENAI_<ROLE>_EFFORT` | Reasoning effort per role (default `medium`). |
| `CS2_<ROLE>_MAX_OUTPUT_TOKENS` | Output cap per request (default 10000). |
| `CS2_GENERATION_WORKERS`, `CS2_VISUAL_WORKERS` | Parallel AI requests (1–4) and capture windows (1–3). |
| `CS2_MODEL_TIMEOUT_SECONDS` | Per-request timeout (default 180). |
| `CS2_CSDM_EXECUTABLE`, `CS2_FFMPEG_EXECUTABLE` | Custom recorder paths. |

## Command line

```powershell
.venv\Scripts\python.exe -m cs2story.cli parse match.dem --out output/match.json
.venv\Scripts\python.exe -m cs2story.cli roster output/match.json
.venv\Scripts\python.exe -m cs2story.cli narrate output/match.json --player NAME --llm-feedback --feedback
.venv\Scripts\python.exe -m cs2story.cli review output/match.json --out output/review.md
.venv\Scripts\python.exe -m cs2story.cli utility match.dem --player NAME
.venv\Scripts\python.exe -m cs2story.cli movement match.dem --player NAME
.venv\Scripts\python.exe -m cs2story.cli visual-review match.dem --player NAME
```

`--player` takes a SteamID64 or an exact display name. `narrate --writer local` exports
the evidence timeline without AI calls.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -q
cd steam-bot; npm test
```

The Python suite also runs the browser-side `node --test` files when Node.js is
installed. No test makes paid AI calls. Tests that need a real demo skip unless you
fetch one with `scripts/download_test_demo.py` or `scripts/download_hltv_fixture.py`.

## Layout

| Path | Contents |
|---|---|
| `cs2story/` | Server (`server.py`), parser, analysis and AI writing code |
| `cs2story/static/` | Browser app (plain JS) and the preview website under `site/` |
| `cs2story/knowledge/` | Utility setups, pro throws, tactical references |
| `steam-bot/` | Optional Node watcher for new Steam matches |
| `deploy/` | Windows staging scripts |
| `output/`, `data/` | Local results and demos (not in Git) |

More: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains how the pieces fit;
[docs/LAUNCH.md](docs/LAUNCH.md) covers private staging and what hosting still needs.
