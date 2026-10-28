import copy
import json

import pytest

from cs2story.story import build_story
from cs2story.presentation import dossier, writer_groups, validate_passage
from cs2story.writer import _review, run_groups, REQUEST_LOG


def test_reader_dossier_names_rosters_and_scores_through_side_change(match):
    report = build_story(match, player='1')
    before = copy.deepcopy(report)
    brief = dossier(report, 2)
    assert report == before
    assert brief['roster'][0]['name']
    rows = brief['chronological_scoreboard']
    assert rows[0]['sides']['T'] == match.teams['A']
    assert rows[1]['sides']['CT'] == match.teams['A']
    assert rows[1]['score_before'] == rows[0]['score_after']
    assert brief['current_round']['round'] == 2


def test_editorial_selection_keeps_evidence_without_mandatory_inventory(match):
    report = build_story(match, player='1')
    original = copy.deepcopy(report)
    groups = writer_groups(report)
    assert report['evidence'] == original['evidence']
    assert report['summary_facts'] == original['summary_facts']
    for scene, old in zip(report['rounds'], original['rounds']):
        assert scene['lives'][0]['facts'] == old['lives'][0]['facts']
    life = groups[1][0]['player:1']
    assert not any('begins on' in f['text'] for f in life['facts'] if not f.get('background'))
    assert all(ref in report['evidence'] for f in report['presentation_facts'] for ref in f['evidence_ids'])


def test_round_framing_cannot_expand_into_a_second_overview(match):
    report = build_story(match, player='1')
    section = writer_groups(report)[1][0]['context']
    candidate = {'sentences': [{'text': 'Repeated match history. ' * 15,
        'phase': 'context', 'fact_ids': [section['facts'][0]['id']]}]}
    with pytest.raises(ValueError, match='maximum 35'):
        validate_passage(section, candidate)


def test_conditional_review_is_not_rejected_as_observed_movement(match):
    report = build_story(match, player='1')
    fact = report['rounds'][0]['lives'][0]['facts'][0]
    section = {'kind': 'feedback', 'contract_version': 2, 'facts': [fact], 'required_fact_ids': []}
    result = validate_passage(section, {'sentences': [{'text': 'If a route was available, could support have arrived before this engagement?',
        'phase': 'feedback', 'fact_ids': [fact['id']]}]})
    assert result[0]['evidence_ids'] == fact['evidence_ids']


def test_new_reviewer_has_shared_context_and_no_legacy_label_contract(match, monkeypatch):
    report = build_story(match, player='1')
    section = writer_groups(report)[1][0]['player:1']
    section['kind'] = 'feedback'
    fact = section['facts'][0]
    sentence = {'text': 'An unsupported tactical claim.', 'phase': 'feedback', 'fact_ids': [fact['id']], 'evidence_ids': fact['evidence_ids']}
    def send(body, key):
        supplied = json.loads(body['input'])
        assert supplied['reader_dossier']['teams'] == report['match_context']['teams']
        assert supplied['section_facts']
        assert 'explicitly labelled Interpretation' not in body['instructions']
        assert 'evidence_ids' not in supplied['sentences'][0]['cited_facts'][0]
        return json.dumps({'0': {'supported': False, 'reason': 'The outcome does not establish that tactical opportunity.'}})
    monkeypatch.setattr('cs2story.writer._send', send)
    with pytest.raises(ValueError, match='tactical opportunity'):
        _review('test-model', 'test-key', section, [sentence])


def test_parallel_generation_preserves_request_context_and_group_order(monkeypatch):
    monkeypatch.setenv('CS2_GENERATION_WORKERS', '3')
    log = []
    def work(n):
        assert REQUEST_LOG.get() is log
        REQUEST_LOG.get().append({'group': n})
        return n * 2
    assert run_groups([1, 2, 3], work, log) == [2, 4, 6]
    assert {r['group'] for r in log} == {1, 2, 3}


