import json
import pandas as pd
import pytest
from cs2story.parser import projectile_releases
from cs2story.utility_replay import same_destination, landing_area, load_throw_capture, save_throw_capture, visual_comparisons

def tracks(rows):
    class Parser:
        def parse_grenades(self):
            return pd.DataFrame([dict(steamid=owner,grenade_entity_id=entity,grenade_type=kind,tick=t,x=0.,y=0.,z=0.) for owner,entity,kind,t in rows])
    return Parser()

def fire(t=100,owner='1',weapon='smokegrenade'):
    return dict(tick=t,user_steamid=owner,weapon=weapon,game_time=t/64)

def test_projectile_release_requires_unique_owner_type_and_input():
    p=tracks([(1,50,'CSmokeGrenadeProjectile',107),(1,50,'CSmokeGrenadeProjectile',108)])
    got=projectile_releases(p,{'weapon_fire':[fire()]})
    assert got[0]['tick']==107 and got[0]['input_tick']==100
    assert got[0]['game_time'] is None
    assert not projectile_releases(p,{'weapon_fire':[fire(owner='2')]})
    assert not projectile_releases(p,{'weapon_fire':[fire(weapon='flashbang')]})
    assert not projectile_releases(p,{'weapon_fire':[fire(),fire(101)]})
    assert not projectile_releases(p,{'weapon_fire':[fire(10)]})

def test_reused_entity_is_separate_throw_and_ambiguous_tracks_are_rejected():
    p=tracks([(1,50,'CSmokeGrenadeProjectile',107),(1,50,'CSmokeGrenadeProjectile',208)])
    assert [x['tick'] for x in projectile_releases(p,{'weapon_fire':[fire(),fire(200)]})]==[107,208]
    p=tracks([(1,50,'CSmokeGrenadeProjectile',107),(1,51,'CSmokeGrenadeProjectile',109)])
    assert not projectile_releases(p,{'weapon_fire':[fire()]})

def test_no_grenade_inputs_never_calls_trajectory_parser():
    assert projectile_releases(object(),{'weapon_fire':[fire(weapon='ak47')]})==[]

def endpoint(weapon='smokegrenade',side=2,p=(0,0,0)):
    return {'weapon':weapon,'side':side,'landing':{'position':p}}

def test_endpoint_match_rejects_floor_side_and_fire_variant():
    assert same_destination(endpoint(),endpoint(p=(30,40,10)))==50
    for other in [endpoint(p=(0,0,49)),endpoint(p=(97,0,0)),endpoint(side=3),endpoint(weapon='flashbang')]:
        assert same_destination(endpoint(),other) is None
    assert same_destination(endpoint('molotov'),endpoint('incgrenade')) is None

def test_landing_area_needs_agreement_and_height(match):
    from cs2story.models import Sample
    for r in match.rounds:r.samples=[]
    match.rounds[0].samples=[Sample(id=str(i),tick=i,player='1',side=2,alive=True,place='SnipersNest',xyz=(i,0,0)) for i in range(3)]
    assert landing_area(match,endpoint())=='SnipersNest'
    match.rounds[0].samples[-1].place='Middle'
    assert landing_area(match,endpoint()) is None
    match.rounds[0].samples[-1].place='SnipersNest'
    assert landing_area(match,endpoint(p=(0,0,100))) is None

def test_saved_photos_need_matching_player_and_untampered_file(match,monkeypatch,tmp_path):
    import hashlib
    import cs2story.utility_replay as replay
    monkeypatch.setattr(replay,'STORE',tmp_path)
    match.extraction['demo_sha256']='a'*64
    from cs2story.models import Event
    match.rounds[0].events.append(Event(id='e1',kind='grenade_thrown',tick=123,actor='1'))
    f=tmp_path/'actual.jpg';f.write_bytes(b'frame')
    photo={'file':str(f),'sha256':hashlib.sha256(b'frame').hexdigest(),'url':'/frame','role':'Your aim'}
    save_throw_capture(match,'1',{'throw_id':'e1','throw_tick':123,'player':'1','source_sha256':'a'*64,'photos':[photo]})
    assert load_throw_capture(match,'1','e1')['photos'][0]['file']==str(f)
    assert load_throw_capture(match,'2','e1') is None
    f.write_bytes(b'changed')
    assert load_throw_capture(match,'1','e1') is None

def test_visual_comparison_keeps_unverified_tutorial_out(match,monkeypatch):
    import cs2story.utility_replay as replay
    from cs2story.models import Event
    r=match.rounds[0];r.events=[Event(id='throw',kind='grenade_thrown',tick=r.live_tick+10,actor='1',actor_side=2,weapon='smokegrenade')]
    own=endpoint();own.update(throw_id='throw',controls={})
    monkeypatch.setattr(replay,'load_details',lambda m:{'throws':{'throw':own}})
    monkeypatch.setattr(replay,'load_throw_capture',lambda *a:None)
    monkeypatch.setattr(replay,'tutorial_catalog',lambda:{'tutorials':[{'id':'fake','map':match.map_name,'verification':'community_photo',**endpoint()}]})
    out=visual_comparisons(match,'1',[{'cards':[{'throw_ids':['throw'],'family':'smoke','label':'Smoke'}]}])[0]
    assert out['photos']==[] and out['alternative'] is None
    assert 'not_rendered'==out['photo_status']

def test_capture_api_validates_player_and_reuses_cached_images(match,monkeypatch):
    from fastapi.testclient import TestClient
    from cs2story.server import app,remember
    from cs2story.models import Event
    import cs2story.utility_replay as replay
    r=match.rounds[0];r.events.append(Event(id='throw',kind='grenade_thrown',tick=r.live_tick+10,actor='1',weapon='smokegrenade'))
    monkeypatch.setattr(replay,'load_throw_capture',lambda *a:{'throw_id':'throw','photos':[{'url':'/frame'}]})
    with TestClient(app) as client:
        mid=remember(match)['match_id']
        body={'match_id':mid,'player':'1','throw_id':'throw'}
        response=client.post('/api/utility/capture',json=body)
        assert response.status_code==200 and response.json()['status']=='complete'
        assert client.get('/api/utility/capture/'+response.json()['id']).json()['status']=='complete'
        assert client.post('/api/utility/capture',json={**body,'player':'2'}).status_code==400
        assert client.post('/api/utility/capture',json={**body,'throw_id':'not-a-throw'}).status_code==400
        assert client.post('/api/utility/capture',json={**body,'match_id':'missing'}).status_code==404
