"""Offline coverage for coaching durations and repair regressions."""
import copy
import json

import pytest

from cs2story.coach import enhance_feedback, validate_feedback
from cs2story.presentation import FEEDBACK_TIMING_RULES, validate_passage
from cs2story.story import build_story
from cs2story.writer import _review


@pytest.mark.parametrize('duration', ['5.4 seconds', '5.4-second interval', '2 minutes'])
def test_coaching_duration_reaches_review_but_story_keeps_relative_timing(duration, monkeypatch):
    fact = {'id': 'interval', 'text': f'The recorded plant-to-result interval is {duration}.',
            'phase': 'live', 'evidence_ids': ['e:plant', 'r:2']}
    section = {'kind': 'feedback', 'contract_version': 2, 'facts': [fact], 'required_fact_ids': []}
    candidate = {'sentences': [{'text': f'Review the {duration} between the plant and result.',
                               'phase': 'feedback', 'fact_ids': ['interval']}]}
    rows = validate_feedback(section, candidate)
    monkeypatch.setenv('OPENAI_REVIEW_MODEL', 'offline-model')
    def send(body, key):
        assert FEEDBACK_TIMING_RULES in body['instructions']
        supplied = json.loads(body['input'])
        assert supplied['sentences'][0]['cited_facts'][0]['text'] == fact['text']
        return json.dumps({'0': {'supported': True, 'reason': ''}})
    monkeypatch.setattr('cs2story.writer._send', send)
    assert _review('offline-model', 'test-key', section, rows)['0']['supported']
    candidate['sentences'][0]['phase'] = 'life'  # Timing check runs before phase checks.
    with pytest.raises(ValueError, match='numeric timestamps'):
        validate_passage({**section, 'kind': 'life'}, candidate)


def test_feedback_clock_readouts_remain_in_evidence():
    section = {'kind': 'feedback', 'contract_version': 2, 'facts': [], 'required_fact_ids': []}
    with pytest.raises(ValueError, match='numeric timestamps'):
        validate_feedback(section, {'sentences': [{'text': 'Review at 1:05.', 'phase': 'feedback', 'fact_ids': []}]})


def test_duration_does_not_bypass_semantic_rejection(monkeypatch):
    section = {'kind': 'feedback', 'contract_version': 2, 'required_fact_ids': [],
               'facts': [{'id': 'interval', 'text': '5.4 seconds from plant to result.',
                          'evidence_ids': ['e:plant', 'r:2']}]}
    rows = validate_feedback(section, {'sentences': [{
        'text': 'The 5.4 seconds prove you should have traded.',
        'phase': 'feedback', 'fact_ids': ['interval']}]})
    monkeypatch.setenv('OPENAI_REVIEW_MODEL', 'offline-model')
    monkeypatch.setattr('cs2story.writer._send', lambda *args: json.dumps({
        '0': {'supported': False, 'reason': 'The interval does not establish a trade opportunity.'}}))
    with pytest.raises(ValueError, match='trade opportunity'):
        _review('offline-model', 'test-key', section, rows)


def test_coaching_retries_retain_prior_corrections_and_accepted_subjects(match, monkeypatch):
    report = build_story(match, player='1')
    report['rounds'] = report['rounds'][:1]
    report['feedback']['rounds'] = [e for e in report['feedback']['rounds']
                                    if e['round'] == report['rounds'][0]['round']]
    report['feedback']['overall'] = []
    original = copy.deepcopy(report)
    packets = []
    review_counts = {}
    monkeypatch.setenv('OPENAI_API_KEY', 'offline-test-key')
    monkeypatch.setattr('cs2story.coach.load_environment', lambda: None)

    def send(body, key):
        assert FEEDBACK_TIMING_RULES in body['instructions']
        packet = json.loads(body['input'])
        packets.append(packet)
        return json.dumps({name: {'sentences': [{
            'text': 'Practice 30 small corrections; aim for 24/30 first-shot head hits.' if section.get('practice_plan') else 'Review whether support was available.', 'phase': 'feedback',
            'fact_ids': [section['practice_plan'][0]['id'] if section.get('practice_plan') else section['facts'][0]['id']]}]}
            for name, section in packet['sections'].items()})

    def review(model, key, section, sentences):
        fid = section['facts'][0]['id']
        count = review_counts[fid] = review_counts.get(fid, 0) + 1
        if fid.startswith('metrics:player:') and count < 3:
            raise ValueError(['Unsupported tactical certainty', 'Incorrect survivor count'][count - 1])
        return {'0': {'supported': True, 'reason': ''}}

    monkeypatch.setattr('cs2story.coach._send', send)
    monkeypatch.setattr('cs2story.coach._review', review)
    result = enhance_feedback(report, 'offline-model')
    assert len(packets) == 3
    subject = next(iter(packets[-1]['sections']))
    assert subject.startswith('player:')
    assert packets[-1]['revision']['prior_problems'][subject] == [
        'Unsupported tactical certainty', 'Incorrect survivor count']
    assert all(name.startswith('player:') for name in packets[-1]['sections'])
    assert all(count == 1 for fid, count in review_counts.items() if fid.startswith('metrics:team:'))
    assert report == original and result['evidence'] == original['evidence']
    assert result['feedback']['model_review']['fallback_sections'] == []
