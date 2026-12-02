# Next steps

Design and feature reference: [refrag.gg](https://refrag.gg). Their loop is
**play → analyze → learn → practice → play again**, with one short piece of advice
per match and a "next steps" card (watch, train, test it in a match).

## 1. Design the interface with a dedicated colour scheme

- One palette and one type scale in a single CSS file. Today `style.css`, `chat.css`,
  `feed.css` and `modern.css` each set their own colours (two dark, two light).
- Dark theme, one accent colour, team colours for CT/T, plus colours for good / warning / bad.
- Build the shared parts once: card, stat tile, button, tag, progress bar.
- Copy from Refrag: a match card with map and score, short coach advice, and a
  "Next steps" list.

## 2. Add a user page

- Player profile: name, avatar, recent matches, current practice goal, practice log,
  and stat trends across matches.
- Most of the data already exists in `output/reviews.sqlite3` (history, goals, practice
  log) and `GET /api/reviews?player=`. What's missing is a page for it.
- Real per-user pages need sign-in first (see `docs/LAUNCH.md`, Step 4). Until then
  the page is per player on the local install.

## 3. Separate the landing page from the product

- Landing (`cs2story/static/site/`) and app (`/coach`, `index.html`) currently share
  one server, and `/` redirects to the landing page.
- Target: `www.` for the landing page, `app.` for the product (as planned in
  `docs/LAUNCH.md`). Each gets its own layout and nav; the landing page links to the app.
- Remove internal pages from the public site (`hosting-plan.html`, `pricing-workbook.html`).

## 4. Agent speed

- Each AI section is write → AI review → fix, up to 3 rounds. A whole-match article
  takes about 7 calls at best and 30+ at worst.
- Ideas:
  - fewer review rounds;
  - lower reasoning effort for review;
  - smaller evidence packets;
  - run sections in parallel (`CS2_GENERATION_WORKERS`);
  - reuse saved results.
- Make `/api/story` a background job like the guided review, so the page doesn't wait
  minutes on one request.
- Visual review sends about 4 images per frame (full frame plus crop, read twice).
  Cut that to one reading.
- Measure first: log time and tokens per stage (`model_requests` already records this).

## 5. Progress bars and elapsed time

- Every long task shows a progress bar, the current step and a running timer:
  upload, parsing, review stages, AI writing, replay capture.
- Guided review stages and visual jobs already report status and `completed/total`.
  Parsing and `/api/story` report nothing yet.
- After a task finishes, show how long it took.

## 6. Shorten all summaries

- Coach advice should read like Refrag's: 2–4 short sentences and one clear action.
- Set hard word limits in the prompts (`presentation.py`, `coach.py`,
  `review_article.py`) and enforce them in code.
- Lead with the takeaway. Hide the evidence, measurements and caveats behind
  "show details".
- Remove repeated disclaimers from the UI text ("this does not prove…", "not a
  guarantee…"); say it once in the FAQ.

## Also from the audit

- The server picks the AI model, not the browser. Add a spending cap and retry when
  the API is busy.
- Test `demoparser2` 0.42.2; if it reads new demos, drop the Windows-only patched wheel.
- Accounts and owner checks before anyone else uses the app.
- Clean up `output/` automatically; count stats (kills, ADR) in one place.
