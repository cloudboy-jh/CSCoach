import copy
import json

import pytest

from cs2story.match_review import review_packet, generate_match_review
from cs2story.review_article import article_rows, validate_brief, dossier
from cs2story.narrative import passage_text


def test_citation_attachment_cannot_rewrite_reorder_or_drop_article(match):
    packet=review_packet(match)
    section={'kind':'match_review','scene_style':'match_review','facts':packet['facts'],
             'required_fact_ids':['review:setting','review:outcome']}
    paragraphs=['A whole introductory paragraph with context.', 'A connected explanation that resolves the match.']
    annotations=[{'paragraph':1,'fact_ids':['review:setting']},{'paragraph':2,'fact_ids':['review:outcome']}]
    rows=article_rows(paragraphs,annotations,section)
    assert passage_text(rows)=='\n\n'.join(paragraphs)
    assert paragraphs==[r['text'] for r in rows]
    for bad in [annotations[::-1],annotations[:1],annotations+annotations[:1]]:
        with pytest.raises(ValueError,match='preserve every article paragraph'):
            article_rows(paragraphs,bad,section)
    bad=copy.deepcopy(annotations);bad[1]['fact_ids']=['invented']
    with pytest.raises(ValueError,match='unknown or missing fact'):article_rows(paragraphs,bad,section)


def test_match_dossier_starts_with_setting_and_covers_every_player(match):
    d=dossier(review_packet(match))
    assert list(d)[:3]==['setting','outcome','match_arc']
    assert {p['player'] for team in d['team_profiles'] for p in team['players']}=={p.name for p in match.players}
    assert len(d['round_summaries'])==len(match.rounds)
    assert all('events' not in r for r in d['round_summaries'])  # Analysis isn't a kill-feed transcript.
    assert all('damage_summary' in r and 'opening_resources' in r for r in d['round_summaries'])


def mock_stages(match,monkeypatch,reader_accepts=True):
    import cs2story.review_article as article
    import cs2story.writer as writer
    monkeypatch.setenv('OPENAI_API_KEY','test')
    refs=['review:setting','review:outcome','review:round:1','review:round:2']+['review:player:'+p.id for p in match.players]
    seen=[]
    paragraphs=['Both teams meet on Mirage in a recorded bomb-objective contest.',
                'The first contest gives the attackers a route to the objective.',
                'The subsequent response and result resolve that contest.']
    def request(model,key,stage,instructions,payload,schema):
        seen.append((stage,payload,schema))
        if stage=='match_editorial_brief':return {'central_explanation':'A comparison of recorded contributions',
            'reader_setup':'Both teams, setting and objective','explanation_hierarchy':['Fighting','Support'],
            'alternative_explanation':'Unmeasured aim','limits':['No visibility'],
            'team_assessments':[{'team_id':tid,'mechanism':'Recorded outcomes','individual_contributions':'Both rosters',
                'resistance_or_limits':'Unknown intent'} for tid in match.teams],
            'illustrative_moments':[{'what_it_explains':'A contrasting result','fact_ids':refs}],
            'source_fact_ids':refs}
        if stage=='match_article':
            assert 'sentences' not in schema['properties']
            return {'paragraphs':paragraphs[:]}
        if stage=='match_article_citations':
            assert 'text' not in schema['properties']['annotations']['items']['properties']
            return {'annotations':[{'paragraph':i+1,'fact_ids':refs} for i in range(3)]}
        if stage=='match_closing':
            return {k:[{'text':'A supported concise priority.', 'fact_ids':refs} for _ in range(3)]
                    for k in ['win_reasons','loss_reasons','improvements']}
        if stage=='article_review':return {'accepted':reader_accepts,
            'reader_understanding':{k:'A demonstrated reading' for k in schema['properties']['reader_understanding']['properties']},
            'flow_assessment':'Connected' if reader_accepts else 'Disconnected',
            'problems':[] if reader_accepts else ['Explain the connection instead of listing unrelated points.']}
        raise AssertionError(stage)
    monkeypatch.setattr(article,'call',request)
    monkeypatch.setattr(writer,'_review',lambda *args:{'0':{'supported':True,'reason':'Supported'}})
    return seen,paragraphs


