import copy
import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cs2story import visual
from cs2story.visual import reconcile_frame, summarize_window, validate_detections, visual_feedback, attach_visual
from cs2story.visual_capture import capture_plan, fingerprint, _cached_capture
from cs2story.story import build_story, practice_markdown
from cs2story.coach import feedback_sections, validate_feedback
from cs2story.server import app


@pytest.fixture
def receipt():
    return {'id':'r1-t100-200','round':1,'start_tick':100,'end_tick':200,'tick_rate':64,
            'sample_fps':8,'timing_uncertainty_ticks':4,'player_name':'Player'}


def frame(tick=120, index=0):
    return {'id':f'r1-t100-200:f{index}','tick':tick,'file':f'frame-{index:04d}.jpg','width':1920,'height':1080}


def reading(f=None, cross=(.5,.5)):
    f=f or frame()
    return {'frame_id':f['id'],'camera':'first_person','pov_name':'Player','xray':False,'clarity':'clear',
            'crosshair':list(cross),'threats':[{'side':'enemy','body_box':[.46,.42,.55,.8],
                'head_box':[.48,.42,.52,.46],'confidence':'high'}],'note':''}


def measured(receipt,tick=120,index=0,cross=(.5,.56),fire=(180,)):
    f=frame(tick,index);r=reading(f,cross)
    return reconcile_frame(f,r,copy.deepcopy(r),receipt,fire)


@pytest.mark.parametrize('cross,grade', [((.5,.56),'low'),((.5,.3),'high'),((.7,.44),'wide'),((.5,.44),'near_head')])
def test_head_relative_measurement_uses_rendered_reticle(receipt,cross,grade):
    row=measured(receipt,cross=cross)
    assert row['status']=='measured' and row['target']['placement']==grade
    assert row['crosshair']==list(cross)


@pytest.mark.parametrize('change,reason',[
    ({'camera':'third_person'},'camera_not_verified'),({'xray':True},'xray_or_uncertain_overlay'),
    ({'xray':None},'xray_or_uncertain_overlay'),({'clarity':'smoke'},'impaired_or_obstructed_image'),
    ({'clarity':'flash'},'impaired_or_obstructed_image'),({'pov_name':'Other player'},'different_player_camera'),
    ({'crosshair':None},'crosshair_not_resolved'),({'crosshair':[.53,.5]},'crosshair_readers_disagree'),
])
def test_bad_or_disputed_views_never_become_aim_grades(receipt,change,reason):
    a=reading();b=copy.deepcopy(a);b.update(change)
    row=reconcile_frame(frame(),a,b,receipt,[])
    assert row['status']=='unassessable' and row['reason']==reason


@pytest.mark.parametrize('change',[
    {'head_box':None},{'confidence':'medium'},{'side':'friendly'},
    {'side':'unknown'},{'head_box':[.5,.45,.504,.454]},
])
def test_unresolved_or_non_enemy_heads_do_not_grade(receipt,change):
    a=reading();b=copy.deepcopy(a);b['threats'][0].update(change)
    assert reconcile_frame(frame(),a,b,receipt,[])['status']=='unassessable'


def test_multiple_targets_count_threats_without_inventing_aim_priority(receipt):
    a=reading();a['threats'].append({'side':'enemy','body_box':[.7,.4,.8,.8],'head_box':[.73,.4,.77,.44],'confidence':'high'})
    rows=[reconcile_frame(frame(120+i*8,i),a,a,receipt,[]) for i in range(2)]
    assert all(r['visible_enemy_count']==2 and r['status']=='unassessable' for r in rows)
    out=summarize_window(receipt,rows)
    assert [f['kind'] for f in out['findings']]==['multiple_visible_threats']


def test_recoil_and_trigger_uncertainty_are_excluded(receipt):
    for tick in (176,180,184,196,212):
        assert measured(receipt,tick=tick)['prefire'] is False
    assert measured(receipt,tick=172)['prefire'] is True


def test_single_frame_and_nonconsecutive_errors_are_not_a_diagnosis(receipt):
    a=measured(receipt);b=measured(receipt,140,2)
    assert not summarize_window(receipt,[a])['findings']
    assert not summarize_window(receipt,[a,b])['findings']
    b=measured(receipt,128,1)
    assert summarize_window(receipt,[a,b])['findings'][0]['kind']=='placement_low'
    assert summarize_window(receipt,[a,b])['findings'][0]['duration_seconds']==.125
    assert 'does not establish a mistake' in summarize_window(receipt,[a,b])['findings'][0]['text']


