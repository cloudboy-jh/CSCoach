import json
from pathlib import Path

import pytest

from cs2story.models import Event, Sample
from cs2story.movement import PROFILE, round_movement, movement_feedback, summarize
from cs2story.story import build_story
from cs2story.coach import feedback_sections


def encounter(match, gun='ak47', v=100):
    r = match.rounds[0]
    r.events = [Event(id='shot:1', tick=1100, kind='weapon_fire', actor='1', weapon=gun)]
    r.samples = []
    r.movement_samples = [Sample(id=f's:{t}:1', tick=t, player='1', side=2, alive=True,
        weapon=gun, velocity=(v, 0, 0), airborne=False, duck_amount=0,
        scoped=False, reloading=False, move_type=2) for t in range(1080, 1114)]
    r.live_tick = 1000
    return r


@pytest.mark.parametrize('gun,v,status,cutoff', [('ak47',100,'above_reference',73.1),
    ('m4a1',75,'timing_sensitive',76.5), ('m4a1_silencer',60,'below_reference',76.5),
    ('awp',100,'unresolved',None), ('mp9',100,'unresolved',None)])
def test_weapon_criteria(match, gun, v, status, cutoff):
    r=encounter(match,gun,v)
    row=round_movement(match,r,'1')[0]
    assert row['status']==status and row['reference_speed']==cutoff


def test_scoped_speed_and_weapon_alias(match):
    r=encounter(match,'aug',60)
    for s in r.movement_samples: s.scoped=True
    row=round_movement(match,r,'1')[0]
    assert row['reference_speed']==51 and row['status']=='above_reference'
    r=encounter(match)
    for s in r.movement_samples: s.weapon='AK-47'
    assert round_movement(match,r,'1')[0]['status']=='above_reference'


@pytest.mark.parametrize('field,value,reason', [('airborne',True,'airborne_or_recent_landing'),
    ('duck_amount',.1,'crouched_or_transitioning'), ('reloading',True,'reload_transition'),
    ('airborne',None,'missing_weapon_or_movement_state'), ('weapon','m4a1','weapon_changed_or_unresolved'),
    ('velocity',(float('nan'),0,0),'missing_tick_or_velocity'), ('alive',False,'life_boundary'),
    ('velocity',(10,0,20),'vertical_motion'), ('scoped',True,'scope_transition'),
    ('move_type',9,'ladder_or_nonwalking_mode'), ('move_type',None,'missing_movement_mode')])
def test_states_fail_closed(match,field,value,reason):
    r=encounter(match)
    setattr(next(s for s in r.movement_samples if s.tick==1097),field,value)
    row=round_movement(match,r,'1')[0]
    assert row['status']=='unresolved' and row['reason']==reason


def test_missing_tick_and_subtick_crossing_are_not_faults(match):
    r=encounter(match)
    r.movement_samples=[s for s in r.movement_samples if s.tick!=1099]
    assert round_movement(match,r,'1')[0]['status']=='unresolved'
    r=encounter(match)
    next(s for s in r.movement_samples if s.tick==1101).velocity=(20,0,0)
    row=round_movement(match,r,'1')[0]
    assert row['status']=='timing_sensitive' and row['observed_slowdown'] is None


def test_slowdown_interval_has_both_source_endpoints(match):
    r=encounter(match)
    for s in r.movement_samples:
        if s.tick>=1104: s.velocity=(0,0,0)
    row=round_movement(match,r,'1')[0]
    assert row['observed_slowdown']=={'from_tick':1103,'to_tick':1104,'after_shot_ms':[46.88,62.5]}
    assert {'s:1103:1','s:1104:1'} <= set(row['evidence_ids'])
    r.movement_samples=[s for s in r.movement_samples if s.tick!=1102]
    assert round_movement(match,r,'1')[0]['observed_slowdown'] is None


