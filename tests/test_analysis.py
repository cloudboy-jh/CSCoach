import copy
from collections import Counter

import pytest

from cs2story.analysis import attach_context, progression
from cs2story.coach import feedback_sections, validate_feedback
from cs2story.story import build_story


def test_scores_follow_rosters_through_swap(match):
    rows = progression(match)
    assert rows[0]['score_before'] == {}
    assert rows[1]['score_before'] == rows[0]['score_after']
    assert rows[1]['side_teams'] != rows[0]['side_teams']
    report = build_story(match, player='1')
    assert any('sides change' in f['text'] for f in report['summary_facts'])
    assert all(ref in report['evidence'] for entry in report['feedback']['rounds'] + report['feedback']['overall'] for f in entry['analysis_facts'] for ref in f['evidence_ids'])


def test_context_sidecar_checks_identity_and_result(match):
    context = {'source_url': 'https://example.com/match', 'map_name': match.map_name,
               'players': [p.name for p in match.players], 'score': {label: sum(match.teams.get(r.winner) == label for r in match.rounds) for label in match.teams.values()},
               'description': 'An explicitly supplied fixture context.', 'format': 'custom two-round fixture'}
    attach_context(match, context)
    report = build_story(match, player='1')
    assert report['evidence']['m:broadcast']['source_url'] == context['source_url']
    assert 'custom two-round fixture' in report['summary']
    bad = copy.deepcopy(context)
    bad['map_name'] = 'de_nuke'
    with pytest.raises(ValueError, match='map/roster'): attach_context(match, bad)
    bad = copy.deepcopy(context)
    bad['score'][match.teams['A']] = 13
    with pytest.raises(ValueError, match='result'): attach_context(match, bad)


def test_feedback_requires_distinct_claim_types(match):
    report = build_story(match, player='1')
    sections, _ = feedback_sections(report['feedback']['rounds'][:1])
    section = next(iter(sections.values()))
    fid = section['facts'][0]['id']
    with pytest.raises(ValueError, match='labels'):
        validate_feedback(section, {'sentences': [{'text': 'A great tactical decision.', 'phase': 'feedback', 'fact_ids': [fid]}]})
    with pytest.raises(ValueError, match='separate'):
        validate_feedback(section, {'sentences': [{'text': 'Observed: Recorded output.', 'phase': 'feedback', 'fact_ids': [fid]}]})


@pytest.mark.parametrize('supported', [True, False])
def test_model_feedback_preserves_metrics_and_canonical_evidence(match, monkeypatch, supported):
    import json
    from cs2story.coach import enhance_feedback
    report = build_story(match, player='1')
    original = copy.deepcopy(report)
    def send(body, key):
        sections = json.loads(body['input'])['sections']
        result = {name: {'sentences': [
            {'text': 'Observed: ' + section['facts'][0]['text'], 'phase': 'feedback', 'fact_ids': [section['facts'][0]['id']]},
            {'text': 'Interpretation: These totals describe recorded contributions.', 'phase': 'feedback', 'fact_ids': [section['facts'][0]['id']]},
            {'text': 'Practice 30 small corrections; aim for 24/30 first-shot head hits.' if section.get('practice_plan') else 'Review question: What does playback show about these engagements?',
             'phase': 'feedback', 'fact_ids': [section['practice_plan'][0]['id'] if section.get('practice_plan') else section['facts'][0]['id']]}
        ]} for name, section in sections.items()}
        for name, section in sections.items():
            if section.get('scene_style') == 'player_summary':
                fid = section['facts'][0]['id']
                result[name]['sentences'][0]['text'] = 'Focus on preparing your next recorded engagement.'
                result[name]['sentences'][1]['text'] = 'Your live contributions included damage and completed objectives.'
                result[name]['sentences'] += [{'text': text, 'phase': 'feedback', 'fact_ids': [fid]} for text in (
                    'Track your objective contributions in the next match.',
                    'Use those contributions as a baseline when planning the next objective attempt.')]
        return json.dumps(result)
    def review(*args):
        if not supported: raise ValueError('Unsupported inference')
        return {'0': {'supported': True, 'reason': ''}}
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    monkeypatch.setattr('cs2story.coach._send', send)
    monkeypatch.setattr('cs2story.coach._review', review)
    if not supported:
        from cs2story.writer import GenerationError
        with pytest.raises(GenerationError, match='no report was published') as exc:
            enhance_feedback(report, 'test-model')
        assert exc.value.diagnostics['unresolved'] and report == original
        return
    result = enhance_feedback(report, 'test-model')
    assert report == original
    assert result['evidence'] == original['evidence']
    for a, b in zip(result['feedback']['rounds'] + result['feedback']['overall'], original['feedback']['rounds'] + original['feedback']['overall']):
        assert a['metrics'] == b['metrics'] and a['analysis_facts'] == b['analysis_facts']
        assert bool(a.get('narrative')) == supported
        if supported:
            assert all(ref in result['evidence'] for sentence in a['narrative'] for ref in sentence['evidence_ids'])
    if not supported:
        assert result['feedback']['model_review']['fallback_sections']
