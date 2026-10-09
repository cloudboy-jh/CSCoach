from __future__ import annotations

import asyncio
import json
import multiprocessing
import os
import tempfile
import uuid
from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .models import Match
from .parser import parse_demo
from .story import build_story
from .config import load_environment

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
MAX_UPLOAD = 512 * 1024 * 1024
CURRENT_REPORT = ROOT / 'output/vivid-trace/report.json'
CURRENT_REVIEW = ROOT / 'output/match-review/review.json'


def parse_worker(path: str):
    try:
        return parse_demo(path)
    except BaseException as exc:
        # A native parser panic can inherit BaseException. Keep it inside the worker.
        raise ValueError(f"The demo could not be parsed ({type(exc).__name__}). Check that it is an intact CS2 SourceTV demo.") from None


@asynccontextmanager
async def lifespan(app):
    load_environment()
    app.state.pool = ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn"))
    app.state.matches = OrderedDict()
    app.state.parse_lock = asyncio.Lock()
    yield
    app.state.pool.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="CS2 Narrative", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get('/api/examples/current')
def current_example():
    if not CURRENT_REPORT.exists():
        raise HTTPException(404, 'The new professional example is still being generated.')
    report = json.loads(CURRENT_REPORT.read_text())
    if report.get('presentation_version') != 2 or not all(l.get('narrative') for r in report['rounds'] for l in r['lives']):
        raise HTTPException(409, 'The example has not completed narrative generation.')
    if not report.get('opening_narrative') or not report.get('conclusion_narrative') or not all(r.get('team_narrative') for r in report['rounds']):
        raise HTTPException(409, 'The continuous match story is still being generated.')
    if not all(l.get('scene_style') == 'player_trace' for r in report['rounds'] for l in r['lives']):
        raise HTTPException(409, 'The player observation passages are still being generated.')
    if not all(e.get('narrative') for e in report['feedback']['rounds'] + report['feedback']['overall']):
        raise HTTPException(409, 'The example has not completed performance analysis.')
    match = Match.model_validate_json((ROOT / 'data/katowice-nuke-review.json').read_text())
    saved_review=None
    if CURRENT_REVIEW.exists():
        from .match_review import review_packet
        candidate=json.loads(CURRENT_REVIEW.read_text())
        if candidate.get('composition_version')==3 and candidate.get('narrative') and candidate.get('match_signature')==review_packet(match)['match_signature']:
            saved_review=candidate
    return {'match': remember(match), 'report': report, 'match_review':saved_review}


@app.get('/api/examples/current-review')
def current_review_example():
    """A whole-match article loads independently of the selected-player report."""
    from .match_review import review_packet
    if not CURRENT_REVIEW.exists():
        raise HTTPException(404, 'The whole-match article has not completed generation.')
    match=Match.model_validate_json((ROOT / 'data/katowice-nuke-review.json').read_text())
    candidate=json.loads(CURRENT_REVIEW.read_text())
    if candidate.get('composition_version')!=3 or candidate.get('match_signature')!=review_packet(match)['match_signature']:
        raise HTTPException(409, 'The whole-match article does not match the current evidence and composition contract.')
    return {'match':remember(match),'match_review':candidate}


def remember(match: Match):
    mid = uuid.uuid4().hex
    app.state.matches[mid] = match
    while len(app.state.matches) > 3:
        app.state.matches.popitem(last=False)
    return {"match_id": mid, "map": match.map_name, "source": match.source,
            "synthetic": match.synthetic, "rounds": len(match.rounds), "teams": match.teams,
            "players": [p.model_dump() for p in match.players], "warnings": match.warnings}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/sample")
def sample():
    return remember(Match.model_validate_json((STATIC / "sample-match.json").read_text()))


@app.post("/api/matches")
async def upload(request: Request, filename: str = "uploaded.dem"):
    suffix = Path(filename).suffix.lower()
    if suffix not in {".dem", ".json"}:
        raise HTTPException(400, "Choose an extracted .dem or normalized .json file. Extract HLTV archives first.")
    limit = 20 * 1024 * 1024 if suffix == ".json" else MAX_UPLOAD
    if int(request.headers.get("content-length", 0)) > limit:
        raise HTTPException(413, "File exceeds the local prototype's upload limit.")
    if app.state.parse_lock.locked():
        raise HTTPException(409, "A demo is already being parsed. Please wait for it to finish.")
    async with app.state.parse_lock:
        with tempfile.TemporaryDirectory(prefix="cs2story-") as folder:
            path = Path(folder) / ("upload" + suffix)
            size = 0
            with path.open("wb") as f:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > limit:
                        raise HTTPException(413, "File exceeds the local prototype's upload limit.")
                    f.write(chunk)
            try:
                if suffix == ".json":
                    match = Match.model_validate_json(path.read_text(encoding="utf-8"))
                else:
                    match = await asyncio.get_running_loop().run_in_executor(app.state.pool, parse_worker, str(path))
                match.source = Path(filename).name
            except (ValueError, OSError) as exc:
                raise HTTPException(400, str(exc)[:400]) from None
    return remember(match)


class StoryRequest(BaseModel):
    match_id: str
    player: str | None = None
    team: str | None = None
    detail: str = "standard"
    writer: str = "local"
    model: str | None = None
    llm_feedback: bool = False
    analyst_model: str | None = None


@app.get("/api/writer-config")
def writer_config():
    from .writer import role_model
    return {"openai_available": bool(os.environ.get("OPENAI_API_KEY")), "model": role_model('writer')}


@app.post("/api/story")
def story(req: StoryRequest):
    match = app.state.matches.get(req.match_id)
    if match is None:
        raise HTTPException(404, "This demo session expired. Load the demo again.")
    try:
        if req.writer not in {"local", "openai"}:
            raise ValueError("Choose the local or openai writer")
        report = build_story(match, req.player, req.team, req.detail)
        if req.writer == "openai":
            from .writer import rewrite_report
            report = rewrite_report(report, req.model or os.environ.get("OPENAI_MODEL"))
        if req.llm_feedback:
            from .coach import enhance_feedback
            report = enhance_feedback(report, req.analyst_model)
        return report
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


class MatchReviewRequest(BaseModel):
    match_id: str
    model: str | None = None


@app.post('/api/match-review')
def match_review(req: MatchReviewRequest):
    match = app.state.matches.get(req.match_id)
    if match is None:
        raise HTTPException(404, 'This demo session expired. Load the demo again.')
    try:
        from .match_review import generate_match_review
        return generate_match_review(match, req.model)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
