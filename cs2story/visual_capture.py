"""Offline first-person replay rendering through CS Demo Manager's supported CLI.

No game-memory reads, input automation, online-server connection, or desktop capture.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
from pathlib import Path
import subprocess
import tempfile
from contextlib import contextmanager

from .movement import firearm
from .story import select

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / 'output' / 'visual-analysis'
CAPTURE_VERSION = 'csdm_first_person_v1'


class CaptureValidationError(ValueError):
    """A renderer clip cannot be safely assigned to demo ticks."""


def fingerprint(match):
    """Bind visual results to the actual normalized recording, independent of filename."""
    payload = {'map': match.map_name, 'tick_rate': match.tick_rate,
               'demo_sha256': match.extraction.get('demo_sha256'),
               'players': [p.model_dump() for p in match.players],
               'rounds': [{'number': r.number, 'live': r.live_tick, 'end': r.end_tick,
                           'events': [e.model_dump() for e in r.events]} for r in match.rounds]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def recording_tools():
    base = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'cs-demo-manager'
    executable = Path(os.environ.get('CS2_CSDM_EXECUTABLE', str(base / 'cs-demo-manager.exe')))
    cli = executable.parent / 'resources' / 'app.asar' / 'cli.js'
    ffmpeg = Path(os.environ.get('CS2_FFMPEG_EXECUTABLE', str(Path.home()/'.csdm/ffmpeg/bin/ffmpeg.exe')))
    return executable, cli, ffmpeg


def availability():
    exe, cli, ffmpeg = recording_tools()
    # cli.js lives inside ASAR, so the archive is the filesystem check.
    return {'available': exe.is_file() and (exe.parent/'resources/app.asar').is_file() and ffmpeg.is_file(),
            'recorder': 'CS Demo Manager', 'capture': 'Offline first-person replay, x-ray disabled'}


def capture_plan(match, player):
    """Cover all burst openings AND firearm damage, including damage-free misses.

    Adjacent windows merge, then long windows split with overlap. No top-k filter
    silently substitutes a highlight reel for round coverage.
    """
    p = select(match, player=player)[0]
    windows = []
    for r in match.rounds:
        if r.live_tick is None: continue
        end = min(r.end_tick if r.end_tick is not None else r.observed_until,
                  min((e.tick for e in r.events if (e.kind=='player_death' and e.target==p.id)
                       or (e.kind=='player_disconnect' and e.actor==p.id)), default=r.observed_until))
        anchors, previous = [], None
        for e in sorted(r.events, key=lambda e: (e.tick,e.id)):
            if not r.live_tick <= e.tick <= end or not firearm(e.weapon): continue
            if e.kind == 'weapon_fire' and e.actor == p.id:
                if previous is None or e.tick-previous.tick > .5*match.tick_rate or e.weapon!=previous.weapon:
                    anchors.append(e)
                previous=e
            elif e.kind in {'player_hurt','player_death'} and p.id in {e.actor,e.target} and e.actor_side in {2,3} and e.target_side in {2,3} and e.actor_side!=e.target_side:
                anchors.append(e)
        merged=[]
        for e in sorted(anchors,key=lambda e:e.tick):
            lo,hi=max(r.live_tick,e.tick-math.ceil(match.tick_rate)),min(end,e.tick+math.ceil(.5*match.tick_rate))
            if merged and lo<=merged[-1]['end_tick']:
                merged[-1]['end_tick']=max(hi,merged[-1]['end_tick']);merged[-1]['event_ids'].append(e.id)
            else: merged.append({'round':r.number,'start_tick':lo,'end_tick':hi,'event_ids':[e.id]})
        for w in merged:
            start=w['start_tick']
            while start<w['end_tick']:
                stop=min(w['end_tick'],start+int(4*match.tick_rate))
                windows.append({**w,'start_tick':start,'end_tick':stop,'id':f"r{r.number}-t{start}-{stop}"})
                if stop==w['end_tick']:break
                start=stop-int(.5*match.tick_rate)
    return p,windows


def _run(args, *, timeout=900):
    env=os.environ.copy();env['ELECTRON_RUN_AS_NODE']='1'
    flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
    try:
        result=subprocess.run([str(a) for a in args],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              timeout=timeout,creationflags=flags)
    except subprocess.TimeoutExpired:
        raise ValueError('Replay rendering timed out. Close CS2 and retry; completed capture windows will be reused.') from None
    output=result.stdout.decode('utf-8',errors='replace')
    # Some CLI validation failures exit zero. Callers also check expected artifacts.
    if result.returncode:
        raise ValueError(f'Replay renderer exited unsuccessfully ({result.returncode}). Check CS Demo Manager and its database connection.')
    return output


def _cached_capture(folder, source_sha):
    try:
        saved=json.loads((folder/'capture.json').read_text(encoding='utf-8'))
        if saved.get('source_sha256')==source_sha and saved.get('version')==CAPTURE_VERSION and saved.get('frames') and all(
            hashlib.sha256((folder/f['file']).read_bytes()).hexdigest()==f['sha256'] for f in saved['frames']):
            return saved
    except (OSError, ValueError, KeyError):
        pass
    return None


@contextmanager
def renderer_lock():
    # Coordinate CLI and web jobs as well as jobs within one server process.
    lock_path=Path(tempfile.gettempdir())/'cs2story-renderer.lock'
    with lock_path.open('a+b') as lock:
        lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            raise ValueError('Another visual capture is using CS2. Wait for it to finish, then retry.') from None
        try:yield
        finally:
            lock.seek(0)
            if os.name=='nt':msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(lock,fcntl.LOCK_UN)


def render_windows(match, demo_path, player, *, progress=lambda **kw:None, rounds=None):
    with renderer_lock():
        return _render_windows(match,demo_path,player,progress=progress,rounds=rounds)


def render_plan(match, demo_path, player, plan, *, progress=lambda **kw:None):
    with renderer_lock():
        return _render_windows(match, demo_path, player, progress=progress, plan=plan)


def _render_windows(match, demo_path, player, *, progress=lambda **kw:None, rounds=None, plan=None):
    if not availability()['available']:
        raise ValueError('Visual review needs CS Demo Manager and FFmpeg installed locally. Set CS2_CSDM_EXECUTABLE and CS2_FFMPEG_EXECUTABLE for custom installations.')
    demo=Path(demo_path).resolve()
    if not demo.is_file() or demo.suffix.lower()!='.dem': raise ValueError('The original .dem is required for first-person rendering. Upload it again.')
    with demo.open('rb') as f: source_sha=hashlib.file_digest(f,'sha256').hexdigest()
    expected=match.extraction.get('demo_sha256')
    if expected!=source_sha: raise ValueError('The rendering demo does not match the parsed recording. Parse the original .dem again to bind its source hash.')
    if plan is None:
        p,plan=capture_plan(match,player)
    else:
        p=select(match,player=player)[0]
    if rounds is not None: plan=[w for w in plan if w['round'] in rounds]
    if not p.id.isdigit(): raise ValueError('Replay rendering requires a Steam player ID.')
    signature=fingerprint(match)
    root=STORE/signature/p.id
    root.mkdir(parents=True,exist_ok=True)
    exe,cli,ffmpeg=recording_tools()
    cached={w['id']:_cached_capture(root/w['id'],source_sha) for w in plan}
    needed=[w for w in plan if not cached[w['id']]]
    if needed:
        if os.name=='nt':
            running=subprocess.run(['tasklist','/FI','IMAGENAME eq cs2.exe','/FO','CSV','/NH'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
            if b'"cs2.exe"' in running.stdout.lower():
                raise ValueError('CS2 is already running. Close it before starting the offline visual review, then retry; saved windows will be reused.')
        progress(stage='indexing',message='Preparing the demo for first-person rendering',completed=0,total=len(plan))
        _run([exe,cli,'analyze',demo])
    # Save every valid sequence before retrying rejected clips individually. A bad
    # sequence must not discard later successful windows from the same game launch.
    failures=[]
    for offset in range(0,len(needed),6):
        batch=needed[offset:offset+6]
        progress(stage='rendering',message=f'Rendering combat windows {offset+1}-{offset+len(batch)} of {len(needed)}',completed=sum(bool(v) for v in cached.values()),total=len(plan))
        saved,failed=_record_batch(batch,demo,root,match,p,source_sha,signature)
        cached.update(saved)
        for w,error in failed:
            progress(stage='retrying',message=f"Retrying round {w['round']} capture on its own; completed clips are saved",completed=sum(bool(v) for v in cached.values()),total=len(plan))
            recovered,rejected=_record_batch([w],demo,root,match,p,source_sha,signature)
            cached.update(recovered)
            failures.extend(rejected)
    if failures:
        raise CaptureValidationError(f"Visual capture could not verify {len(failures)} clip(s) after retrying. "
            f"{sum(bool(v) for v in cached.values())} of {len(plan)} clips are saved for reuse. "
            + failures[0][1])
    return root,[cached[w['id']] for w in plan]


def _record_batch(batch, demo, root, match, p, source_sha, signature):
    exe,cli,ffmpeg=recording_tools()
    saved,failed={},[]
    with tempfile.TemporaryDirectory(prefix='cs2story-frames-') as temporary:
        raw=Path(temporary)
        config={'demoPath':str(demo),'outputFolderPath':str(raw),'recordingSystem':'CS',
                'recordingOutput':'images','width':1920,'height':1080,'framerate':16,
                'closeGameAfterRecording':True,'concatenateSequences':False,
                'sequences':[{'number':i+1,'startTick':w['start_tick'],'endTick':w['end_tick'],
                    'showOnlyDeathNotices':False,'showXRay':False,'showAssists':False,
                    'playerVoicesEnabled':False,'recordAudio':False,'trueView':False,
                    'playerCameras':[{'tick':w['start_tick'],'playerSteamId':p.id,'playerName':p.name}],
                    'cameras':[],'playersOptions':[]} for i,w in enumerate(batch)]}
        config_path=raw/'capture-config.json'
        config_path.write_text(json.dumps(config),encoding='utf-8')
        log=_run([exe,cli,'video','--config-file',config_path,'--no-true-view','--ffmpeg-executable-path',ffmpeg])
        for i,w in enumerate(batch):
            try:
                saved[w['id']]=_save_capture(root,w,sorted((raw/f'{i+1}-sequence').glob('*.tga')),match,p,source_sha,signature)
            except CaptureValidationError as exc:
                # Preserve diagnostics, and continue saving other valid clips in this batch.
                (root/w['id']/'renderer.log').write_text(log,encoding='utf-8')
                failed.append((w,str(exc)))
    return saved,failed


def _save_capture(root,w,files,match,p,source_sha,signature):
    from PIL import Image
    folder=root/w['id'];folder.mkdir(parents=True,exist_ok=True)
    receipt=folder/'capture.json'
    expected_frames=(w['end_tick']-w['start_tick'])/match.tick_rate*16
    indices=[int(m.group(1)) if (m:=re.search(r'(\d{8})\.tga$',f.name)) else -1 for f in files]
    if not files or indices!=list(range(len(files))) or abs(len(files)-expected_frames)>1:
        diagnostic={**w,'expected_frames':expected_frames,'actual_frames':len(files),
                    'contiguous_indices':indices==list(range(len(files))),'source_sha256':source_sha}
        (folder/'capture-failure.json').write_text(json.dumps(diagnostic,indent=2),encoding='utf-8')
        raise CaptureValidationError(f"Round {w['round']} clip {w['start_tick']}–{w['end_tick']} produced {len(files)} frames; expected approximately {expected_frames:g}. Its timing could not be verified, so it was not graded.")
    frames=[]
    for i,path in enumerate(files):
        # Analyse 8 fps; retain the last frame. Sampling bounds temporal claims.
        if i%w.get('frame_stride',2) and i!=len(files)-1: continue
        with Image.open(path) as im:
            width,height=im.size
            target=folder/f'frame-{i:04d}.jpg'
            im.convert('RGB').save(target,quality=94)
        frames.append({'id':f"{w['id']}:f{i}",'file':target.name,'index':i,
                       'tick':round(w['start_tick']+i*match.tick_rate/16,3),
                       'width':width,'height':height,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
    saved={**w,'version':CAPTURE_VERSION,'match_signature':signature,'source_sha256':source_sha,
           'player_id':p.id,'player_name':p.name,'fps':16,'sample_fps':16/w.get('frame_stride',2),'frames':frames,
           'xray':False,'perspective':'first_person','timing_uncertainty_ticks':math.ceil(match.tick_rate/16),
           'camera_basis':'Rendered demo camera; legacy recordings may lack TrueView client reconstruction.'}
    receipt.write_text(json.dumps(saved,ensure_ascii=False,indent=2),encoding='utf-8')
    (folder/'capture-failure.json').unlink(missing_ok=True)
    # Raw frames are this operation's generated temporary data; keep compact JPEG evidence.
    return saved
