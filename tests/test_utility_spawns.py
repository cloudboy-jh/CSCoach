import pytest
from cs2story.models import Event, Sample
from cs2story.utility_spawns import spawn_context, spawn_catalog


def setup_spawn(match, delay=28):
    r=match.rounds[0];r.live_tick=1000;match.tick_rate=64;match.map_name='de_mirage'
    e=Event(id='spawnthrow',tick=1000+delay,kind='grenade_thrown',actor='1',actor_side=2,weapon='smokegrenade')
    r.events=[e]
    r.samples=[Sample(id='start',tick=1000,player='1',side=2,alive=True,xyz=(1216,-115,-163.96875),airborne=False,duck_amount=0,weapon='Smoke Grenade'),
               Sample(id='release',tick=e.tick,player='1',side=2,alive=True,xyz=(1211,-116,-124),airborne=True,duck_amount=0,weapon='Smoke Grenade')]
    own={'weapon':'smokegrenade','side':2,'landing':{'position':(-1212,-600,-166),'tick':1527,'flight_seconds':7.797},'controls':None}
    return r,e,own


def test_early_spawn_smoke_is_measured_from_round_start(match):
    r,e,own=setup_spawn(match)
    result=spawn_context(match,r,e,own,'SnipersNest')
    assert result['recipe']['source_spawn_number']==4
    assert result['release_seconds']==.438
    assert result['detonation_seconds']==8.234
    assert result['status']=='early_spawn_release_to_target'
    assert result['variant_match']=='not_asserted'
    assert 'Keep the early' in result['coaching']
    assert 'full sightline coverage is not measured' in result['timing_basis']


@pytest.mark.parametrize('change',['wrong_map','wrong_side','wrong_floor','later_snapshot','moved_spawn','unknown_posture'])
def test_spawn_eligibility_rejects_unsupported_positions(match,change):
    r,e,own=setup_spawn(match)
    if change=='wrong_map':match.map_name='de_nuke'
    if change=='wrong_side':e.actor_side=3
    if change=='wrong_floor':r.samples[0].xyz=(1216,-115,-100)
    if change=='later_snapshot':r.samples[0].tick+=1
    if change=='moved_spawn':r.samples[0].xyz=(1220,-115,-163.96875)
    if change=='unknown_posture':r.samples[0].airborne=None
    result=spawn_context(match,r,e,own,'SnipersNest')
    assert not result['early_spawn_release'] and result['recipe'] is None


def test_delayed_release_or_travel_is_not_instant(match):
    r,e,own=setup_spawn(match,delay=640)
    assert not spawn_context(match,r,e,own,'SnipersNest')['early_spawn_release']
    r,e,own=setup_spawn(match)
    r.samples[1].xyz=(1250,-115,-124)
    assert not spawn_context(match,r,e,own,'SnipersNest')['early_spawn_release']


def test_spawn_does_not_establish_destination_or_success(match):
    r,e,own=setup_spawn(match)
    result=spawn_context(match,r,e,own,'Market')
    assert result['early_spawn_release']
    assert result['status']!='early_spawn_release_to_target'
    assert 'verify where' in result['coaching']


def test_all_ten_spawns_have_separate_positions_and_tutorials():
    rows=spawn_catalog()['spawns']
    assert len(rows)==10
    assert len({tuple(r['console_eye_position']) for r in rows})==10
    assert all(r['source_url'] and r['practice_angles'] and r['steps'] for r in rows)


def test_visual_review_protects_instant_throw_from_shorter_flight(match,monkeypatch):
    import cs2story.utility_replay as replay
    r,e,own=setup_spawn(match)
    monkeypatch.setattr(replay,'load_details',lambda m:{'throws':{e.id:own}})
    monkeypatch.setattr(replay,'load_throw_capture',lambda *a:None)
    monkeypatch.setattr(replay,'landing_area',lambda *a:'SnipersNest')
    rows=replay.visual_comparisons(match,'1',[{'cards':[{'throw_ids':[e.id],'family':'smoke','label':'Smoke'}]}])
    assert rows[0]['alternative'] is None
    assert rows[0]['spawn_tutorial']['source_spawn_number']==4
    assert rows[0]['verdict']=='keep_opening_timing'
    assert 'covered sooner' not in rows[0]['coaching']


def test_narrative_keeps_early_spawn_context(match):
    from cs2story.utility import round_utility
    r,e,own=setup_spawn(match)
    rows,_=round_utility(match,r,'1')
    card=next(c for row in rows for c in row['cards'] if e.id in c['throw_ids'])
    assert 'Preserve the early spawn release' in card['coaching']['alternative']
    assert card['pro_comparison']['examples']==[]
    assert any('start' in row['evidence_ids'] for row in rows)
