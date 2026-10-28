from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cs2story.models import Event, Sample
from cs2story.utility import family, grenade_weapon, match_lineups, round_utility, utility_report, utility_library, REFERENCE, MAPS


def scenario(match, inventory=None):
    r = match.rounds[0]
    match.rounds = [r]
    r.start_tick, r.live_tick, r.end_tick, r.observed_until, r.boundary_tick = 900, 1000, 4000, 4100, 4200
    r.events = [Event(id='hit', tick=2000, kind='player_hurt', actor='3', target='1', actor_side=3,
                      target_side=2, weapon='ak47', damage=30, target_place='Outside', health=70)]
    r.samples = [Sample(id='decision', tick=1872, player='1', side=2, alive=True, place='Outside',
                        inventory=inventory if inventory is not None else ['Smoke Grenade','Flashbang','High Explosive Grenade','Molotov','Decoy Grenade']),
                 Sample(id='contact', tick=2000, player='1', side=2, alive=True, place='Outside')]
    r.movement_samples = []
    return r


def test_all_families_have_conditional_options_without_decoys(match):
    r = scenario(match)
    rows, coverage = round_utility(match,r,'1')
    assert coverage == {'combat_sequences':1,'inventory_assessable':1}
    assert {c['family'] for c in rows[0]['cards']} == {'smoke','flash','he','fire'}
    assert all(c['status']=='held_option' and c['coaching']['status']=='conditional_review' for c in rows[0]['cards'])
    assert rows[0]['contact_tick']==2000 and rows[0]['inventory']['tick']==1872
    assert 'decision' in rows[0]['evidence_ids']
    assert family('Decoy Grenade') is None


@pytest.mark.parametrize('change',['missing','stale','future','dead','round_start_only'])
def test_inventory_must_be_recent_alive_and_before_decision(match,change):
    r=scenario(match);s=r.samples[0]
    if change=='missing': s.inventory=None
    if change=='stale': s.tick=1800
    if change=='future': s.tick=1873
    if change=='dead': s.alive=False
    if change=='round_start_only': s.tick=1000
    rows,c=round_utility(match,r,'1')
    assert c['inventory_assessable']==0
    assert not rows[0]['cards']


def test_native_throw_is_counted_once_not_fire_or_detonation(match):
    r=scenario(match)
    r.events += [Event(id='throw',tick=1900,kind='grenade_thrown',actor='1',actor_side=2,weapon='hegrenade'),
                 Event(id='fire',tick=1900,kind='weapon_fire',actor='1',weapon='hegrenade'),
                 Event(id='burst',tick=1990,kind='hegrenade_detonate',actor='1')]
    report=utility_report(match,'1')
    assert report['summary']['he']=={'throws':1,'held_options':0}
    assert report['summary']['flash']['held_options']==1
    assert len(report['sequences'])==1


def test_damage_separates_enemy_friendly_unknown_and_after_death(match):
    r=scenario(match)
    r.events += [Event(id='throw',tick=1900,kind='grenade_thrown',actor='1',actor_side=2,weapon='molotov'),
                 Event(id='death',tick=2020,kind='player_death',actor='3',target='1',actor_side=3,target_side=2,weapon='ak47')]
    for i,(target,side,damage) in enumerate([('3',3,21),('2',2,5),('1',2,2),('4',None,3)]):
        r.events.append(Event(id=f'burn{i}',tick=2050+i,kind='player_hurt',actor='1',target=target,actor_side=2,target_side=side,weapon='inferno',damage=damage))
    r.events.append(Event(id='cleanup',tick=4001,kind='player_hurt',actor='1',target='3',actor_side=2,target_side=3,weapon='inferno',damage=80))
    rows,_=round_utility(match,r,'1')
    fire=next(c for c in rows[0]['cards'] if c['family']=='fire')
    assert fire['damage']=={'enemy':21,'friendly':5,'self':2,'unknown':3}
    assert next(e for e in rows[0]['timeline'] if e['evidence_id']=='burn0')['phase']=='after_death'
    assert 'cleanup' not in rows[0]['evidence_ids']


