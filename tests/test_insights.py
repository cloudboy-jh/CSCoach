import copy
from pathlib import Path

import pytest

from cs2story.cli import load
from cs2story.story import build_story
from cs2story.insights import analyst_facts, select_candidates


def test_ranked_insights_resolve_to_unchanged_evidence_and_bound_overall_packet(match):
    before = match.model_dump()
    report = build_story(match, player='1')
    assert match.model_dump() == before
    for entry in report['feedback']['rounds'] + report['feedback']['overall']:
        facts = {f['id']: f for f in entry['analysis_facts']}
        assert len(facts) == len(entry['analysis_facts'])
        sent = {f['id'] for f in analyst_facts(entry)}
        assert len(entry['insight_candidates']) <= (8 if entry['round'] is None else 3)
        for c in entry['insight_candidates']:
            assert set(c['observation_fact_ids'] + c['consequence_fact_ids']) <= sent
            assert all(ref in report['evidence'] for ref in c['evidence_ids'])
            assert c['missing_context'] and c['coverage']
        assert all(ref in report['evidence'] for f in facts.values() for ref in f['evidence_ids'])


def test_missing_equipment_does_not_become_zero_or_an_eco_label(match):
    report = build_story(match, player='1')
    for entry in report['feedback']['rounds']:
        assert not any(':equipment:' in f['id'] or ':equipment_comparison' in f['id'] for f in entry['analysis_facts'])


def test_partial_opening_cannot_supply_complete_roster_equipment(match):
    m = copy.deepcopy(match)
    r = m.rounds[0]
    for s in r.samples:
        if s.tick == r.live_tick:
            s.equipment_value = 1000; s.balance = 0; s.defuse_kit = False
    r.samples = [s for s in r.samples if not (s.tick == r.live_tick and s.player == '2')]
    report = build_story(m, player='1')
    entry = next(e for e in report['feedback']['rounds'] if e['round'] == r.number and e['subject_type'] == 'player')
    assert not any(':equipment:' in f['id'] for f in entry['analysis_facts'])


def test_selection_is_deterministic_and_diverse():
    candidates = [{'id': str(i), 'round': 1 + i // 3, 'kind': 'closer', 'salience': 90} for i in range(12)]
    assert select_candidates(candidates) == select_candidates(list(reversed(candidates)))
    assert len(select_candidates(candidates)) == 3
    assert sum(c['round'] == 1 for c in select_candidates(candidates)) <= 2


@pytest.mark.integration
def test_real_professional_equipment_clock_and_bomb_timing():
    path = Path(__file__).resolve().parent.parent / 'data/vitality-vs-spirit-m2-nuke.dem'
    if not path.exists(): pytest.skip('Download professional demo fixture first')
    from cs2story.parser import parse_demo
    match = parse_demo(path)
    r = match.rounds[7]
    assert r.time_limit_seconds == 115
    opening = [s for s in r.samples if s.tick == r.live_tick]
    assert len(opening) == 10 and all(s.inventory is not None and s.balance is not None for s in opening)
    assert sum(s.equipment_value for s in opening if s.side == 2) == 25300
    assert sum(s.equipment_value for s in opening if s.side == 3) == 28150
    assert sum(s.balance for s in opening if s.side == 2) == 6850
    zywoo = next(p.id for p in match.players if p.name == 'ZywOo')
    sample = next(s for s in opening if s.player == zywoo)
    assert 'AK-47' in sample.inventory and sample.armor == 100 and sample.helmet
    report = build_story(match, player='ZywOo')
    team = next(e for e in report['feedback']['rounds'] if e['round'] == 8 and e['subject_type'] == 'team')
    assert team['insight_candidates'][0]['kind'] == 'clock_loss'
    assert any('Team Vitality records 4 live enemy eliminations' in f['text'] for f in team['analysis_facts'])
    player = next(e for e in report['feedback']['rounds'] if e['round'] == 8 and e['subject_type'] == 'player')
    assert any('ZywOo records 2 live enemy eliminations, but Team Vitality loses' in f['text'] for f in player['analysis_facts'])
    assert any('2-against-1' in f['text'] for f in team['analysis_facts'])
    overall = next(e for e in report['feedback']['overall'] if e['subject_type'] == 'team')
    assert any(c['round'] == 18 and c['kind'] == 'round_closer' for c in overall['insight_candidates'])
    assert len(analyst_facts(overall)) < len(overall['analysis_facts']) / 4
    for entry in report['feedback']['rounds']:
        for fact in entry['analysis_facts']:
            if ':bomb_timing:' not in fact['id']: continue
            events = [report['evidence'][ref] for ref in fact['evidence_ids']]
            assert len(events) == 2 and events[0]['kind'] == 'bomb_planted'
            duration = (events[1]['tick']-events[0]['tick']) / match.tick_rate
            assert f'{duration:.1f} seconds' in fact['text']