def test_switching_to_a_different_enemy_does_not_form_an_error_streak(receipt):
    a=measured(receipt);b=measured(receipt,128,1)
    b['target']['body_box']=[.1,.1,.2,.3]
    assert not summarize_window(receipt,[a,b])['findings']


def test_small_correction_reversal_requires_same_target_and_prefire(receipt):
    rows=[measured(receipt,120+i*8,i,cross=(x,.44)) for i,x in enumerate((.42,.58,.42))]
    assert 'correction_reversal' in [f['kind'] for f in summarize_window(receipt,rows)['findings']]
    rows[1]['prefire']=False
    assert 'correction_reversal' not in [f['kind'] for f in summarize_window(receipt,rows)['findings']]


@pytest.mark.parametrize('bad',[
    {'frames':[]}, {'frames':[reading(),reading()]},
    {'frames':[dict(reading(),frame_id='invented')]},
    {'frames':[dict(reading(),crosshair=[float('nan'),.5])]},
    {'frames':[dict(reading(),camera='normal')]},
])
def test_detector_identity_and_geometry_contract(bad):
    with pytest.raises(ValueError):validate_detections(bad,[frame()])


def test_head_cannot_be_outside_its_body():
    row=reading();row['threats'][0]['head_box']=[.8,.1,.9,.2]
    with pytest.raises(ValueError,match='outside'):validate_detections({'frames':[row]},[frame()])


def make_review(match,receipt):
    p=match.players[0]
    w=summarize_window(receipt,[measured(receipt),measured(receipt,128,1)])
    return {'version':visual.VERSION,'match_signature':fingerprint(match),'player_id':p.id,
        'player_name':p.name,'windows':[w],'method':{'limits':[],'perspective':'Test frames','grade':'Test separation'}}


def test_visual_findings_replace_drills_and_enter_coaching_citations(match,receipt):
    review=make_review(match,receipt)
    assert visual_feedback(review)['placement_assessment'] == 'context_review_needed'
    report=build_story(match,match.players[0].id)
    e=report['feedback']['overall'][0]
    e.update(narrative=[{'text':'Old text'}],coaching_contract='practice_v1',sentence_review={})
    attach_visual(report,review)
    assert 'narrative' not in e and 'coaching_contract' not in e
    assert e['mechanics_analysis']['practice_plan'][0]['basis']=='reviewed_visual_evidence'
    assert '20 peeks' in e['mechanics_analysis']['practice_plan'][0]['steps']
    sections,_=feedback_sections([e])
    s=next(iter(sections.values()))
    assert s['required_visual_fact_ids']
    ids={f['id'] for f in s['facts']}
    assert set(s['required_visual_fact_ids'])<=ids
    assert all(ref in report['evidence'] for f in e['visual_analysis']['facts'] for ref in f['evidence_ids'])
    assert 'Visual review' in '\n'.join(practice_markdown(e))


def test_coaching_cannot_skip_visual_finding(monkeypatch):
    monkeypatch.setattr('cs2story.coach.validate_passage',lambda s,c:c)
    section={'contract_version':2,'required_visual_fact_ids':['visual:f']}
    with pytest.raises(ValueError,match='reviewed visible'):
        validate_feedback(section,[{'text':'Practise 20 peeks.','fact_ids':['other']}])
    assert validate_feedback(section,[{'text':'Your crosshair was low.','fact_ids':['visual:f']}])


def test_capture_cache_rejects_changed_pixels(tmp_path):
    raw=b'original';p=tmp_path/'frame-0000.jpg';p.write_bytes(raw)
    from cs2story.visual_capture import CAPTURE_VERSION
    data={'source_sha256':'abc','version':CAPTURE_VERSION,'frames':[{'file':p.name,'sha256':hashlib.sha256(raw).hexdigest()}]}
    (tmp_path/'capture.json').write_text(json.dumps(data))
    assert _cached_capture(tmp_path,'abc')
    assert _cached_capture(tmp_path,'wrong') is None
    p.write_bytes(b'changed')
    assert _cached_capture(tmp_path,'abc') is None