def test_complete_article_passes_distinct_stages_and_retains_prose(match,monkeypatch):
    seen,paragraphs=mock_stages(match,monkeypatch)
    r=generate_match_review(match)
    assert [x[0] for x in seen]==['match_editorial_brief','match_article','match_article_citations','article_review','match_closing']
    assert len(r['closing_sections'])==3 and all(len(s['bullets'])==3 for s in r['closing_sections'])
    assert r['text']=='\n\n'.join(paragraphs) and r['composition_version']==3
    assert r['review']['reader']['accepted'] and not r['review']['rejections']
    assert all(eid in r['evidence'] for row in r['narrative'] for eid in row['evidence_ids'])


def test_readability_failure_is_transactional_despite_supported_claims(match,monkeypatch):
    from cs2story.writer import GenerationError
    seen,_=mock_stages(match,monkeypatch,reader_accepts=False)
    before=copy.deepcopy(match)
    with pytest.raises(GenerationError,match='no review was published') as caught:generate_match_review(match)
    assert match==before and caught.value.diagnostics['stage']=='reader_review'
    assert [x[0] for x in seen].count('article_review')==3
    assert [x[0] for x in seen].count('match_article')==3
    assert [x[0] for x in seen].count('match_editorial_brief')==1


def test_readability_retry_retains_earlier_factual_corrections(match,monkeypatch):
    """A readability rewrite must not reintroduce the first draft's causal claim."""
    import cs2story.review_article as article
    import cs2story.writer as writer
    seen,_=mock_stages(match,monkeypatch)
    original=article.call
    factual_problem='Some under-equipped wins do not prove the half was not equipment-dependent.'
    reader_problem='Connect the opening-fight finding to its consequence.'
    audits=[];revisions=[];reader_calls=[]
    def audit(model,key,section,rows):
        if section.get('scene_style')!='match_closing':
            audits.append(rows)
            if len(audits)==1:raise ValueError(factual_problem)
        return {'0':{'supported':True,'reason':'Supported'}}
    def request(model,key,stage,instructions,payload,schema):
        result=original(model,key,stage,instructions,payload,schema)
        if stage=='match_article':
            revisions.append(copy.deepcopy(payload['revision']))
            if len(revisions)==2:
                history=payload['revision']['review_history']
                assert [h['stage'] for h in history]==['combined_audit']
                assert factual_problem in history[0]['reason']
                assert reader_problem in history[0]['reason']
                assert 'Review corrections override the editorial brief' in instructions
        if stage=='article_review':
            reader_calls.append(payload)
            if len(reader_calls)==1:return {**result,'accepted':False,'problems':[reader_problem]}
        return result
    monkeypatch.setattr(writer,'_review',audit)
    monkeypatch.setattr(article,'call',request)
    result=generate_match_review(match)
    assert len(revisions)==2 and len(audits)==2
    assert len(revisions[1]['review_history'])==1  # Earlier payloads remain unchanged.
    assert len(result['review']['rejections'])==1
    assert result['review']['reader']['accepted'] is True


def test_bounded_copyedit_rejects_changes_to_approved_paragraphs(match,monkeypatch):
    from cs2story.writer import GenerationError
    seen,_=mock_stages(match,monkeypatch)
    with pytest.raises(GenerationError,match='no review was published') as caught:
        generate_match_review(match,revision={'unchanged_paragraphs':{'2':'An approved paragraph.'}})
    assert 'unaffected paragraph' in str(caught.value.diagnostics)
    assert [x[0] for x in seen].count('match_article')==3
    assert not any(x[0]=='match_article_citations' for x in seen)


