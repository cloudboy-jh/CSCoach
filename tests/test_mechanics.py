import math

import pytest

from cs2story.models import Event, Sample
from cs2story.mechanics import round_encounters, mechanics_feedback, yaw_offset
from cs2story.movement import movement_feedback, movement_report
from cs2story.coach import feedback_sections, validate_feedback
from cs2story.story import build_story


def combat(match):
    r = match.rounds[0]
    r.live_tick = 1000
    r.events = [Event(id='hit', tick=1100, kind='player_hurt', actor='1', target='3',
                      actor_side=2, target_side=3, weapon='ak47', damage=30)]
    r.samples = []
    r.movement_samples = [Sample(id=f's:{t}:{pid}', tick=t, player=pid, side=side,
        alive=True, weapon='ak47', xyz=xyz, view_angles=(0, 20*(1100-t)/16 if pid=='1' else 180))
        for t in range(1084,1101) for pid,side,xyz in [('1',2,(0,0,0)),('3',3,(100,0,0))]]
    return r


def test_wrapped_yaw_and_invalid_geometry():
    a = Sample(id='a',tick=1,player='1',side=2,alive=True,xyz=(0,0,0),view_angles=(0,179))
    b = a.model_copy(update={'xyz':(-100,-1.7455,0)})
    assert yaw_offset(a,b) == pytest.approx(2,abs=.001)
    assert yaw_offset(a,a) is None
    a.view_angles=(0,math.nan)
    assert yaw_offset(a,b) is None


def test_paired_aim_geometry_produces_concrete_preaim_drill(match):
    r=combat(match)
    result=mechanics_feedback(round_encounters(match,r,'1'),movement_feedback([],'test'),'test')
    row=result['encounters'][0]
    assert row['initial_yaw_error_degrees']==20
    assert row['contact_yaw_error_degrees']==0
    assert row['window']['available_ticks']==17
    drill=result['practice_plan'][0]
    assert drill['kind']=='preaim' and '20 repetitions' in drill['steps'] and '16/20' in drill['target']
    assert result['coverage']['visible_target_rating']=='not_available'


@pytest.mark.parametrize('change',['gap','dead','friendly','invalid','freeze','postround','disconnect'])
def test_incomplete_or_ineligible_contact_does_not_become_aim_diagnosis(match,change):
    r=combat(match)
    if change=='gap': r.movement_samples.pop(5)
    if change=='dead': r.movement_samples[-1].alive=False
    if change=='friendly': r.events[0].target_side=2
    if change=='invalid': r.movement_samples[0].view_angles=(0,math.nan)
    if change=='freeze': r.live_tick=1110
    if change=='postround': r.end_tick=1099
    if change=='disconnect': r.events.append(Event(id='bye',tick=1090,kind='player_disconnect',actor='1'))
    rows=round_encounters(match,r,'1')
    assert not any(e['alignment_status']=='measured' for e in rows)
    result=mechanics_feedback(rows,movement_feedback([],'test'),'test')
    assert all(d['basis']=='scenario_practice' for d in result['practice_plan'])


def test_damage_death_duplicates_are_not_repeated_encounters(match):
    r=combat(match)
    r.events.extend([r.events[0].model_copy(update={'id':'hit2','tick':1101}),
                     r.events[0].model_copy(update={'id':'kill','tick':1101,'kind':'player_death'})])
    assert len(round_encounters(match,r,'1'))==1


def test_turning_toward_attacker_behind_does_not_select_preaim(match):
    r=combat(match)
    r.events[0]=r.events[0].model_copy(update={'actor':'3','target':'1','actor_side':3,'target_side':2})
    for s in r.movement_samples:
        if s.player=='1': s.view_angles=(0,75+80*(1100-s.tick)/16)
    result=mechanics_feedback(round_encounters(match,r,'1'),movement_feedback([],'test'),'test')
    assert result['encounters'][0]['alignment_reduction_degrees']==80
    assert result['practice_plan'][0]['kind']=='micro'
    assert result['practice_plan'][0]['basis']=='scenario_practice'


def test_pressure_drill_uses_enemy_damage_not_nearby_teammates(match):
    r=combat(match)
    r.events=[Event(id=f'hit:{i}',tick=1100+i,kind='player_hurt',actor=p,target='1',
                    actor_side=3,target_side=2,weapon='ak47',damage=10) for i,p in enumerate(['3','4'])]
    result=mechanics_feedback(round_encounters(match,r,'1'),movement_feedback([],'test'),'test')
    assert result['practice_plan'][0]['kind']=='isolation'
    assert {'hit:0','hit:1'} <= set(result['practice_plan'][0]['evidence_ids'])


def test_practice_survives_sparse_input_and_evidence_resolves(match):
    r=combat(match)
    r.movement_samples=r.movement_samples[-2:]
    report=build_story(match,player='1')
    entries=[e for e in report['feedback']['rounds'] if e['subject_type']=='player']
    first=entries[0]
    drill=first['mechanics_analysis']['practice_plan'][0]
    assert drill['kind']=='micro' and drill['basis']=='scenario_practice'
    section=feedback_sections([first])[0]['player:1']
    assert any(f['id']==drill['id'] for f in section['facts'])
    for e in entries+report['feedback']['overall']:
        assert all(ref in report['evidence'] for f in e['analysis_facts'] for ref in f['evidence_ids'])
    local=movement_report(match,'1')
    assert local['entry']['mechanics_analysis']['practice_plan']
    assert all(ref in local['evidence'] for f in local['entry']['mechanics_analysis']['facts'] for ref in f['evidence_ids'])


def test_playback_question_alone_fails_new_coaching_contract(match):
    combat(match)
    report=build_story(match,player='1')
    entry=next(e for e in report['feedback']['rounds'] if e['subject_type']=='player')
    section=feedback_sections([entry])[0]['player:1']
    section['contract_version']=2
    candidate={'sentences':[{'text':'Review your crosshair placement before choosing a drill.',
                            'phase':'feedback','fact_ids':[section['practice_plan'][0]['id']]}]}
    with pytest.raises(ValueError,match='exercise and repetition'):
        validate_feedback(section,candidate)
    candidate['sentences'][0]['text']='Practice 20 pre-aim peeks; aim for 16/20 first-shot hits.'
    assert validate_feedback(section,candidate)