def test_fingerprint_ignores_filename_but_binds_source_and_events(match):
    before=fingerprint(match);match.source='renamed.dem'
    assert fingerprint(match)==before
    match.extraction['demo_sha256']='new demo'
    assert fingerprint(match)!=before


def test_web_requires_original_and_rejects_unsafe_frame_paths():
    with TestClient(app) as client:
        data=client.post('/api/sample').json();p=data['players'][0]['id']
        assert not data['visual_source_available']
        result=client.post('/api/visual/jobs',json={'match_id':data['match_id'],'player':p})
        assert result.status_code==400 and 'original .dem' in result.json()['detail']
        assert client.post('/api/story',json={'match_id':data['match_id'],'player':p,'visual_review':True}).status_code==400
        assert client.get('/api/visual/jobs/missing').status_code==404
        assert client.get('/api/visual/frame/nope/123/r1-t1-2/frame-0000.jpg').status_code==404
        assert client.get('/api/visual/config').status_code==200


def test_capture_plan_covers_firing_and_stops_at_death(match):
    p,windows=capture_plan(match,match.players[0].id)
    for w in windows:
        r=next(r for r in match.rounds if r.number==w['round'])
        deaths=[e.tick for e in r.events if e.kind=='player_death' and e.target==p.id]
        assert w['start_tick']>=r.live_tick
        assert w['end_tick']<=min(deaths,default=r.end_tick or r.observed_until)
        assert w['end_tick']-w['start_tick']<=4*match.tick_rate


def test_completed_cache_checks_scope_and_match_binding(match,tmp_path,monkeypatch):
    monkeypatch.setattr(visual,'STORE',tmp_path)
    p,plan=capture_plan(match,match.players[0].id)
    root=tmp_path/fingerprint(match)/p.id;root.mkdir(parents=True)
    review={'version':visual.VERSION,'measurement_version':visual.MEASUREMENT_VERSION,'match_signature':fingerprint(match),'player_id':p.id,
            'windows':[{'id':w['id']} for w in plan]}
    monkeypatch.setattr(visual,'_cached_capture',lambda *args:True)
    (root/'review.json').write_text(json.dumps(review))
    assert visual.load_visual(match,p.id)
    review['match_signature']='another recording';(root/'review.json').write_text(json.dumps(review))
    assert visual.load_visual(match,p.id) is None


def test_visual_job_reuses_complete_review_without_model_or_capture(match,monkeypatch):
    from cs2story.server import remember
    monkeypatch.setattr(visual,'load_visual',lambda *args,**kwargs:{'reviewed_windows':4,'planned_windows':4})
    monkeypatch.setattr(visual,'analyse_visual',lambda *a,**k:pytest.fail('Cached review must not call model'))
    with TestClient(app) as client:
        data=remember(match)
        job=client.post('/api/visual/jobs',json={'match_id':data['match_id'],'player':match.players[0].id}).json()
        assert job['status']=='complete' and job['completed']==4
        assert client.get('/api/visual/jobs/'+job['id']).json()['status']=='complete'


@pytest.mark.parametrize('change',[
    {'active_weapon_name':'Karambit'},{'active_weapon_name':'Smoke Grenade'},
    {'is_in_reload':True},{'active_weapon_ammo':0},{'is_alive':False},
    {'next_attack_time':101.0},{'next_attack_time':None},{'game_time':None},
    {'needs_bolt_action':True},{'looking_at_weapon':True},
])
def test_native_attack_bracket_excludes_draw_bolt_knife_and_missing_state(receipt,change):
    from cs2story.visual_state import apply_attack_state
    valid={'active_weapon_name':'AK-47','active_weapon_ammo':30,'is_alive':True,
           'is_in_reload':False,'game_time':100.0,'next_attack_time':99.0,
           'needs_bolt_action':False,'looking_at_weapon':False}
    states={t:dict(valid) for t in range(116,125)}
    assert apply_attack_state(measured(receipt),states,receipt)['status']=='measured'
    states[120].update(change)
    result=apply_attack_state(measured(receipt),states,receipt)
    assert result['status']=='unassessable' and not result['prefire']
    assert result['visible_enemy_count']==1