def test_blinds_are_records_not_summed_or_attributed_to_one_throw(match):
    r=scenario(match)
    r.events += [Event(id=f't{i}',tick=1800+i*20,kind='grenade_thrown',actor='1',actor_side=2,weapon='flashbang') for i in range(2)]
    r.events += [Event(id='b1',tick=1920,kind='player_blind',actor='1',target='3',actor_side=2,target_side=3,duration=2.3),
                 Event(id='b2',tick=1921,kind='player_blind',actor='1',target='2',actor_side=2,target_side=2,duration=None)]
    rows,_=round_utility(match,r,'1')
    flash=next(c for c in rows[0]['cards'] if c['family']=='flash')
    assert len(flash['throw_ids'])==2
    assert [b['relation'] for b in flash['blinds']]==['enemy','friendly']
    assert flash['blinds'][1]['seconds'] is None


def test_missing_blind_stream_is_not_reported_as_ineffective_flash(match):
    r=scenario(match)
    match.extraction['available_events']=['grenade_thrown','player_hurt']
    r.events.append(Event(id='flash',tick=1800,kind='grenade_thrown',actor='1',weapon='flashbang'))
    rows,_=round_utility(match,r,'1')
    flash=next(c for c in rows[0]['cards'] if c['family']=='flash')
    assert 'blind events are unavailable' in flash['observation']


def test_death_freeze_and_decoys_are_not_opportunities(match):
    r=scenario(match)
    r.events=[Event(id='dead',tick=1500,kind='player_death',actor='3',target='1',actor_side=3,target_side=2,weapon='ak47'),
              Event(id='ghost',tick=1900,kind='grenade_thrown',actor='1',weapon='smokegrenade'),
              Event(id='decoy',tick=1100,kind='grenade_thrown',actor='1',weapon='decoy'),
              Event(id='freeze',tick=950,kind='grenade_thrown',actor='1',weapon='hegrenade')]
    rows,_=round_utility(match,r,'1')
    assert len(rows)==1 and not rows[0]['cards']
    r.live_tick=None
    assert round_utility(match,r,'1')[0]==[]


def test_report_evidence_resolves_and_map_catalog_does_not_leak(match):
    scenario(match)
    report=utility_report(match,'Vela')
    assert len(report['reference']['lineups']) == 7
    assert all(l['map'] == 'de_mirage' for l in report['reference']['lineups'])
    assert all(ref in report['evidence'] for row in report['sequences'] for ref in row['evidence_ids'])
    match.map_name='de_nuke'
    report=utility_report(match,'1')
    assert len(report['reference']['lineups'])==8
    assert all(l['validation']=='source_inspected_not_rethrown' for l in REFERENCE['lineups'])
    with pytest.raises(ValueError): utility_report(match,'Not in roster')
    match.map_name = 'de_unknown'
    assert not utility_report(match, '1')['reference']['lineups']


def lineup_anchor(recipe_id='nuke-ct-inc-dark'):
    l = next(l for l in REFERENCE['lineups'] if l['id']==recipe_id)
    x,y,z = l['position']
    return Sample(id='setup',tick=1872,player='1',side=l['side'],alive=True,
                  xyz=(x,y,z-64),place=l['origin_places'][0],inventory=[l['weapon']])


def test_incendiary_recipe_uses_exact_variant_and_retrospective_context():
    s=lineup_anchor()
    check=match_lineups('de_nuke','fire',s,{'incgrenade'},['BombsiteB'],True)
    assert [m['lineup_id'] for m in check['matches']]==['nuke-ct-inc-dark']
    m=check['matches'][0]
    assert m['anchor_id']=='setup' and m['horizontal_units']==0
    assert 'hindsight' in m['reason'] and 'safety are unassessed' in m['reason']
    assert not match_lineups('de_nuke','fire',s,{'molotov'},['BombsiteB'],True)['matches']
    assert grenade_weapon('Incendiary Grenade')=='incgrenade'
    assert grenade_weapon('weapon_molotov')=='molotov'
    assert grenade_weapon('inferno') is None