def test_spray_grouping_death_postround_and_utility(match):
    r=encounter(match)
    for i,t in enumerate([1105,1110,1200,2200]):
        r.events.append(Event(id=f'shot:{i+2}',tick=t,kind='weapon_fire',actor='1',weapon='ak47'))
    r.events.append(Event(id='nade',tick=1102,kind='weapon_fire',actor='1',weapon='flashbang'))
    r.events.append(Event(id='death',tick=1210,kind='player_death',target='1'))
    rows=round_movement(match,r,'1')
    assert len(rows)==4 and sum(r['first_in_burst'] for r in rows)==2
    assert rows[0]['burst_id']==rows[2]['burst_id']!=rows[3]['burst_id']


def test_recurring_pattern_requires_independent_combat_linked_openings(match):
    r=encounter(match)
    row=round_movement(match,r,'1')[0]
    rows=[{**row,'id':f'm:{i}','round':1+i%2,'burst_id':f'shot:{i}','nearby_combat_ids':['enemy']} for i in range(5)]
    patterns=summarize(rows)['patterns']
    assert patterns[0]['above']==5 and patterns[0]['eligible']==5
    assert '27/30' in patterns[0]['target'] and '30 standing' in patterns[0]['practice']
    for changed in [[{**x,'first_in_burst':i==0} for i,x in enumerate(rows)],
                    [{**x,'nearby_combat_ids':[]} for x in rows],
                    [{**x,'round':1} for x in rows], rows[:2],
                    [{**x,'status':'timing_sensitive'} for x in rows]]:
        assert not summarize(changed)['patterns']


def test_report_and_analyst_packet_resolve_evidence_and_limits(match):
    encounter(match)
    report=build_story(match,player='1')
    entries=[e for e in report['feedback']['overall'] if e['subject_type']=='player']
    section=feedback_sections(entries)[0]['player:1']
    assert section['movement_method']['profile']['source']==PROFILE['source']
    assert section['movement_method']['playback_status']=='not_reviewed'
    assert any(f['kind']=='movement_at_shot' for f in section['facts'] if 'kind' in f)
    assert all(ref in report['evidence'] for f in section['facts'] for ref in f['evidence_ids'])
    assert report['evidence']['s:1099:1']['velocity']==(100,0,0)


def test_legacy_sparse_input_is_not_silently_upgraded(match):
    r=encounter(match)
    r.samples=[s for s in r.movement_samples if s.tick==1100]
    r.movement_samples=[]
    row=round_movement(match,r,'1')[0]
    assert row['status']=='unresolved'
    assert row['review_window']['available_ticks']==1


def test_local_endpoint_never_needs_model_generation(match, monkeypatch):
    from fastapi.testclient import TestClient
    from cs2story.server import app, remember
    encounter(match)
    def forbidden(*args, **kwargs): raise AssertionError('Movement must not call a model')
    monkeypatch.setattr('cs2story.writer._send',forbidden)
    with TestClient(app) as client:
        mid=remember(match)['match_id']
        response=client.post('/api/movement',json={'match_id':mid,'player':'1'})
        assert response.status_code==200
        result=response.json()
        assert result['entry']['movement_analysis']['summary']['above_openings']==1
        assert 's:1099:1' in result['evidence']
        assert client.post('/api/movement',json={'match_id':mid,'player':'unknown'}).status_code==400
        assert client.post('/api/movement',json={'match_id':'absent','player':'1'}).status_code==404


@pytest.mark.integration
def test_real_fixture_dense_window():
    path=Path(__file__).parents[1]/'data/vitality-vs-spirit-m2-nuke.dem'
    if not path.exists(): pytest.skip('Professional fixture absent')
    from cs2story.parser import parse_demo
    m=parse_demo(path)
    pid=next(p.id for p in m.players if p.name=='ZywOo')
    rows=[s for r in m.rounds for s in round_movement(m,r,pid)]
    assert rows and any(s['status']=='below_reference' for s in rows)
    assert any(s['review_window']['available_ticks']==s['review_window']['requested_ticks'] for s in rows)
    evidence={x.id for r in m.rounds for x in [*r.events,*r.samples,*r.movement_samples]}
    assert all(ref in evidence for s in rows for ref in s['evidence_ids'])
