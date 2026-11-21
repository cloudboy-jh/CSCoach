from __future__ import annotations

import asyncio
import json
import logging
import multiprocessing
import os
import re
import shutil
import tempfile
import uuid
from collections import OrderedDict
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .models import Match
from .parser import parse_demo
from .story import build_story
from .config import load_environment

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
MAX_UPLOAD = 512 * 1024 * 1024
CURRENT_REPORT = ROOT / 'output/vivid-trace/report.json'
CURRENT_REVIEW = ROOT / 'output/match-review/review.json'
DEMO_STORE = ROOT / 'output/local-inputs'
MATCH_STORE = ROOT / 'output/match-sessions'
REVIEW_STORE = ROOT / 'output/reviews.sqlite3'


def parse_worker(path: str):
    try:
        from .resource_limits import limit_parser_worker
        limit_parser_worker()
        from .parse_cache import cached_parse
        return cached_parse(path, parse_demo, ROOT / 'output/parsed-cache')
    except BaseException as exc:
        # A native parser panic can inherit BaseException. Keep it inside the worker.
        logging.getLogger(__name__).exception("Demo parsing failed in worker")
        if "IllegalPathOp" in str(exc):
            raise ValueError("The demo reader failed to decode this replay (IllegalPathOp). This replay needs parser compatibility investigation.") from None
        raise ValueError(f"The demo could not be parsed ({type(exc).__name__}). Check that it is an intact CS2 SourceTV demo.") from None


@asynccontextmanager
async def lifespan(app):
    load_environment()
    app.state.pool = ProcessPoolExecutor(max_workers=1, mp_context=multiprocessing.get_context("spawn"))
    app.state.matches = OrderedDict()
    app.state.parse_lock = asyncio.Lock()
    app.state.visual_jobs = {}
    app.state.utility_jobs = {}
    app.state.moment_jobs = {}
    app.state.visual_lock = asyncio.Lock()
    app.state.visual_tasks = set()
    from .review_service import ReviewService
    app.state.review_service = ReviewService(REVIEW_STORE, session_match, match_metadata)
    yield
    app.state.review_service.close()
    app.state.pool.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="CS2 Narrative", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/site", StaticFiles(directory=STATIC / "site", html=True), name="website")


@app.get('/api/examples/current')
def current_example():
    if not CURRENT_REPORT.exists():
        raise HTTPException(404, 'The new professional example is still being generated.')
    report = json.loads(CURRENT_REPORT.read_text(encoding='utf-8'))
    if report.get('presentation_version') != 2 or not all(l.get('narrative') for r in report['rounds'] for l in r['lives']):
        raise HTTPException(409, 'The example has not completed narrative generation.')
    if not report.get('opening_narrative') or not report.get('conclusion_narrative') or not all(r.get('team_narrative') for r in report['rounds']):
        raise HTTPException(409, 'The continuous match story is still being generated.')
    if not all(l.get('scene_style') == 'player_trace' for r in report['rounds'] for l in r['lives']):
        raise HTTPException(409, 'The player observation passages are still being generated.')
    if not all(e.get('narrative') for e in report['feedback']['rounds'] + report['feedback']['overall']):
        raise HTTPException(409, 'The example has not completed performance analysis.')
    match = Match.model_validate_json((ROOT / 'data/katowice-nuke-review.json').read_text(encoding='utf-8'))
    from .utility_decisions import attach_utility_feedback
    attach_utility_feedback(report, match)
    saved_review=None
    if CURRENT_REVIEW.exists():
        from .match_review import review_packet
        candidate=json.loads(CURRENT_REVIEW.read_text(encoding='utf-8'))
        if candidate.get('composition_version')==3 and candidate.get('narrative') and candidate.get('match_signature')==review_packet(match)['match_signature']:
            saved_review=candidate
    return {'match': remember(match), 'report': report, 'match_review':saved_review}


@app.get('/api/examples/current-review')
def current_review_example():
    """A whole-match article loads independently of the selected-player report."""
    from .match_review import review_packet
    if not CURRENT_REVIEW.exists():
        raise HTTPException(404, 'The whole-match article has not completed generation.')
    match=Match.model_validate_json((ROOT / 'data/katowice-nuke-review.json').read_text(encoding='utf-8'))
    candidate=json.loads(CURRENT_REVIEW.read_text(encoding='utf-8'))
    if candidate.get('composition_version')!=3 or candidate.get('match_signature')!=review_packet(match)['match_signature']:
        raise HTTPException(409, 'The whole-match article does not match the current evidence and composition contract.')
    return {'match':remember(match),'match_review':candidate}


