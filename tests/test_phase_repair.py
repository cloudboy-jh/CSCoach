"""Offline regression for the round-nine live-hit / deferred-assist failure."""
import copy
import json

import pytest

from cs2story.presentation import LIFE_PHASE_RULES, validate_passage
from cs2story.writer import rewrite_report


@pytest.fixture
def phase_case():
    # Synthetic reduction of the failure; no personal demo or paid response needed.
    facts = [
        {'id': 'hit', 'phase': 'live', 'text': 'Vela deals 31 damage to Nova.',
         'evidence_ids': ['e:hit']},
        {'id': 'death', 'phase': 'live', 'text': 'Nova kills Vela.',
         'evidence_ids': ['e:death']},
        {'id': 'assist', 'phase': 'after_death', 'text': 'Vela assists Rook killing Nova.',
         'evidence_ids': ['e:assist']},
        {'id': 'finish', 'phase': 'live', 'background': True,
         'text': 'Rook eliminates the last opponent and wins the round.',
         'evidence_ids': ['e:finish']},
    ]
    section = {'kind': 'life', 'contract_version': 2, 'status': 'died',
               'scene_style': 'player_trace', 'facts': facts,
               'required_fact_ids': ['hit', 'death', 'assist']}
    candidate = {'sentences': [
        {'text': 'Vela hits Nova for 31 damage. Nova kills Vela.',
         'phase': 'live', 'paragraph': 1, 'fact_ids': ['hit', 'death']},
        {'text': 'After their death, Rook kills Nova; that earlier hit earns Vela an assist.',
         'phase': 'after_death', 'paragraph': 2, 'fact_ids': ['assist']},
        {'text': 'After their death, Rook finishes the last opponent and wins the round.',
         'phase': 'after_death', 'paragraph': 2, 'fact_ids': ['finish']},
    ]}
    return section, candidate


def test_live_hit_and_later_assist_keep_separate_citations(phase_case):
    section, candidate = phase_case
    original = copy.deepcopy(section)
    rows = validate_passage(section, candidate)
    assert rows[0]['evidence_ids'] == ['e:hit', 'e:death']
    assert rows[1]['evidence_ids'] == ['e:assist']
    assert rows[2]['evidence_ids'] == ['e:finish']
    assert section == original
    candidate['sentences'][1]['fact_ids'].append('hit')
    with pytest.raises(ValueError, match=r'sentence 1 is after_death but cites hit \(live\)'):
        validate_passage(section, candidate)


@pytest.mark.parametrize('failure', ['missing_label', 'reversed_phase', 'alive', 'fake_post_round', 'unknown'])
def test_phase_repair_retains_safety_checks(phase_case, failure):
    section, candidate = phase_case
    rows = candidate['sentences']
    if failure == 'missing_label':
        rows[2]['text'] = 'Rook finishes the last opponent.'
    elif failure == 'reversed_phase':
        rows.reverse()
    elif failure == 'alive':
        section['status'] = 'survived'
    elif failure == 'fake_post_round':
        rows[2].update(phase='post_round', text='After the round is decided, Rook wins.')
    else:
        rows[1]['fact_ids'] = ['invented']
    with pytest.raises(ValueError):
        validate_passage(section, candidate)


def test_retry_and_reviewer_share_phase_contract_without_changing_evidence(phase_case, monkeypatch):
    section, corrected = phase_case
    mixed = copy.deepcopy(corrected)
    mixed['sentences'][1]['fact_ids'].append('hit')
    report = {'match_context': {}, 'warnings': [], 'life': {}, 'source_facts': section['facts']}
    original = copy.deepcopy(report)
    monkeypatch.setenv('OPENAI_API_KEY', 'offline-test-key')
    monkeypatch.setenv('OPENAI_REVIEW_MODEL', 'offline-model')
    monkeypatch.setattr('cs2story.writer.load_environment', lambda: None)
    monkeypatch.setattr('cs2story.writer.writer_groups', lambda output: [
        ({'player:1': section}, {'player:1': (output['life'], 'text', 'narrative')})])
    stages = []

    def send(body, key):
        # Fail before any network call if writer/reviewer contract diverges.
        assert LIFE_PHASE_RULES in body['instructions']
        payload = json.loads(body['input'])
        stage = body['text']['format']['name']
        stages.append(stage)
        if stage == 'narrative_passages':
            if len(stages) == 1:
                return json.dumps({'player:1': mixed})
            problem = payload['revision']['problems']['player:1']
            assert 'sentence 1 is after_death but cites hit (live)' in problem
            assert 'do not move or relabel source facts' in problem
            return json.dumps({'player:1': corrected})
        assert stage == 'sentence_review'
        assert payload['sentences'][1]['cited_facts'][0]['phase'] == 'after_death'
        # This verifies orchestration, not an actual model's semantic judgement.
        return json.dumps({row['index']: {'supported': True, 'reason': ''}
                           for row in payload['sentences']})

    monkeypatch.setattr('cs2story.writer._send', send)
    result = rewrite_report(report, 'offline-model')
    assert stages == ['narrative_passages', 'narrative_passages', 'sentence_review']
    assert result['life']['text'].count('After their death,') == 2
    assert result['source_facts'] == original['source_facts']
    assert report == original
    assert result['writer_review']['accepted_groups'] == 1
    assert len(result['writer_review']['rejected_groups']) == 1
    assert result['writer_review']['fallback_sections'] == []
