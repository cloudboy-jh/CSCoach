import copy
import json
import pytest

from cs2story.match_review import review_packet, generate_match_review


def test_review_packet_covers_both_rosters_and_side_changes(match):
    packet=review_packet(match)
    data={f['id']:json.loads(f['text']) for f in packet['facts']}
    assert {data['review:player:'+p.id]['team'] for p in match.players}==set(match.teams)
    assert data['review:round:1']['side_teams']!=data['review:round:2']['side_teams']
    assert all(ref in packet['evidence'] for f in packet['facts'] for ref in f['evidence_ids'])
    assert packet['winner'] == 'A'
    match.rounds[1].winner='B'
    assert review_packet(match)['winner'] is None  # Tied map has no fabricated winner.


def test_review_excludes_post_round_and_friendly_fire_but_labels_deferred_credit(match):
    from cs2story.models import Event
    r=match.rounds[0];p=match.players[0];opponent=next(x for x in match.players if x.team!=p.team)
    r.events=[Event(id='death',kind='player_death',tick=r.live_tick+1,target=p.id,actor=opponent.id),
              Event(id='deferred',kind='player_death',tick=r.live_tick+2,actor=p.id,target=opponent.id),
              Event(id='late',kind='player_death',tick=r.end_tick+1,actor=p.id,target=opponent.id),
              Event(id='friendly',kind='player_death',tick=r.live_tick+3,actor=p.id,target=p.id)]
    match.rounds=[r]
    packet=review_packet(match)
    player=json.loads(next(f['text'] for f in packet['facts'] if f['id']=='review:player:'+p.id))
    assert player['metrics']['kills']==1 and player['metrics']['after_death_kills']==1
    assert 'late' not in packet['evidence']
    row=json.loads(next(f['text'] for f in packet['facts'] if f['id']=='review:round:1'))
    assert next(e for e in row['events'] if e['id']=='deferred')['after_actor_death']


def test_partial_map_and_missing_equipment_stay_unknown(match):
    match.complete=False
    packet=review_packet(match)
    assert packet['winner'] is None
    row=json.loads(next(f['text'] for f in packet['facts'] if f['id']=='review:round:1'))
    assert all(v is None for v in row['equipment_value_at_live_start'].values())
    match.complete=True;match.rounds[0].number=4
    assert review_packet(match)['winner'] is None


def test_match_review_is_transactional_and_rejects_one_roster_only(match,monkeypatch):
    import cs2story.review_article as article
    before=copy.deepcopy(match)
    monkeypatch.setenv('OPENAI_API_KEY','test-key')
    seen=[]
    def request(model,key,stage,instructions,payload,schema):
        seen.append(payload)
        refs=['review:setting','review:outcome','review:round:1','review:round:2',
              'review:player:'+match.players[0].id]
        return {'source_fact_ids':refs,'team_assessments':[{'team_id':tid} for tid in match.teams]}
    monkeypatch.setattr(article,'call',request)
    from cs2story.writer import GenerationError
    with pytest.raises(GenerationError,match='no review was published'):
        generate_match_review(match)
    assert len(seen)==3 and match==before
    assert seen[0]['dossier']['tactical_reference']['coverage']['map']=='de_mirage'
    assert {team['team_id'] for team in seen[0]['dossier']['team_profiles']}==set(match.teams)


def test_review_api_has_no_dependency_on_generated_story(match,monkeypatch):
    from fastapi.testclient import TestClient
    from cs2story.server import app
    seen=[]
    monkeypatch.setattr('cs2story.match_review.generate_match_review',lambda m,model: seen.append(m) or {'text':'Independent review'})
    with TestClient(app) as client:
        app.state.matches['test']=match
        assert client.post('/api/match-review',json={'match_id':'test'}).json()['text']=='Independent review'
        assert client.post('/api/match-review',json={'match_id':'expired'}).status_code==404
    assert seen==[match]


def test_simultaneous_openings_do_not_create_a_first_team(match):
    from cs2story.models import Event
    a=match.players[0];b=next(p for p in match.players if p.team!=a.team)
    r=match.rounds[0];match.rounds=[r]
    r.events=[Event(id='a',kind='player_death',tick=r.live_tick+1,actor=a.id,target=b.id),
              Event(id='b',kind='player_death',tick=r.live_tick+1,actor=b.id,target=a.id)]
    packet=review_packet(match)
    outcome=json.loads(next(f['text'] for f in packet['facts'] if f['id']=='review:outcome'))
    assert all(t['opening_rounds']==0 for t in outcome['team_metrics'].values())


@pytest.mark.integration
def test_real_nuke_review_uses_objectives_and_both_rosters():
    from pathlib import Path
    from cs2story.cli import load
    source=Path('data/katowice-nuke-vivid.json')
    if not source.exists():pytest.skip('Real extracted demo not present')
    packet=review_packet(load(str(source)))
    data={f['id']:json.loads(f['text']) for f in packet['facts']}
    assert len([f for f in data if f.startswith('review:player:')])==10
    teams=data['review:outcome']['team_metrics']
    assert teams['A']['opening_rounds']==13 and teams['A']['opening_round_wins']==12
    assert teams['A']['side_wins']=={'T':8,'CT':5}
    assert teams['A']['explosion_wins']==2 and teams['B']['plants']==1
    assert 'clock' in data['review:round:8']['reason'].lower()
    assert packet['tactical_reference']['coverage']['map_strategy']=='partial'
    donk=next(v for k,v in data.items() if k.startswith('review:player:') and v['player']=='donk')
    assert donk['metrics']['kills']==15 and donk['side_metrics']['CT']['kills']==13 and donk['side_metrics']['T']['kills']==2


def test_review_allows_developed_prose_but_retains_a_length_bound(match):
    from cs2story.presentation import validate_passage
    packet = review_packet(match)
    section = {'kind': 'match_review', 'scene_style': 'match_review',
               'facts': packet['facts'], 'required_fact_ids': ['review:outcome']}
    def candidate(words):
        # Several citation entries can develop a paragraph without changing its order.
        chunks = [min(150, words - offset) for offset in range(0, words, 150)]
        return {'sentences': [{'text': ' '.join(['supported'] * count),
                              'phase': 'match_review', 'paragraph': 1 + i // 2,
                              'fact_ids': ['review:outcome']}
                             for i, count in enumerate(chunks)]}
    assert validate_passage(section, candidate(900))
    with pytest.raises(ValueError, match='maximum 1100'):
        validate_passage(section, candidate(1101))
