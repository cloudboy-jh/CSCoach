"""A minimal event-sourced round state; unknown starts never become guessed counts."""
from collections import Counter


def reconstruct_round(match, r):
    if r.live_tick is None:
        return {'round': r.number, 'coverage': 'no_live_start', 'transitions': []}
    opening = {s.player: s for s in r.samples if s.tick == r.live_tick}
    expected = {p.id for p in match.players}
    complete = set(opening) == expected and all(str(s.side) in r.side_teams for s in opening.values())
    # A revival invalidates the no-respawn state model rather than fabricating counts.
    killed = set()
    for e in sorted(r.events, key=lambda e: (e.tick, e.id)):
        if r.live_tick <= e.tick <= (r.end_tick or r.observed_until) and e.kind == 'player_death':
            killed.add(e.target)
            if any(s.player == e.target and s.alive and e.tick < s.tick <= (r.end_tick or r.observed_until) for s in r.samples):
                complete = False
    alive = {pid for pid, s in opening.items() if s.alive}
    roster = {pid: r.side_teams[str(s.side)] for pid, s in opening.items() if str(s.side) in r.side_teams}
    refs = [s.id for s in opening.values()]
    plant_refs = []
    bomb = 'not_recorded_planted'
    def counts():
        c = Counter(roster[pid] for pid in alive if pid in roster)
        return {t: c[t] for t in match.teams} if complete else None
    transitions = []
    for e in sorted(r.events, key=lambda e: (e.tick, e.id)):
        if not r.live_tick <= e.tick <= (r.end_tick or r.observed_until): continue
        if e.kind not in {'player_death', 'bomb_planted', 'bomb_defused', 'bomb_exploded'}: continue
        before = counts()
        actor_alive = e.actor in alive if complete and e.actor else None
        previous_bomb = bomb
        if e.kind == 'player_death':
            alive.discard(e.target)
            refs.append(e.id)
        else:
            bomb = {'bomb_planted': 'planted', 'bomb_defused': 'defused', 'bomb_exploded': 'exploded'}[e.kind]
            plant_refs.append(e.id)
        transitions.append({'event_id': e.id, 'tick': e.tick,
            'elapsed_seconds': round((e.tick-r.live_tick)/match.tick_rate, 3),
            'kind': e.kind, 'actor': e.actor, 'target': e.target,
            'actor_alive_before': actor_alive,
            'phase': 'after_death' if actor_alive is False else 'live',
            'alive_before': before, 'alive_after': counts(),
            'bomb_before': previous_bomb, 'bomb_after': bomb,
            'evidence_ids': list(dict.fromkeys([*refs, *plant_refs, e.id]))})
    return {'round': r.number, 'coverage': 'complete_opening_no_observed_respawn' if complete else 'incomplete_or_respawn',
            'starting_alive': {t: sum(s.alive and r.side_teams.get(str(s.side)) == t for s in opening.values()) for t in match.teams} if complete else None,
            'winner': r.winner, 'result_tick': r.end_tick, 'transitions': transitions,
            'limitations': ['Alive counts require every participant at the exact live-start tick and no observed respawn.',
                            'This state does not establish visibility, economy, intent or available tactical options.']}


def consequence_facts(match, r, members, state):
    """Consequences use reconstructed state, rather than an LLM interpretation."""
    facts = []
    names = {p.id: p.name for p in match.players}
    for row in state['transitions']:
        if row['kind'] != 'player_death' or row['alive_after'] is None:
            continue
        if row['actor'] not in members and row['target'] not in members: continue
        target_team = next((t for side, t in r.side_teams.items()
                            if any(s.player == row['target'] and str(s.side) == side and s.tick == r.live_tick for s in r.samples)), None)
        if not target_team: continue
        before, after = row['alive_before'][target_team], row['alive_after'][target_team]
        if before == after: continue
        label = 'After their death, ' if row['phase'] == 'after_death' else ''
        text = label + f"{names.get(row['actor'], 'An unidentified actor')} eliminates {names[row['target']]}; {match.teams[target_team]}'s recorded alive count falls from {before} to {after}."
        if after == 0 and r.winner and row['tick'] == r.end_tick:
            text += f' This removes the final living opponent at the recorded result; {match.teams[r.winner]} wins the round.'
        facts.append({'id': f'consequence:{r.number}:{len(facts)}', 'text': text,
                      'tick': row['tick'], 'phase': row['phase'], 'evidence_ids': row['evidence_ids'] + [f'r:{r.number}']})
    return facts