def test_reader_acceptance_cannot_override_failed_factual_audit(match,monkeypatch):
    import cs2story.writer as writer
    seen,_=mock_stages(match,monkeypatch)
    def reject(*args):
        raise ValueError('Unsupported match statistic')
    monkeypatch.setattr(writer,'_review',reject)
    with pytest.raises(writer.GenerationError) as caught:
        generate_match_review(match)
    assert [x[0] for x in seen].count('article_review')==3
    assert [x[0] for x in seen].count('match_closing')==0
    assert all('Unsupported match statistic' in row['reason'] for row in caught.value.diagnostics['rejections'])


def test_closing_lists_require_three_supported_bullets_and_export_after_article(match):
    from cs2story.review_article import closing_sections
    from cs2story.match_review import review_markdown
    packet=review_packet(match)
    candidate={k:[{'text':'A supported priority.', 'fact_ids':['review:outcome']} for _ in range(3)]
               for k in ['win_reasons','loss_reasons','improvements']}
    sections=closing_sections(packet,candidate)
    assert all(b['evidence_ids'] for s in sections for b in s['bullets'])
    text=review_markdown({**packet,'text':'An unchanged article.','closing_sections':sections})
    assert text.index('An unchanged article.')<text.index('## '+sections[0]['title'])
    assert '\n- An unchanged article.' in text
    assert text[text.index('## '+sections[0]['title']):].count('\n- ')==9
    bad=copy.deepcopy(candidate);bad['improvements'].pop()
    with pytest.raises(ValueError,match='exactly three'):closing_sections(packet,bad)
    bad=copy.deepcopy(candidate);bad['improvements'][0]['fact_ids']=['unrecorded']
    with pytest.raises(ValueError,match='unknown or missing fact'):closing_sections(packet,bad)
    packet['winner']=None
    assert all('win for' not in s['title'] and 'loss for' not in s['title'] for s in closing_sections(packet,candidate))


def test_rejected_closing_is_not_returned_as_a_partial_review(match,monkeypatch):
    from cs2story.writer import GenerationError
    import cs2story.writer as writer
    seen,_=mock_stages(match,monkeypatch)
    def audit(model,key,section,rows):
        if section.get('scene_style')=='match_closing':raise ValueError('Unsupported improvement')
        return {'0':{'supported':True,'reason':'Supported'}}
    monkeypatch.setattr(writer,'_review',audit)
    with pytest.raises(GenerationError,match='Closing summary failed review'):
        generate_match_review(match)
    assert [x[0] for x in seen].count('match_closing')==3
    assert [x[0] for x in seen].count('match_article')==1


def test_support_evidence_separates_utility_friendly_and_after_death_credit(match):
    from cs2story.models import Event
    p=match.players[0];ally=next(x for x in match.players if x.team==p.team and x.id!=p.id)
    enemy=next(x for x in match.players if x.team!=p.team)
    r=match.rounds[0];match.rounds=[r];tick=r.live_tick
    r.events=[Event(id='dead-supporter',kind='player_death',tick=tick+1,actor=enemy.id,target=p.id),
        Event(id='util',kind='player_hurt',tick=tick+2,actor=p.id,target=enemy.id,weapon='inferno',damage=30),
        Event(id='friendly',kind='player_hurt',tick=tick+3,actor=ally.id,target=p.id,weapon='hegrenade',damage=5),
        Event(id='finish',kind='player_death',tick=tick+4,actor=ally.id,target=enemy.id,assister=p.id,data={'assistedflash':True}),
        Event(id='post-round',kind='player_hurt',tick=r.end_tick+1,actor=p.id,target=enemy.id,weapon='inferno',damage=50)]
    packet=review_packet(match);f={x['id']:json.loads(x['text']) for x in packet['facts']}
    stats=f['review:player:'+p.id]['metrics']
    assert stats['utility_health_damage']==30 and stats['after_death_utility_health_damage']==30
    assert stats['assists']==1 and stats['after_death_assists']==1 and stats['flash_assists']==1
    assert f['review:player:'+ally.id]['metrics']['friendly_health_damage']==5
    assert 'post-round' not in packet['evidence']


