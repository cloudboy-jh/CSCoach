"""Opening retries retain earlier corrections without bypassing review."""
import copy
import json

import pytest

from cs2story import writer


@pytest.fixture
def sparse_opening(monkeypatch, tmp_path):
    fact = {'id': 'brief:setting', 'text': json.dumps({
        'map': 'de_dust2', 'teams': {'A': 'Roster A', 'B': 'Roster B'},
        'starting_sides': {'T': 'Roster A', 'CT': 'Roster B'},
        'subject': 'Vela', 'broadcast': None, 'game_mode': 'unknown'}),
        'evidence_ids': ['m:context'], 'background': True}
    section = {'kind': 'opening', 'contract_version': 2, 'facts': [fact],
               'required_fact_ids': [fact['id']]}
    report = {'match_context': {}, 'warnings': [], 'source_facts': [fact]}
    monkeypatch.setenv('OPENAI_API_KEY', 'offline-key')
    monkeypatch.setenv('OPENAI_REVIEW_MODEL', 'offline-model')
    monkeypatch.setattr(writer, 'load_environment', lambda: None)
    monkeypatch.setattr(writer, '__file__', str(tmp_path / 'cs2story' / 'writer.py'))
    monkeypatch.setattr(writer, 'writer_groups', lambda output: [
        ({'opening': section}, {'opening': (output, 'opening', 'opening_narrative')})])
    return report


def test_retry_remembers_removed_disclaimer_and_later_filler(sparse_opening, monkeypatch):
    original = copy.deepcopy(sparse_opening)
    setup = 'On Dust2, Roster A starts T side against Roster B on CT. We follow Vela.'
    reasons = ['Remove unavailable event metadata disclaimers.', 'Remove generic teamwork filler.']
    attempts, reviews = [], []

    def send(body, key):
        payload = json.loads(body['input'])
        if body['text']['format']['name'] == 'narrative_passages':
            attempts.append(payload)
            if len(attempts) == 1:
                text = setup + ' The event and series stakes are unknown.'
            elif len(attempts) == 2:
                assert payload['revision']['correction_history']['opening'] == ['Semantic review: Sentence 0: ' + reasons[0]]
                text = setup + ' Every frag is part of a team story.'
            else:
                history = payload['revision']['correction_history']['opening']
                assert len(history) == 2
                assert reasons[0] in history[0] and reasons[1] in history[1]
                assert payload['revision']['problems']['opening'].endswith(reasons[1])
                text = setup
            return json.dumps({'opening': {'sentences': [
                {'text': text, 'phase': 'opening', 'fact_ids': ['brief:setting']} ]}})
        assert body['text']['format']['name'] == 'sentence_review'
        reviews.append(payload)
        return json.dumps({'0': {'supported': len(reviews) == 3,
                                  'reason': reasons[len(reviews)-1] if len(reviews) < 3 else ''}})

    monkeypatch.setattr(writer, '_send', send)
    result = writer.rewrite_report(sparse_opening, 'offline-model')
    assert result['opening'] == setup
    assert result['opening_narrative'][0]['evidence_ids'] == ['m:context']
    assert len(reviews) == 3  # Even the shortened final attempt must pass review.
    assert result['writer_review']['accepted_groups'] == 1
    assert len(result['writer_review']['rejected_groups']) == 2
    assert result['writer_review']['fallback_sections'] == []
    assert sparse_opening == original
    assert result['source_facts'] == original['source_facts']


def test_unresolved_claim_still_blocks_publication(sparse_opening, monkeypatch):
    original = copy.deepcopy(sparse_opening)
    calls = []

    def send(body, key):
        stage = body['text']['format']['name']
        calls.append(stage)
        if stage == 'narrative_passages':
            return json.dumps({'opening': {'sentences': [
                {'text': 'Vela plays the grand final.', 'phase': 'opening',
                 'fact_ids': ['brief:setting']} ]}})
        return json.dumps({'0': {'supported': False, 'reason': 'The event is not supplied.'}})

    monkeypatch.setattr(writer, '_send', send)
    with pytest.raises(writer.GenerationError) as caught:
        writer.rewrite_report(sparse_opening, 'offline-model')
    assert caught.value.diagnostics['unresolved'] == ['opening']
    assert len(caught.value.diagnostics['review']['rejected_groups']) == 3
    assert calls.count('sentence_review') == 3
    assert sparse_opening == original
