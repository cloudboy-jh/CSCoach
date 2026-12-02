import copy
import pytest
from fastapi.testclient import TestClient
from cs2story.moments import visual_moments, choose_moments, key_moments
from cs2story.server import app, remember


def review():
    target={'head_box':[.48,.42,.52,.46]}
    rows=[{'frame_id':f'f{i}', 'tick':100+i*8, 'file':f'frame-{i:04d}.jpg',
           'status':'measured','prefire':True,'crosshair':[.5,.6], 'target':target,'targets':[target]} for i in range(3)]
    return {'match_signature':'a'*64,'player_id':'76561198000000001','windows':[
        {'id':'r1-t100-124','round':1,'start_tick':100,'frames':rows,
         'findings':[{'kind':'placement_low','text':'Your crosshair was below the visible head.', 'frame_ids':['f1','f2']}]}]}


def test_arrows_are_bound_to_exact_assessed_prefire_frames():
    data=review();before=copy.deepcopy(data)
    moment=visual_moments(data,64)[0]
    assert moment['frames'][0]['annotations']==[]
    arrow=moment['frames'][1]['annotations'][-1]
    assert arrow['kind']=='arrow' and arrow['start']==[.5,.6]
    assert arrow['end']==pytest.approx([.5,.44])
    assert moment['focus']==1 and moment['frames'][2]['seconds']==.25
    assert data==before
    data['windows'][0]['frames'][1]['prefire']=False
    assert not any(a['kind']=='arrow' for a in visual_moments(data,64)[0]['frames'][1]['annotations'])


def test_multiple_threats_never_invent_a_route_or_aim_priority():
    data=review();data['windows'][0]['findings'][0]['kind']='multiple_visible_threats'
    for f in data['windows'][0]['frames']:f['status']='unassessable'
    assert all(a['kind']=='box' for f in visual_moments(data,64)[0]['frames'] for a in f['annotations'])
    data['windows'][0]['findings']=[]
    moment=visual_moments(data,64)[0]
    assert moment['frames'] and all(not f['annotations'] for f in moment['frames'])


def test_shortlist_bounds_length_preserves_topics_and_round_order():
    rows=[{'id':str(i),'round':i//2+1,'kind':'placement_low','priority':20} for i in range(20)]
    rows.append({'id':'util','round':12,'kind':'utility','priority':7})
    chosen=choose_moments(rows)
    assert len(chosen)==6 and any(m['kind']=='utility' for m in chosen)
    assert [m['round'] for m in chosen]==sorted(m['round'] for m in chosen)
    assert len({m['round'] for m in chosen})==len(chosen)


def test_uncaptured_moments_have_capture_actions_not_placeholder_images(match):
    result=key_moments(match,match.players[0].id,review={'windows':[]},utility={'visual_comparisons':[]})
    assert result['moments']
    assert all(not m['frames'] and m['capture']['kind']=='combat' for m in result['moments'])


def test_selected_round_job_validates_scope_and_reuses_only_that_scope(match,monkeypatch):
    from cs2story import visual
    scopes=[]
    def cached(*args,rounds=None):
        scopes.append(rounds)
        return {'reviewed_windows':2,'planned_windows':10}
    monkeypatch.setattr(visual,'load_visual',cached)
    monkeypatch.setattr(visual,'analyse_visual',lambda *a,**k:pytest.fail('Do not recapture cached frames'))
    with TestClient(app) as client:
        data=remember(match);body={'match_id':data['match_id'],'player':match.players[0].id}
        assert client.post('/api/visual/jobs',json={**body,'rounds':[999]}).status_code==400
        assert client.post('/api/visual/jobs',json={**body,'rounds':[]}).status_code==400
        result=client.post('/api/visual/jobs',json={**body,'rounds':[1]}).json()
        assert result['status']=='complete' and result['rounds']==[1]
        assert scopes==[[1]]