def test_current_review_example_is_independent_of_player_report(match,monkeypatch,tmp_path):
    from fastapi.testclient import TestClient
    import cs2story.server as server
    packet=review_packet(match)
    (tmp_path/'data').mkdir();(tmp_path/'data/katowice-nuke-review.json').write_text(match.model_dump_json())
    monkeypatch.setattr(server,'ROOT',tmp_path)
    p=tmp_path/'review.json';p.write_text(json.dumps({**packet,'composition_version':3,'narrative':[{'text':'An article'}]}))
    monkeypatch.setattr(server,'CURRENT_REVIEW',p)
    monkeypatch.setattr(server.Match,'model_validate_json',lambda text:match)
    with TestClient(server.app) as client:
        result=client.get('/api/examples/current-review')
        assert result.status_code==200 and 'report' not in result.json()
        assert result.json()['match_review']['composition_version']==3
        p.write_text(json.dumps({**packet,'composition_version':2}))
        assert client.get('/api/examples/current-review').status_code==409


@pytest.mark.integration
def test_enriched_nuke_evidence_includes_custody_support_and_exact_plant_states():
    from pathlib import Path
    from cs2story.cli import load
    source=Path('data/katowice-nuke-review.json')
    if not source.exists():pytest.skip('Enriched professional extraction is absent')
    m=load(str(source));packet=review_packet(m)
    f={x['id']:json.loads(x['text']) for x in packet['facts']}
    assert f['review:round:8']['bomb_custody_events'][1]['actor']=='ZywOo'
    assert f['review:round:8']['bomb_custody_events'][1]['kind']=='bomb_pickup'
    plant=f['review:round:9']['positions_at_plant'][0]
    assert plant['place']=='BombsiteB' and len(plant['positions'])==10
    assert sum(p['alive'] for p in plant['positions'] if p['team']=='A')==2
    assert sum(p['alive'] for p in plant['positions'] if p['team']=='B')==1
    assert f['review:round:16']['opening_contest'][0]['actor']=='ZywOo'
    apEX=next(v for k,v in f.items() if k.startswith('review:player:') and v['player']=='apEX')
    assert apEX['metrics']['utility_health_damage']==152 and apEX['metrics']['assists']==6
    assert f['review:coverage']['native_flash_assist_flags']
    assert 'player_blind' not in f['review:coverage']['recorded_event_types']
    assert all(ref in packet['evidence'] for fact in packet['facts'] for ref in fact['evidence_ids'])


def test_writer_receives_selected_illustrations_not_all_round_logs(match,monkeypatch):
    from cs2story.review_article import composition_evidence
    seen,_=mock_stages(match,monkeypatch)
    r=generate_match_review(match)
    brief=copy.deepcopy(r['editorial_brief'])
    brief['illustrative_moments']=[{'what_it_explains':'A single recorded contrast', 'fact_ids':['review:round:1']}]
    evidence=composition_evidence(review_packet(match),brief)
    assert {f['id'] for f in evidence if f['id'].startswith('review:round:')}=={'review:round:1'}
    assert 'review:round:2' in brief['source_fact_ids']  # Analyst still used the whole match.
    assert {f['id'] for f in evidence if f['id'].startswith('review:player:')}=={'review:player:'+p.id for p in match.players}


def test_overlong_article_rewrites_prose_before_attaching_evidence(match, monkeypatch):
    import cs2story.review_article as article
    seen, paragraphs = mock_stages(match, monkeypatch)
    original = article.call
    attempts = []
    def request(model, key, stage, instructions, payload, schema):
        result = original(model, key, stage, instructions, payload, schema)
        if stage == 'match_article':
            attempts.append(payload)
            if len(attempts) == 1:
                return {'paragraphs': ['word ' * 51, *paragraphs[1:]]}
            assert 'maximum 50' in payload['revision']['problems']
        return result
    monkeypatch.setattr(article, 'call', request)
    review = generate_match_review(match)
    assert review['article_paragraphs'] == paragraphs
    assert [x[0] for x in seen].count('match_article') == 2
    assert [x[0] for x in seen].count('match_article_citations') == 1
