"""Reproducible match situations, derived only from recorded live events."""
from collections import Counter


def progression(match):
    score = Counter()
    rows = []
    for r in match.rounds:
        before = dict(score)
        if r.winner:
            score[r.winner] += 1
        rows.append({'round': r.number, 'score_before': before, 'score_after': dict(score),
                     'winner': r.winner, 'side_teams': r.side_teams,
                     'evidence_ids': [f'r:{x.number}' for x in match.rounds if x.number <= r.number]})
    return rows


def score_text(match, score):
    return ', '.join(f'{label} {score.get(t, 0)}' for t, label in match.teams.items())


def arc_facts(match):
    rows = progression(match)
    facts = []
    def add(text, ids):
        facts.append({'id': f'arc:{len(facts)}', 'text': text, 'evidence_ids': ids})
    context = match.broadcast_context
    if context:
        add(context['description'], ['m:broadcast'])
    previous = None
    streak = []
    for r, row in zip(match.rounds, rows):
        if r.live_tick is None:
            continue
        if previous is None:
            sides = '; '.join(f'{match.teams[t]} starts on {"Terrorist" if side == "2" else "Counter-Terrorist"}'
                              for side, t in r.side_teams.items())
            add(sides + '.', [f'r:{r.number}'])
        elif r.side_teams != previous.side_teams:
            before = next(x for x in rows if x['round'] == previous.number)
            add(f'Before round {r.number}, the recorded sides change with the score at {score_text(match, before["score_after"])}.', before['evidence_ids'] + [f'r:{r.number}'])
        previous = r
        if r.winner:
            if streak and streak[-1].winner != r.winner:
                if len(streak) >= 3:
                    add(f'{match.teams[streak[0].winner]} wins {len(streak)} consecutive recorded rounds, from round {streak[0].number} through round {streak[-1].number}.', [f'r:{x.number}' for x in streak])
                streak = []
            streak.append(r)
        else:
            streak = []
    if len(streak) >= 3:
        add(f'{match.teams[streak[0].winner]} closes the recorded portion with {len(streak)} consecutive round wins, from round {streak[0].number} through round {streak[-1].number}.', [f'r:{x.number}' for x in streak])
    return facts


