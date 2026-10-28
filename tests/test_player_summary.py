import copy
import json

import pytest
from fastapi.testclient import TestClient

from cs2story.coach import enhance_feedback, feedback_sections, validate_feedback
from cs2story.narrative import schema_for
from cs2story.player_summary import CONTRACT, FIELDS
from cs2story.server import app
from cs2story.story import build_story, markdown


def candidate(section):
    metric = section['facts'][0]['id']
    practice = section['practice_plan'][0]['id']
    texts = [
        'Make small aim corrections a practice priority for the engagements recorded here.',
        'You contributed live damage and completed a bomb plant in this match.',
        'Practise 30 small corrections; target 24/30 first-shot head hits.',
        'Before similar objective attempts, check support and track whether you complete the plant.',
        'When teammates can cover, build on your objective contribution to give the team a post-plant position to defend.',
    ]
    return {'sentences': [{'text': text, 'phase': 'feedback', 'fact_ids': [practice if i in (0, 2) else metric]}
                          for i, text in enumerate(texts)]}


@pytest.fixture
def offline_summary(monkeypatch):
    packets = []
    monkeypatch.setenv('OPENAI_API_KEY', 'offline-test')
    monkeypatch.setattr('cs2story.coach.load_environment', lambda: None)
    def send(body, key):
        packet = json.loads(body['input'])
        packets.append(packet)
        return json.dumps({name: candidate(section) for name, section in packet['sections'].items()})
    monkeypatch.setattr('cs2story.coach._send', send)
    monkeypatch.setattr('cs2story.coach._review', lambda model, key, section, rows:
                        {str(i): {'supported': True, 'reason': ''} for i in range(len(rows))})
    return packets


def test_summary_contract_applies_only_to_overall_players(match):
    report = build_story(match, player='1')
    sections, _ = feedback_sections(report['feedback']['rounds'][:2])
    assert all(s.get('scene_style') != 'player_summary' for s in sections.values())
    sections, _ = feedback_sections(report['feedback']['overall'])
    assert sections['player:1']['scene_style'] == 'player_summary'
    assert sections['team:A'].get('scene_style') != 'player_summary'
    array = schema_for(sections)['properties']['player:1']['properties']['sentences']
    assert array['minItems'] == array['maxItems'] == 5


@pytest.mark.parametrize('issue', ['missing', 'long', 'duplicate', 'unknown_fact'])
def test_recap_rejects_incomplete_verbose_or_uncited_points(match, issue):
    report = build_story(match, player='1')
    sections, _ = feedback_sections(report['feedback']['overall'])
    section = {**sections['player:1'], 'contract_version': 2}
    result = candidate(section)
    if issue == 'missing': result['sentences'].pop()
    if issue == 'long': result['sentences'][0]['text'] = 'word ' * 36
    if issue == 'duplicate': result['sentences'][4] = result['sentences'][3]
    if issue == 'unknown_fact': result['sentences'][0]['fact_ids'] = ['made-up']
    with pytest.raises(ValueError):
        validate_feedback(section, result)


def test_utility_priority_can_use_utility_practice_instead_of_unrelated_aim_drill(match):
    report = build_story(match, player='1')
    sections, _ = feedback_sections(report['feedback']['overall'])
    section = {**sections['player:1'], 'contract_version': 2}
    section['utility_priorities'] = [{'id': 'utility-coach:practice'}]
    section['facts'].append({'id': 'utility-coach:practice', 'text': 'Practise 10 throws; target 8 useful bursts without friendly damage.', 'evidence_ids': ['r:1']})
    result = candidate(section)
    result['sentences'][2].update(text='Practise 10 throws; target 8 useful bursts without friendly damage.', fact_ids=['utility-coach:practice'])
    assert validate_feedback(section, result)[2]['fact_ids'] == ['utility-coach:practice']


def test_overall_only_is_player_scoped_cached_and_exported_at_end(match, offline_summary):
    report = build_story(match, player='1')
    original = copy.deepcopy(report)
    result = enhance_feedback(report, 'offline-model', overall_only=True)
    assert report == original
    assert len(offline_summary) == 1
    section = offline_summary[0]['sections']['player:1']
    assert set(offline_summary[0]['sections']) == {'player:1'}
    assert section['reader_dossier']['selected_player_id'] == '1'
    assert {f['id'] for f in section['facts'] if f['id'].startswith('recap:round:')} == {'recap:round:1:1', 'recap:round:2:1'}
    entry = next(e for e in result['feedback']['overall'] if e['subject_type'] == 'player')
    summary = entry['player_summary']
    assert entry['coaching_contract'] == CONTRACT
    assert [(item['key'], item['label']) for item in summary['items']] == list(FIELDS)
    assert all(ref in result['evidence'] for item in summary['items'] for ref in item['evidence_ids'])
    assert result['feedback']['rounds'] == original['feedback']['rounds']
    result['conclusion_narrative'] = [{'text': 'Match conclusion.', 'evidence_ids': []}]
    text = markdown(result, include_feedback=True)
    assert text.index('## Conclusion') < text.index('Your next-match plan') < text.index('## Reading the narrative')
    assert text.count(summary['items'][0]['text']) == 1
    assert 'Your next-match plan' not in markdown(result, include_feedback=False)
    again = enhance_feedback(result, 'offline-model', overall_only=True)
    assert len(offline_summary) == 1
    assert again['feedback']['overall'][0]['player_summary'] == summary


def test_summary_failure_never_publishes_a_partial_plan(match, offline_summary, monkeypatch):
    from cs2story.writer import GenerationError
    report = build_story(match, player='1')
    original = copy.deepcopy(report)
    def reject(*args):
        raise ValueError('Consistency advice does not address the supported strength.')
    monkeypatch.setattr('cs2story.coach._review', reject)
    with pytest.raises(GenerationError) as error:
        enhance_feedback(report, 'offline-model', overall_only=True)
    assert report == original
    assert len(offline_summary) == 3
    assert 'Consistency advice' in str(error.value.diagnostics['review']['rejections'][0]['reason'])


def test_player_summary_endpoint_reuses_visual_evidence_without_round_generation(match, offline_summary, monkeypatch):
    loads = []
    monkeypatch.setattr('cs2story.visual.load_visual', lambda match, player: loads.append(player))
    with TestClient(app) as client:
        loaded = client.post('/api/matches?filename=sample.json', content=match.model_dump_json().encode()).json()
        response = client.post('/api/player-summary', json={'match_id': loaded['match_id'], 'player': 'Vela', 'model': 'offline-model'})
        assert response.status_code == 200
        result = response.json()
        assert result['summary']['subject_id'] == '1'
        assert loads == ['1']
        assert all(ref in result['evidence'] for item in result['summary']['items'] for ref in item['evidence_ids'])
        assert client.post('/api/player-summary', json={'match_id': loaded['match_id'], 'player': 'missing'}).status_code == 400
        assert client.post('/api/player-summary', json={'match_id': 'expired', 'player': '1'}).status_code == 404
        assert len(offline_summary) == 1
