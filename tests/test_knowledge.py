import json

import pytest

from cs2story.knowledge import tactical_reference, coverage_catalog
from cs2story.story import build_story
from cs2story.coach import enhance_feedback
from cs2story.analysis import attach_context


def reference(map_name='de_nuke', mode='professional_5v5', objective='bomb_objective'):
    return tactical_reference({'map': map_name, 'game_mode': mode, 'game_type': objective})


@pytest.mark.parametrize('mode', ['wingman', 'casual', 'deathmatch', 'arms_race', 'unknown', 'custom'])
def test_other_modes_do_not_inherit_five_player_strategy(mode):
    result = reference(mode=mode)
    assert result['coverage']['map_strategy'] == 'uncovered'
    assert not any(r['scope'].get('modes') for r in result['principles'])


def test_reference_selection_preserves_exact_map_and_objective_scope():
    assert any(r['id'].startswith('nuke.') for r in reference()['principles'])
    mirage = reference(map_name='de_mirage')
    assert any(r['id'].startswith('mirage.') for r in mirage['principles'])
    assert not any(r['id'].startswith('nuke.') for r in mirage['principles'])
    for map_name in ['workshop/custom_123', 'de_nuke_old', 'de_dust2']:
        r = reference(map_name=map_name)
        assert r['coverage']['map_strategy'] == 'uncovered'
        assert not any(p['scope'].get('maps') for p in r['principles'])
    dm = reference(mode='deathmatch', objective='unknown')
    assert all(not p['scope'].get('objectives') for p in dm['principles'])


def test_reference_provenance_and_mutation_are_isolated():
    r = reference()
    sources = {s['id'] for s in r['sources']}
    assert all(set(p['sources']) <= sources and p['judgment_requires'] and p['exceptions'] for p in r['principles'])
    r['principles'][0]['good_looks_like'] = 'changed'
    # Selected rules are copied, so callers cannot poison subsequent API packets.
    assert reference()['principles'][0]['good_looks_like'] != 'changed'
    plan = coverage_catalog()
    plan['planned_modes'].clear()
    assert coverage_catalog()['planned_modes']


def test_api_receives_reference_separately_from_observed_facts(match, monkeypatch):
    match.game_mode = 'professional_5v5'
    match.game_type = 'bomb_objective'
    report = build_story(match, player='1')
    packets = []
    def send(body, key):
        packet = json.loads(body['input'])
        packets.append(packet)
        assert 'tactical_reference' in body['instructions']
        for section in packet['sections'].values():
            assert section['tactical_reference']['principles']
            assert not any(f['id'].startswith(('aim.', 'mirage.', 'nuke.')) for f in section['facts'])
        raise ValueError('Deliberate offline fallback')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    monkeypatch.setattr('cs2story.coach._send', send)
    from cs2story.writer import GenerationError
    with pytest.raises(GenerationError, match='no report was published'):
        enhance_feedback(report, 'test-model')
    assert packets and report['knowledge_context']


def test_invalid_sidecar_mode_is_rejected_before_reference_selection(match):
    context = {'source_url': 'https://example.com/match', 'map_name': match.map_name,
               'players': [p.name for p in match.players],
               'score': {}, 'description': 'Test context', 'format': 'Unknown', 'game_mode': ['professional_5v5']}
    with pytest.raises(ValueError, match='game_mode'):
        attach_context(match, context)