@pytest.mark.parametrize('change',['other_map','wrong_side','far','other_floor','missing_xyz','nan','unknown_area','unrelated_contact','dead'])
def test_lineup_matching_fails_closed(change):
    s=lineup_anchor();map_name='de_nuke';places=['BombsiteB']
    if change=='other_map':map_name='de_mirage'
    if change=='wrong_side':s.side=2
    if change=='far':s.xyz=(s.xyz[0]+513,s.xyz[1],s.xyz[2])
    if change=='other_floor':s.xyz=(s.xyz[0],s.xyz[1],s.xyz[2]+200)
    if change=='missing_xyz':s.xyz=None
    if change=='nan':s.xyz=(float('nan'),0,0)
    if change=='unknown_area':s.place=None
    if change=='unrelated_contact':places=['Outside']
    if change=='dead':s.alive=False
    result=match_lineups(map_name,'fire',s,{'incgrenade'},places,True)
    assert not result['matches'] and result['reason']


def test_release_matches_own_position_and_evidence_not_future_sample(match):
    r=scenario(match);match.map_name='de_nuke';r.events=[]
    s=lineup_anchor('nuke-he-red');s.tick=1800
    r.samples=[s, s.model_copy(update={'id':'future','tick':1821,'xyz':(0,0,1000)})]
    r.events=[Event(id='release',tick=1820,kind='grenade_thrown',actor='1',actor_side=2,weapon='hegrenade')]
    report=utility_report(match,'1');check=report['sequences'][0]['cards'][0]['lineup_checks'][0]
    assert check['matches'][0]['lineup_id']=='nuke-he-red'
    assert check['matches'][0]['basis']=='recorded_deployment'
    assert report['evidence']['setup']['tick']==1800
    s.tick=1787  # more than .5 seconds before release
    assert not utility_report(match,'1')['sequences'][0]['cards'][0]['lineup_checks'][0]['matches']


def test_multiple_releases_do_not_share_a_position_or_fire_variant(match):
    r=scenario(match);match.map_name='de_nuke';r.events=[]
    s=lineup_anchor();s.tick=1800
    r.samples=[s,s.model_copy(update={'id':'elsewhere','tick':1900,'xyz':(4000,4000,0)})]
    r.events=[Event(id='inc',tick=1800,kind='grenade_thrown',actor='1',actor_side=3,weapon='incgrenade'),
              Event(id='molotov',tick=1900,kind='grenade_thrown',actor='1',actor_side=3,weapon='molotov')]
    checks=utility_report(match,'1')['sequences'][0]['cards'][0]['lineup_checks']
    assert checks[0]['throw_id']=='inc' and checks[0]['matches']
    assert checks[1]['throw_id']=='molotov' and not checks[1]['matches']


def test_held_match_uses_decision_inventory_and_does_not_substitute_ct_fire(match):
    r=scenario(match);match.map_name='de_nuke'
    s=lineup_anchor();r.samples=[s,s.model_copy(update={'id':'contact','tick':2000,'xyz':(0,0,0)})]
    r.events[0].actor_side=2;r.events[0].target_side=3;r.events[0].target_place='BombsiteB'
    card=utility_report(match,'1')['sequences'][0]['cards'][0]
    assert card['label']=='Incendiary' and card['lineup_checks'][0]['matches']
    assert card['lineup_checks'][0]['anchor_tick']==1872
    s.inventory=['Molotov']
    card=utility_report(match,'1')['sequences'][0]['cards'][0]
    assert card['label']=='Molotov' and not card['lineup_checks'][0]['matches']
    assert 'a Molotov' in card['coaching']['alternative']


def test_reference_photos_have_provenance_and_ct_covers_every_family():
    import hashlib
    from PIL import Image
    root=Path(__file__).resolve().parents[1]/'cs2story'
    assert {l['family'] for l in REFERENCE['lineups'] if l['side']==3}=={'smoke','flash','he','fire'}
    for l in REFERENCE['lineups']:
        for p in l.get('photos', [l['position_photo'], l['aim_photo']]):
            path=root/p['url'].lstrip('/')
            assert hashlib.sha256(path.read_bytes()).hexdigest()==p['sha256']
            assert p['source_url'].startswith(('https://assets.csnades.gg/','https://gonade.app/'))
            assert p['verification']=='visually_inspected_source_photo'
            with Image.open(path) as im: assert im.width>=1000 and im.height>=600