def test_example_endpoint_never_serves_an_old_local_report(match, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from cs2story.server import app
    path = tmp_path / 'example.json'
    monkeypatch.setattr('cs2story.server.CURRENT_REPORT', path)
    with TestClient(app) as client:
        assert client.get('/api/examples/current').status_code == 404
        path.write_text(json.dumps(build_story(match, player='1')))
        assert client.get('/api/examples/current').status_code == 409


def test_continuous_story_contract_separates_setting_team_rounds_and_conclusion(match):
    report = build_story(match, player='1')
    groups = writer_groups(report)
    opening = groups[0][0]['opening']
    setting = json.loads(opening['facts'][0]['text'])
    assert setting['teams'] == match.teams
    assert len(setting['roster']) == len(match.players)
    assert 'score_after' not in setting and 'chronological_scoreboard' not in setting
    assert groups[0][0]['conclusion']['reader_dossier']['chronological_scoreboard']
    for sections, _ in groups[1:]:
        team = sections['team_round']
        for fact in team['facts']:
            if fact['id'].startswith('team:'):
                assert fact['phase'] == 'live'
                assert all(report['evidence'][ref]['phase'] == 'live' for ref in fact['evidence_ids'])
    deferred = {ref for scene in report['rounds'] for life in scene['lives']
                for f in life['facts'] if f['phase'] != 'live' for ref in f['evidence_ids']}
    assert not any(ref in deferred for f in report['presentation_facts']
                   if f['id'].startswith('team:') for ref in f['evidence_ids'])
    assert all(ref in report['evidence'] for f in report['presentation_facts'] for ref in f['evidence_ids'])


def test_continuous_export_keeps_team_context_and_conclusion_in_reading_order(match):
    from cs2story.story import markdown
    report = build_story(match, player='1')
    report['opening_narrative'] = [{'text': 'Setting before action.', 'evidence_ids': ['m:context']}]
    report['conclusion_narrative'] = [{'text': 'A closing consequence.', 'evidence_ids': ['r:2']}]
    for r in report['rounds']:
        r['team_narrative'] = [{'text': f"Team contest in round {r['round']}.", 'evidence_ids': [f"r:{r['round']}"]}]
    text = markdown(report, False)
    assert text.index('Setting before action') < text.index('### ' + report['rounds'][0]['lives'][0]['player'] + ' ·') < text.index('Team contest in round 1') < text.index('Team contest in round 2') < text.index('A closing consequence')
    for p in match.players:
        assert p.name in text


def test_player_trace_sources_and_paragraphs_preserve_death_boundary(match):
    from cs2story.narrative import passage_text, schema_for
    report = build_story(match, player='1')
    section = writer_groups(report)[1][0]['player:1']
    assert section['scene_style'] == 'player_trace'
    trace = report['rounds'][0]['lives'][0]['trace_facts']
    assert trace and all(f['tick'] <= report['rounds'][0]['lives'][0]['end_tick'] for f in trace)
    assert all(ref in report['evidence'] for f in trace for ref in f['evidence_ids'])
    required = schema_for({'life':section})['properties']['life']['properties']['sentences']['items']['required']
    assert 'paragraph' in required
    fact = trace[0]
    narrow = {**section, 'facts':[fact], 'required_fact_ids':[]}
    rows = [{'text':'The opening is established.', 'fact_ids':[fact['id']], 'phase':'live','paragraph':1},
            {'text':'The next exchange begins.', 'fact_ids':[fact['id']], 'phase':'live','paragraph':2}]
    result = validate_passage(narrow, {'sentences':rows})
    assert passage_text(result) == 'The opening is established.\n\nThe next exchange begins.'
    rows[0]['paragraph'] = 2
    with pytest.raises(ValueError, match='paragraphs'):
        validate_passage(narrow, {'sentences':rows})


def test_trace_carries_smoke_flags_and_distinct_actor_target_positions(match):
    from cs2story.player_trace import player_trace
    round_ = match.rounds[0]
    player = match.players[0]
    kill = next(e for e in round_.events if e.kind == 'player_death' and e.actor == player.id and e.target != player.id)
    kill.place = 'Ramp'; kill.target_place = 'BombsiteB'; kill.data['thrusmoke'] = True
    trace = player_trace(match,round_,player,round_.live_tick,kill.tick)
    record = next(row for f in trace if f['kind']=='combat_exchange'
                  for row in json.loads(f['text'])['events'] if row['kind']=='player_death' and row['actor']['name']==player.name)
    assert record['actor_place']=='Ramp' and record['target_place']=='BombsiteB'
    assert record['shot_context']['thrusmoke'] is True
    state = next(json.loads(f['text']) for f in trace if f['kind']=='player_state')
    assert 'horizontal_speed_units_per_second' not in state
    assert 'weapon_inspection_state' not in state  # Missing is not false or inferred.


def test_round_recap_cannot_be_mislabelled_as_post_round(match):
    report = build_story(match,player='1');section=writer_groups(report)[1][0]['player:1']
    brief=next(f for f in section['facts'] if f['id'].startswith('brief:'))
    with pytest.raises(ValueError,match='actual post-round event'):
        validate_passage({**section,'required_fact_ids':[]},{'sentences':[{
            'text':'After the round is decided, the scoreboard shows the win.',
            'fact_ids':[brief['id']],'phase':'post_round','paragraph':1}]})


def test_trace_firing_span_excludes_knife_and_grenade_events(match):
    from cs2story.models import Event
    from cs2story.player_trace import player_trace
    round_ = match.rounds[0]
    player = match.players[0]
    round_.events = [Event(id=f'fire:{i}', tick=round_.live_tick+i,
                           kind='weapon_fire', actor=player.id, weapon=weapon)
                     for i, weapon in enumerate(['ak47', 'knife_karambit', 'smokegrenade', 'c4', 'glock'])]
    trace = player_trace(match, round_, player, round_.live_tick, round_.live_tick+10)
    span = next(f for f in trace if f['kind']=='firing_span')
    assert json.loads(span['text'])['fire_events'] == 2
    assert span['evidence_ids'] == ['fire:0', 'fire:4']


@pytest.mark.parametrize('timing', ['At 22.2 seconds,', 'After 20 seconds,', 'At 1:05,'])
def test_narration_keeps_numeric_timing_in_evidence(match, timing):
    report = build_story(match, player='1')
    section = writer_groups(report)[1][0]['player:1']
    fact = section['facts'][0]
    section = {**section, 'required_fact_ids':[]}
    row = {'text':timing+' the fight ends.', 'fact_ids':[fact['id']], 'phase':'live', 'paragraph':1}
    with pytest.raises(ValueError, match='numeric timestamps'):
        validate_passage(section, {'sentences':[row]})
    row['text'] = 'Barely a moment later, the fight ends.'
    assert validate_passage(section, {'sentences':[row]})[0]['text'] == row['text']


def test_caster_story_supports_short_beats_and_seven_paragraphs(match):
    from cs2story.narrative import schema_for, passage_text
    report = build_story(match, player='1')
    section = writer_groups(report)[1][0]['player:1']
    shape = schema_for({'player':section})['properties']['player']['properties']['sentences']
    assert shape['maxItems'] == 32
    assert shape['items']['properties']['paragraph']['enum'] == list(range(1,8))
    fact = section['facts'][0]
    rows = [{'text':'Not a kill. Just rude.', 'fact_ids':[fact['id']], 'phase':'live', 'paragraph':i}
            for i in range(1,8)]
    result = validate_passage({**section,'required_fact_ids':[]},{'sentences':rows})
    assert len(passage_text(result).split('\n\n')) == 7
    rows[-1]['paragraph'] = 8
    with pytest.raises(ValueError, match='paragraphs'):
        validate_passage({**section,'required_fact_ids':[]},{'sentences':rows})


@pytest.mark.parametrize('kind,total,point', [
    ('life',180,45), ('opening',70,40), ('conclusion',90,40),
    ('team_round',45,45), ('overview',120,40), ('feedback',120,55),
    ('match_review',280,50),
])
def test_generation_rejects_long_bullets_and_passages_without_truncation(kind,total,point):
    from cs2story.writing_style import validate_concision
    rows = [{'text': 'word ' * (point+1), 'fact_ids': ['keep'], 'phase': kind}]
    original = copy.deepcopy(rows)
    with pytest.raises(ValueError, match='bullet 1|maximum'):
        validate_concision(kind, rows)
    assert rows == original
    rows = [{'text': 'word ' * point}] * (total // point + 1)
    with pytest.raises(ValueError, match=f'maximum {total}'):
        validate_concision(kind, rows)
    validate_concision(kind, [{'text': 'Short supported finding.'}])