def test_native_attack_state_requires_every_tick_and_same_gun(receipt):
    from cs2story.visual_state import apply_attack_state
    valid={'active_weapon_name':'AK-47','active_weapon_ammo':30,'is_alive':True,
           'is_in_reload':False,'game_time':100.0,'next_attack_time':99.0,
           'needs_bolt_action':False,'looking_at_weapon':False}
    states={t:dict(valid) for t in range(116,125)}
    del states[119]
    assert apply_attack_state(measured(receipt),states,receipt)['status']=='unassessable'
    states[119]={**valid,'active_weapon_name':'M4A1-S'}
    assert apply_attack_state(measured(receipt),states,receipt)['status']=='unassessable'


def test_no_shot_is_not_described_as_before_a_shot(receipt):
    row=measured(receipt,fire=())
    assert row['prefire'] and not row['shot_follows']
    out=summarize_window(receipt,[row,measured(receipt,128,1,fire=())])
    assert 'before firing' not in out['findings'][0]['text']


def test_capture_rejects_excess_frames_and_keeps_diagnostics(tmp_path):
    from types import SimpleNamespace
    from cs2story.visual_capture import _save_capture, CaptureValidationError
    w={'id':'r14-t68587-68698','round':14,'start_tick':68587,'end_tick':68698}
    files=[tmp_path/f'movie{i:08d}.tga' for i in range(70)]
    with pytest.raises(CaptureValidationError,match='expected approximately 27.75'):
        _save_capture(tmp_path,w,files,SimpleNamespace(tick_rate=64),None,'sha','signature')
    folder=tmp_path/w['id']
    assert not (folder/'capture.json').exists()
    assert json.loads((folder/'capture-failure.json').read_text())['actual_frames']==70


def test_batch_saves_valid_clips_after_rejected_clip(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from PIL import Image
    from cs2story import visual_capture as capture
    windows=[{'id':f'r1-t{n*64}-{(n+1)*64}','round':1,'start_tick':n*64,'end_tick':(n+1)*64} for n in range(2)]
    def run(args):
        config=json.loads(Path(args[args.index('--config-file')+1]).read_text())
        for i,count in enumerate([30,16]):
            folder=Path(config['outputFolderPath'])/f'{i+1}-sequence';folder.mkdir()
            for n in range(count):Image.new('RGB',(8,8)).save(folder/f'movie{n:08d}.tga')
        return 'renderer finished'
    monkeypatch.setattr(capture,'_run',run)
    saved,failed=capture._record_batch(windows,tmp_path/'test.dem',tmp_path,SimpleNamespace(tick_rate=64),SimpleNamespace(id='123',name='Player'),'sha','signature')
    assert list(saved)==[windows[1]['id']]
    assert len(failed)==1 and failed[0][0]==windows[0]
    assert (tmp_path/windows[1]['id']/'capture.json').is_file()


@pytest.mark.parametrize('recovers',[True,False])
def test_capture_retries_only_failed_clip_once(match,tmp_path,monkeypatch,recovers):
    from types import SimpleNamespace
    from cs2story import visual_capture as capture
    demo=tmp_path/'test.dem';demo.write_bytes(b'demo')
    match.extraction['demo_sha256']=hashlib.sha256(b'demo').hexdigest()
    p=SimpleNamespace(id='123',name='Player')
    windows=[{'id':f'r1-t{n*64}-{(n+1)*64}','round':1,'start_tick':n*64,'end_tick':(n+1)*64} for n in range(3)]
    monkeypatch.setattr(capture,'STORE',tmp_path/'store')
    monkeypatch.setattr(capture,'select',lambda *a,**k:[p])
    monkeypatch.setattr(capture,'availability',lambda:{'available':True})
    monkeypatch.setattr(capture,'_run',lambda *a,**k:'')
    monkeypatch.setattr(capture.subprocess,'run',lambda *a,**k:SimpleNamespace(stdout=b''))
    calls=[]
    def batch(items,*args):
        calls.append([w['id'] for w in items])
        if len(calls)==1:return {w['id']:w for w in items[1:]},[(items[0],'Timing mismatch')]
        return ({items[0]['id']:items[0]},[]) if recovers else ({},[(items[0],'Timing mismatch')])
    monkeypatch.setattr(capture,'_record_batch',batch)
    if recovers:
        _,saved=capture._render_windows(match,demo,p.id,plan=windows)
        assert saved==windows
    else:
        with pytest.raises(capture.CaptureValidationError,match='2 of 3 clips are saved'):
            capture._render_windows(match,demo,p.id,plan=windows)
    assert calls==[[w['id'] for w in windows],[windows[0]['id']]]