def remember(match: Match):
    mid = uuid.uuid4().hex
    MATCH_STORE.mkdir(parents=True, exist_ok=True)
    temporary = MATCH_STORE / (mid + '.tmp')
    temporary.write_text(match.model_dump_json(), encoding='utf-8')
    temporary.replace(MATCH_STORE / (mid + '.json'))
    app.state.matches[mid] = match
    while len(app.state.matches) > 3:
        app.state.matches.popitem(last=False)
    return match_metadata(mid, match)


def match_metadata(mid, match):
    return {"match_id": mid, "map": match.map_name, "source": match.source,
            "synthetic": match.synthetic, "rounds": len(match.rounds), "teams": match.teams,
            "players": [p.model_dump() for p in match.players], "warnings": match.warnings,
            'demo_sha256': match.extraction.get('demo_sha256'),
            'visual_source_available': original_demo(match) is not None}


def session_match(mid):
    """Saved reviews survive a server restart or in-memory cache eviction."""
    match = app.state.matches.get(mid)
    if match is None and re.fullmatch(r'[a-f0-9]{32}', mid):
        try:
            match = Match.model_validate_json((MATCH_STORE / (mid + '.json')).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        app.state.matches[mid] = match
        while len(app.state.matches) > 3:
            app.state.matches.popitem(last=False)
    return match


@app.get('/matches/{mid}')
def match_stats_page(mid: str):
    if session_match(mid) is None:
        raise HTTPException(404, 'This match is unavailable. Import its demo to create a new report.')
    return FileResponse(STATIC / 'match.html')


@app.get('/api/matches/{mid}/stats')
def match_stats(mid: str):
    match = session_match(mid)
    if match is None:
        raise HTTPException(404, 'This match is unavailable. Import its demo to create a new report.')
    from .match_stats import summarize
    return {'match': match_metadata(mid, match), **summarize(match)}


class RestoreMatchRequest(BaseModel):
    match_id: str
    demo_sha256: str | None = None
    source: str = 'saved.dem'


@app.post('/api/matches/restore')
async def restore_match(req: RestoreMatchRequest):
    """Recover older browser sessions from their retained, hash-named demo."""
    match = session_match(req.match_id)
    if match is not None:
        return remember(match)
    digest = req.demo_sha256 or ''
    if not re.fullmatch(r'[a-f0-9]{64}', digest):
        raise HTTPException(404, 'The original demo is not retained for this saved review. Load the demo again.')
    demo = DEMO_STORE / (digest + '.dem')
    if not demo.is_file():
        raise HTTPException(404, 'The original demo is not retained for this saved review. Load the demo again.')
    async with app.state.parse_lock:
        try:
            match = await asyncio.get_running_loop().run_in_executor(app.state.pool, parse_worker, str(demo))
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        if match.extraction.get('demo_sha256') != digest:
            raise HTTPException(409, 'The retained demo does not match this saved review.')
        match.source = Path(req.source).name
        return remember(match)


def original_demo(match):
    digest=match.extraction.get('demo_sha256','')
    if not re.fullmatch(r'[a-f0-9]{64}',digest):return None
    path=DEMO_STORE/(digest+'.dem')
    if path.is_file():return path
    from .utility_pro import pro_database
    for source in pro_database()['sources']:
        if source['demo_sha256'] == digest and Path(source['demo_name']).name == source['demo_name']:
            candidate = ROOT/'data'/source['demo_name']
            if candidate.is_file():return candidate
    return None


@app.get("/")
def index(request: Request):
    # Preserve existing bookmarked review/story/example entry points.
    if "view" in request.query_params or "example" in request.query_params:
        return FileResponse(STATIC / "index.html")
    return RedirectResponse("/site/index.html", status_code=307)


@app.get("/coach")
def coach_workspace():
    return FileResponse(STATIC / "index.html")


@app.post("/api/sample")
def sample():
    return remember(Match.model_validate_json((STATIC / "sample-match.json").read_text(encoding='utf-8')))


@app.post("/api/matches")
async def upload(request: Request, filename: str = "uploaded.dem"):
    suffix = Path(filename).suffix.lower()
    from .demo_upload import SUFFIXES, unpack
    if suffix not in SUFFIXES:
        raise HTTPException(400, "Choose a .dem, .json, .dem.bz2, .dem.gz, or ZIP containing one demo.")
    # Dense recorded-tick windows make normalized matches larger than 20 MB.
    limit = 256 * 1024 * 1024 if suffix == ".json" else MAX_UPLOAD
    try:
        content_length = int(request.headers.get("content-length", 0))
    except ValueError:
        raise HTTPException(400, "The upload size could not be read. Try choosing the file again.") from None
    if content_length > limit:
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
                path, source_name = unpack(path, filename, MAX_UPLOAD)
                if suffix == ".json":
                    match = Match.model_validate_json(path.read_text(encoding="utf-8"))
                else:
                    match = await asyncio.get_running_loop().run_in_executor(app.state.pool, parse_worker, str(path))
                    DEMO_STORE.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(path,DEMO_STORE/(match.extraction['demo_sha256']+'.dem'))
                match.source = source_name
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
    visual_review: bool = False


class MovementRequest(BaseModel):
    match_id: str
    player: str


@app.post('/api/practice')
def practice(req: MovementRequest):
    match = session_match(req.match_id)
    if match is None:
        raise HTTPException(404, 'This demo session expired. Load the demo again.')
    from .practice import practice_report
    try:
        return practice_report(match, req.player)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.get('/api/utility/library')
def utility_catalog():
    from .utility import utility_library
    return utility_library()


@app.post('/api/utility')
def utility(req: MovementRequest):
    match = session_match(req.match_id)
    if match is None:
        raise HTTPException(404, 'This demo session expired. Load the demo again.')
    from .utility import utility_report
    try:
        return utility_report(match, req.player)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


class UtilityCaptureRequest(MovementRequest):
    throw_id: str


@app.post('/api/utility/capture')
async def start_utility_capture(req: UtilityCaptureRequest):
    from .story import select
    from .utility_replay import extract_details, capture_throw, save_throw_capture, load_throw_capture
    match = session_match(req.match_id)
    if match is None:raise HTTPException(404, 'Load your demo again to capture this throw.')
    try:p = select(match, player=req.player)[0]
    except ValueError as exc:raise HTTPException(400, str(exc)) from None
    if not any(e.id == req.throw_id and e.actor == p.id and e.kind == 'grenade_thrown'
               and r.live_tick is not None and r.live_tick <= e.tick <= (r.end_tick or r.observed_until)
               for r in match.rounds for e in r.events):
        raise HTTPException(400, 'Choose a live throw by this player.')
    existing = next((j for j in app.state.utility_jobs.values() if j['match_id'] == req.match_id
                     and j['player'] == p.id and j['throw_id'] == req.throw_id and j['status'] in {'queued','running'}), None)
    if existing:return existing
    cached = load_throw_capture(match, p.id, req.throw_id)
    demo = original_demo(match)
    if not cached and not demo:raise HTTPException(400, 'Load the original .dem so we can show your real throw. A JSON file has no replay images.')
    jid = uuid.uuid4().hex
    job = {'id': jid, 'match_id': req.match_id, 'player': p.id, 'throw_id': req.throw_id,
           'status': 'complete' if cached else 'queued', 'message': 'Your throw is ready' if cached else 'Preparing your replay images'}
    app.state.utility_jobs[jid] = job
    if cached:return job
    async def run():
        async with app.state.visual_lock:
            job.update(status='running')
            try:
                await asyncio.to_thread(extract_details, match, demo)
                capture = await asyncio.to_thread(capture_throw, match, demo, p.id, req.throw_id,
                    lambda **kw:job.update(message='Capturing your setup and aim from the replay'))
                save_throw_capture(match, p.id, capture)
                job.update(status='complete', message='Your throw is ready')
            except Exception as exc:
                job.update(status='failed', message=str(exc)[:500] if isinstance(exc, (ValueError, OSError)) else 'Replay capture failed. No substitute picture was used.')
    task = asyncio.create_task(run());app.state.visual_tasks.add(task)
    task.add_done_callback(app.state.visual_tasks.discard)
    return job


@app.get('/api/utility/capture/{job_id}')
def utility_capture_status(job_id: str):
    job = app.state.utility_jobs.get(job_id)
    if not job:raise HTTPException(404, 'Capture session expired. Start again to reuse saved images.')
    return job


@app.post('/api/movement')
def movement(req: MovementRequest):
    match = session_match(req.match_id)
    if match is None:
        raise HTTPException(404, 'This demo session expired. Load the demo again.')
    from .movement import movement_report
    try:
        result=movement_report(match, req.player)
        from .visual import load_visual,attach_visual
        review=load_visual(match,req.player)
        if review:
            for entry in result['round_practice']:
                entry.update(subject_id=result['entry']['subject_id'],subject_type='player')
            packet={'evidence':result['evidence'],'feedback':{'rounds':result['round_practice'],'overall':[result['entry']]}}
            attach_visual(packet,review)
            result['visual_reviews']=packet['visual_reviews']
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.get("/api/writer-config")
def writer_config():
    from .writer import role_model
    return {"openai_available": bool(os.environ.get("OPENAI_API_KEY")), "model": role_model('writer')}


@app.post("/api/story")
def story(req: StoryRequest, background_tasks: BackgroundTasks):
    match = session_match(req.match_id)
    if match is None:
        raise HTTPException(404, "This demo session expired. Load the demo again.")
    try:
        if req.writer not in {"local", "openai"}:
            raise ValueError("Choose the local or openai writer")
        report = build_story(match, req.player, req.team, req.detail)
        if req.player:
            from .visual import load_visual,attach_visual
            visual=load_visual(match,req.player)
            if req.visual_review and visual is None:
                raise ValueError('Complete the visual review before generating this narrative. Use Analyse visible threats and aim.')
            if visual:attach_visual(report,visual)
        elif req.visual_review:
            raise ValueError('Choose one player for first-person visual analysis.')
        if req.writer == "openai":
            from .writer import rewrite_report
            report = rewrite_report(report, req.model or os.environ.get("OPENAI_MODEL"))
        if req.llm_feedback:
            from .coach import enhance_feedback
            report = enhance_feedback(report, req.analyst_model)
        if req.player:
            from .moments import key_moments
            report['key_moments'] = key_moments(match,req.player)
            background_tasks.add_task(prepare_moment_replays, match, report['key_moments'])
        return report
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


class VisualRequest(BaseModel):
    match_id: str
    player: str
    rounds: list[int] | None = None


@app.get('/api/visual/config')
def visual_config():
    from .visual_capture import availability
    return {**availability(),'model_available':bool(os.environ.get('OPENAI_API_KEY'))}


@app.post('/api/visual/jobs')
async def start_visual(req:VisualRequest):
    from .story import select
    from .visual import analyse_visual,load_visual
    match=session_match(req.match_id)
    if match is None:raise HTTPException(404,'This demo session expired. Load the demo again.')
    try:p=select(match,player=req.player)[0]
    except ValueError as exc:raise HTTPException(400,str(exc)) from None
    if req.rounds is not None and (len(req.rounds)!=1 or req.rounds[0] not in {r.number for r in match.rounds}):
        raise HTTPException(400,'Choose one recorded round to capture.')
    existing=next((j for j in app.state.visual_jobs.values() if j.get('rounds')==req.rounds and j['match_id']==req.match_id and j['player']==p.id and j['status'] in {'queued','running'}),None)
    if existing:return existing
    cached=load_visual(match,p.id,rounds=req.rounds)
    demo=original_demo(match)
    if cached is None and demo is None:raise HTTPException(400,'Load the original .dem to render this player’s view. Normalized JSON alone does not contain replay images.')
    jid=uuid.uuid4().hex
    job={'id':jid,'match_id':req.match_id,'player':p.id,'rounds':req.rounds,'status':'queued','message':'Waiting for the replay renderer','completed':0,'total':0}
    app.state.visual_jobs[jid]=job
    if cached is not None:
        job.update(status='complete',message='Saved visual review ready',completed=cached['reviewed_windows'],total=cached['planned_windows'])
        return job
    async def run():
        async with app.state.visual_lock:
            job.update(status='running')
            def progress(**kw):job.update(kw)
            try:
                review=await asyncio.to_thread(analyse_visual,match,demo,p.id,progress=progress,rounds=req.rounds)
                job.update(status='complete',message='Visual review complete',completed=review['reviewed_windows'],total=review['planned_windows'])
            except Exception as exc:
                # No partial review is published. Successfully analysed windows remain resumable.
                job.update(status='failed',message=str(exc)[:500] if isinstance(exc,(ValueError,OSError)) else 'Visual review failed. Completed windows were saved; retry to resume.')
    task=asyncio.create_task(run());app.state.visual_tasks.add(task)
    task.add_done_callback(app.state.visual_tasks.discard)
    return job


@app.get('/api/visual/jobs/{job_id}')
def visual_job(job_id:str):
    job=app.state.visual_jobs.get(job_id)
    if job is None:raise HTTPException(404,'Visual review job not found. Start again to resume saved windows.')
    return job


@app.get('/api/visual/frame/{signature}/{player}/{window}/{filename}')
def visual_frame(signature:str,player:str,window:str,filename:str):
    from .visual_capture import STORE
    if not (re.fullmatch(r'[a-f0-9]{64}',signature) and re.fullmatch(r'\d{17}',player)
            and re.fullmatch(r'r\d+-t\d+-\d+',window) and re.fullmatch(r'frame-\d{4}\.jpg',filename)):
        raise HTTPException(404,'Visual frame not found.')
    path=STORE/signature/player/window/filename
    if not path.is_file():raise HTTPException(404,'Visual frame not found.')
    return FileResponse(path,media_type='image/jpeg')


class MatchReviewRequest(BaseModel):
    match_id: str
    model: str | None = None


class PlayerSummaryRequest(MovementRequest):
    model: str | None = None


@app.post('/api/player-summary')
def player_summary(req: PlayerSummaryRequest):
    match = session_match(req.match_id)
    if match is None:
        raise HTTPException(404, 'This demo session expired. Load the demo again.')
    try:
        from .coach import enhance_feedback
        from .visual import load_visual, attach_visual
        report = build_story(match, player=req.player)
        selected = report['stats'][0]['player_id']
        visual = load_visual(match, selected)
        if visual:
            attach_visual(report, visual)
        reviewed = enhance_feedback(report, req.model, overall_only=True)
        summary = next(e['player_summary'] for e in reviewed['feedback']['overall']
                       if e['subject_type'] == 'player' and e['subject_id'] == selected)
        refs = {ref for item in summary['items'] for ref in item['evidence_ids']}
        return {'summary': summary, 'evidence': {ref: reviewed['evidence'][ref] for ref in refs},
                'model_requests': reviewed.get('model_requests', [])}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.post('/api/match-review')
def match_review(req: MatchReviewRequest):
    match = session_match(req.match_id)
    if match is None:
        raise HTTPException(404, 'This demo session expired. Load the demo again.')
    try:
        from .match_review import generate_match_review
        return generate_match_review(match, req.model)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.post('/api/moments')
async def moments(req: MovementRequest):
    match = session_match(req.match_id)
    if match is None:
        raise HTTPException(404, 'This demo session expired. Load the demo again.')
    from .moments import key_moments
    try:
        report = await asyncio.to_thread(key_moments, match, req.player)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    report['replay_preparation'] = await prepare_moment_replays(match, report)
    return report


async def prepare_moment_replays(match, report):
    """Prepare the shortlisted utility replays once, while examples remain usable."""
    from .visual_capture import availability
    from .utility_replay import extract_details, capture_throw, save_throw_capture, load_throw_capture
    needed = [m['throw_id'] for m in report['moments'] if m['kind'] == 'utility' and not m['frames']
              and m.get('throw_id') and ((m.get('recommendation') or {}).get('status') in {'adjust', 'test', 'compare'}
                                       or m.get('alternative') or m.get('utility_alternatives'))]
    if not needed:
        return {'status': 'not_needed', 'message': 'Available replay images and practice examples are ready.'}
    existing = next((job for job in app.state.moment_jobs.values()
                     if job['match_signature'] == report['match_signature'] and job['player_id'] == report['player_id']
                     and job['throw_ids'] == needed), None)
    if existing:
        return {k: v for k, v in existing.items() if k != 'report'}
    demo = original_demo(match)
    if not demo or not availability()['available']:
        return {'status': 'unavailable', 'message': 'Practice pictures are ready. Automatic replay pictures require the original demo and local CS Demo Manager capture tools.'}
    jid = uuid.uuid4().hex
    job = {'id': jid, 'match_signature': report['match_signature'], 'player_id': report['player_id'],
           'throw_ids': needed, 'status': 'queued', 'completed': 0, 'total': len(needed), 'errors': [],
           'message': 'Preparing utility replay pictures in local CS2. Practice examples are ready below.'}
    app.state.moment_jobs[jid] = job
    async def run():
        async with app.state.visual_lock:
            job.update(status='running')
            try:
                await asyncio.to_thread(extract_details, match, demo)
                for tid in needed:
                    job['message'] = f"Preparing replay picture {job['completed']+1} of {job['total']} in local CS2…"
                    try:
                        capture = await asyncio.to_thread(load_throw_capture, match, report['player_id'], tid)
                        if not capture:
                            capture = await asyncio.to_thread(capture_throw, match, demo, report['player_id'], tid)
                            await asyncio.to_thread(save_throw_capture, match, report['player_id'], capture)
                    except Exception as exc:
                        job['errors'].append({'throw_id': tid, 'message': str(exc)[:500] if isinstance(exc, (ValueError, OSError)) else 'Replay capture failed.'})
                        # A busy/missing renderer should not be retried for every throw.
                        break
                    job['completed'] += 1
                from .moments import key_moments
                job['report'] = await asyncio.to_thread(key_moments, match, report['player_id'])
                job.update(status='partial' if job['errors'] else 'complete',
                           message=('Replay pictures could not all be prepared: '+job['errors'][0]['message']+' Practice examples remain available.') if job['errors'] else 'Your utility replay pictures are ready.')
            except Exception as exc:
                job.update(status='failed', message=str(exc)[:500] if isinstance(exc, (ValueError, OSError)) else 'Replay preparation failed. Practice examples remain available.')
    task = asyncio.create_task(run());app.state.visual_tasks.add(task)
    task.add_done_callback(app.state.visual_tasks.discard)
    return {k: v for k, v in job.items() if k != 'report'}


@app.get('/api/moments/preparation/{job_id}')
def moment_preparation_status(job_id: str):
    job = app.state.moment_jobs.get(job_id)
    if job is None:
        raise HTTPException(404, 'Replay preparation session expired. Reopen Key moments.')
    return job


@app.get('/api/utility/examples/{key}/{filename}')
def utility_example_image(key: str, filename: str):
    from .utility_examples import STORE
    if not re.fullmatch(r'[a-f0-9]{64}', key) or filename not in {'good.svg', 'bad.svg'}:
        raise HTTPException(404, 'Utility example unavailable.')
    path = STORE / key / filename
    if not path.is_file():
        raise HTTPException(404, 'Utility example unavailable. Reopen key moments to prepare it.')
    return FileResponse(path, media_type='image/svg+xml', headers={
        'Cache-Control': 'private, max-age=31536000, immutable',
        'X-Content-Type-Options': 'nosniff',
        'Content-Security-Policy': "default-src 'none'; sandbox"})


class GuidedReviewRequest(BaseModel):
    match_id: str
    player: str
    written: bool = False
    model: str | None = None


class ReviewRetryRequest(BaseModel):
    stage: str | None = None


class AdviceFeedbackRequest(BaseModel):
    card_id: str = Field(max_length=300)
    reason: str
    note: str = Field(default='', max_length=1500)


class PracticeGoalRequest(BaseModel):
    card_id: str = Field(max_length=300)


class PracticeLogRequest(BaseModel):
    goal_review_id: str
    goal_card_id: str
    request_id: str = Field(min_length=8, max_length=100)
    note: str = Field(default='', max_length=1000)


def review_call(action, *args):
    try:
        return action(*args)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@app.post('/api/reviews')
def start_guided_review(req: GuidedReviewRequest):
    from .writer import role_model
    model = req.model or role_model('analyst')
    if req.written and not os.environ.get('OPENAI_API_KEY') and not os.environ.get('ANTHROPIC_API_KEY'):
        raise HTTPException(400, 'Written coaching is not configured. Turn it off to review recorded moments and practice now.')
    return review_call(app.state.review_service.start, req.match_id, req.player, req.written, model)


@app.get('/api/reviews')
def review_history(player: str | None = None):
    rows = app.state.review_service.store.history(player, compact=True)
    return {'reviews': [{k: r[k] for k in ('id', 'match_id', 'player_id', 'player', 'map', 'created', 'status', 'synthetic')} for r in rows]}


@app.get('/api/reviews/{rid}')
def get_guided_review(rid: str):
    return review_call(app.state.review_service.get, rid)


@app.post('/api/reviews/{rid}/retry')
def retry_guided_review(rid: str, req: ReviewRetryRequest):
    return review_call(app.state.review_service.retry, rid, req.stage)


@app.post('/api/reviews/{rid}/feedback')
def flag_review_advice(rid: str, req: AdviceFeedbackRequest):
    return review_call(app.state.review_service.flag, rid, req.card_id, req.reason, req.note)


@app.post('/api/reviews/{rid}/goal')
def choose_practice_goal(rid: str, req: PracticeGoalRequest):
    return review_call(app.state.review_service.set_goal, rid, req.card_id)


@app.post('/api/reviews/{rid}/practice')
def record_practice(rid: str, req: PracticeLogRequest):
    review = review_call(app.state.review_service.get, rid)
    return review_call(app.state.review_service.log_practice, review['player_id'], req.request_id, req.note, req.goal_review_id, req.goal_card_id)
