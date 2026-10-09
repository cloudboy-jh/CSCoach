import copy

from cs2story.round_state import reconstruct_round, consequence_facts
from cs2story.story import build_story


def test_missing_exact_opening_sample_leaves_counts_unknown(match):
    r = copy.deepcopy(match.rounds[0])
    r.samples = [s for s in r.samples if s.player != match.players[0].id]
    state = reconstruct_round(match, r)
    assert state['coverage'] == 'incomplete_or_respawn'
    assert all(row['alive_before'] is None and row['alive_after'] is None for row in state['transitions'])
    assert not consequence_facts(match, r, {p.id for p in match.players}, state)


def test_state_references_resolve_and_stop_at_result(match):
    report = build_story(match, player='1')
    for scene in report['rounds']:
        r = next(r for r in match.rounds if r.number == scene['round'])
        assert all(row['tick'] <= r.end_tick for row in scene['state']['transitions'])
        assert all(ref in report['evidence'] for row in scene['state']['transitions'] for ref in row['evidence_ids'])


def test_professional_final_round_consequences():
    from pathlib import Path
    import pytest
    from cs2story.cli import load
    path = Path(__file__).resolve().parent.parent / 'data/katowice-nuke-context.json'
    if not path.exists(): pytest.skip('Normalize the professional fixture first')
    match = load(str(path))
    r = match.rounds[-1]
    state = reconstruct_round(match, r)
    assert state['starting_alive'] == {'A': 5, 'B': 5}
    assert state['transitions'][-1]['alive_before'] == {'A': 4, 'B': 1}
    assert state['transitions'][-1]['alive_after'] == {'A': 4, 'B': 0}
    pid = next(p.id for p in match.players if p.name == 'ZywOo')
    facts = consequence_facts(match, r, {pid}, state)
    assert len(facts) == 4
    assert 'final living opponent' in facts[-1]['text']