def test_api_validation_expiry_and_report(match):
    from cs2story.server import app
    scenario(match)
    with TestClient(app) as client:
        app.state.matches['test']=match
        assert client.post('/api/utility',json={'match_id':'expired','player':'1'}).status_code==404
        assert client.post('/api/utility',json={'match_id':'test','player':'invalid'}).status_code==400
        result=client.post('/api/utility',json={'match_id':'test','player':'1'})
        assert result.status_code==200 and result.json()['kind']=='utility_report'
        library = client.get('/api/utility/library').json()
        assert library['kind'] == 'utility_library' and len(library['lineups']) == 54


def test_seven_map_coverage_and_honest_gaps():
    library = utility_library()
    assert {m['id'] for m in library['maps']} == set(MAPS)
    assert sum(m['count'] for m in library['maps']) == 54
    assert {m['id']: m['missing'] for m in library['maps'] if m['missing']} == {
        'de_cache': ['T HE grenade'], 'de_inferno': ['T HE grenade'], 'de_mirage': ['T HE grenade']}
    for map_name in MAPS:
        recipes = [l for l in library['lineups'] if l['map'] == map_name]
        assert {l['family'] for l in recipes if l['side'] == 3} == {'smoke', 'flash', 'he', 'fire'}
        assert any(l['side'] == 2 and l['weapon'] == 'molotov' for l in recipes)
        assert any(l['side'] == 3 and l['weapon'] == 'incgrenade' for l in recipes)


@pytest.mark.parametrize('recipe', [l for l in REFERENCE['lineups'] if l.get('matching_mode') == 'nearby_setup_only'], ids=lambda l:l['id'])
def test_added_setups_require_exact_grenade_side_and_close_coordinates(recipe):
    x,y,z = recipe['position']
    s = Sample(id='setup', tick=100, player='1', side=recipe['side'], alive=True,
               xyz=(x,y,z-recipe['eye_height']), place='UnmappedCallout')
    def check():
        return match_lineups(recipe['map'], recipe['family'], s, {recipe['weapon']}, ['UnrelatedContact'], True, [recipe])
    result = check()
    assert result['matches'][0]['basis'] == 'nearby_setup_only'
    assert 'tactical fit is not established' in result['matches'][0]['reason']
    assert result['matches'][0]['context_places'] == []
    s.xyz = (x+129, y, z-recipe['eye_height'])
    assert not check()['matches']
    s.xyz = (x, y, z-recipe['eye_height']+49)
    assert not check()['matches']
    s.xyz = (x, y, z-recipe['eye_height']);s.side = 5-recipe['side']
    assert not check()['matches']
    s.side = recipe['side']
    assert not match_lineups('de_unknown', recipe['family'], s, {recipe['weapon']}, [], False, [recipe])['matches']
    assert not match_lineups(recipe['map'], recipe['family'], s, {'decoy'}, [], False, [recipe])['matches']


def test_release_and_zoom_photos_are_not_confused_with_aim():
    recipes = {l['id']:l for l in REFERENCE['lineups']}
    moving = recipes['cache-white-box-from-outside-a-main-molotov']
    assert [p['role'] for p in moving['photos']] == ['Where to stand', 'Where to aim', 'Release alignment']
    crouch = recipes['inferno-coffins-from-car-smoke']
    assert crouch['photos'][2]['role'] == 'Zoomed aim landmark'
    assert crouch['eye_height'] == 46 and crouch['execution']['jump'] == 'Jump throw'
    assert 'Both left + right' in recipes['anubis-a-entrance-from-camera-incendiary']['execution']['buttons']


def test_real_demo_normalized_utility():
    from cs2story.models import Match
    path=Path('output/utility-validation/match.json')
    if not path.exists(): pytest.skip('Parse the local professional demo for utility integration validation')
    match=Match.model_validate_json(path.read_text(encoding='utf-8'))
    report=utility_report(match,'ZywOo')
    expected=Counter()
    for r in match.rounds:
        for e in r.events:
            if e.kind=='grenade_thrown' and e.actor==report['player']['id'] and r.live_tick<=e.tick<=r.end_tick and family(e.weapon):
                expected[family(e.weapon)]+=1
    assert {k:v['throws'] for k,v in report['summary'].items()}==dict(expected)
    assert report['coverage']['inventory_assessable']==report['coverage']['combat_sequences']==27
    assert all(ref in report['evidence'] for s in report['sequences'] for ref in s['evidence_ids'])