def situation_facts(match, r, members, enemy):
    names = {p.id: p.name for p in match.players}
    rows = progression(match)
    row = next(x for x in rows if x['round'] == r.number)
    facts = []
    def add(text, ids):
        facts.append({'id': f'situation:{r.number}:{len(facts)}', 'text': text, 'evidence_ids': ids})
    add(f'Round {r.number} begins at {score_text(match, row["score_before"])} and ends at {score_text(match, row["score_after"])}. ' +
        (f'{match.teams[r.winner]} wins: {r.reason}.' if r.winner else 'No winner is recorded.'), row['evidence_ids'])
    index = match.rounds.index(r)
    if index and r.side_teams != match.rounds[index-1].side_teams:
        add(f'Round {r.number} is the first recorded round after a side change.', [f'r:{match.rounds[index-1].number}', f'r:{r.number}'])
    for side, t in r.side_teams.items():
        if any(p.id in members and p.team == t for p in match.players):
            add(f'{match.teams[t]} plays the {"Terrorist" if side == "2" else "Counter-Terrorist"} side in this round.', [f'r:{r.number}'])
    if r.live_tick is None:
        return facts
    deaths = [e for e in sorted(r.events, key=lambda e: (e.tick, e.id))
              if e.kind == 'player_death' and enemy(e) and r.live_tick <= e.tick <= (r.end_tick or r.observed_until)]
    death_ticks = {}
    for e in r.events:
        if e.kind == 'player_death' and e.tick >= r.live_tick:
            death_ticks[e.target] = min(death_ticks.get(e.target, e.tick), e.tick)
    for e in deaths:
        if e.actor in members or e.target in members:
            phase = 'After their death, ' if death_ticks.get(e.actor, e.tick) < e.tick else 'During live play, '
            loc = f' at {e.place}' if e.place else ''
            add(f'{phase}{names[e.actor]} eliminates {names[e.target]} with {e.weapon or "an unspecified weapon"}{loc} at {(e.tick-r.live_tick)/match.tick_rate:.1f} seconds.', [e.id])
    if deaths:
        first = deaths[0]
        add(f'The first recorded live enemy elimination is {names[first.actor]} killing {names[first.target]} at {(first.tick-r.live_tick)/match.tick_rate:.1f} seconds. ' +
            ('The opening killer belongs to the selected subject.' if first.actor in members else 'The opening victim belongs to the selected subject.' if first.target in members else 'Neither participant belongs to the selected subject.'), [first.id])
    for victim in deaths:
        if victim.target not in members:
            continue
        replies = [e for e in deaths if victim.tick < e.tick <= victim.tick + 5 * match.tick_rate
                   and e.target == victim.actor and e.actor in members and death_ticks.get(e.actor, e.tick) >= e.tick]
        if replies:
            reply = replies[0]
            add(f'Within {(reply.tick-victim.tick)/match.tick_rate:.1f} seconds of {names[victim.target]} being killed by {names[victim.actor]}, selected teammate {names[reply.actor]} kills that attacker. This is a recorded five-second response window, not proof of a planned trade.', [victim.id, reply.id])
    kills = Counter(e.actor for e in deaths if e.actor in members and death_ticks.get(e.actor, e.tick) >= e.tick)
    for pid, n in kills.items():
        if n >= 2:
            add(f'{names[pid]} records {n} live enemy eliminations in round {r.number}; ' +
                (f'{match.teams[r.winner]} wins the round.' if r.winner else 'the result is missing.') +
                (f' This includes the opening elimination and {n-1} subsequent live eliminations.' if deaths and deaths[0].actor == pid else ''),
                [e.id for e in deaths if e.actor == pid and death_ticks.get(e.actor, e.tick) >= e.tick] + [f'r:{r.number}'])
    for e in r.events:
        if e.kind not in {'bomb_planted', 'bomb_defused', 'bomb_exploded'} or not r.live_tick <= e.tick <= (r.end_tick or r.observed_until):
            continue
        who = names.get(e.actor, 'The recorded objective')
        location = (f' at {e.place or "an unspecified location"}' if e.kind != 'bomb_exploded' else '')
        add(f'{who}: {e.kind.replace("_", " ")}{location}; ' +
            (f'{match.teams[r.winner]} wins the round.' if r.winner else 'no result is recorded.'), [e.id, f'r:{r.number}'])
    return facts


def attach_context(match, context):
    """Reject sidecars for a different map/roster/result before supplying their prose."""
    required = {'source_url', 'map_name', 'players', 'score', 'description', 'format'}
    if not isinstance(context, dict) or not required <= set(context):
        raise ValueError('Context requires source_url, map_name, players, score, description and format')
    if not str(context['source_url']).startswith('https://'):
        raise ValueError('Context requires an HTTPS source URL')
    if not all(isinstance(context[k], str) and context[k].strip() for k in ['map_name', 'description', 'format']):
        raise ValueError('Context map, description and format must be nonempty text')
    if 'game_mode' in context and (not isinstance(context['game_mode'], str) or not context['game_mode'].strip()):
        raise ValueError('Context game_mode must be nonempty text when supplied')
    if not isinstance(context['players'], list) or not all(isinstance(x, str) for x in context['players']):
        raise ValueError('Context players must be display names')
    if context['map_name'] != match.map_name or sorted(context['players']) != sorted(p.name for p in match.players):
        raise ValueError('Context map/roster does not match the parsed demo')
    observed = Counter(match.teams[r.winner] for r in match.rounds if r.winner)
    if {label: observed[label] for label in match.teams.values()} != context['score']:
        raise ValueError('Context result does not match the parsed demo')
    match.broadcast_context = context.copy()
    return match
