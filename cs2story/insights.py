"""Deterministic, ranked observations and consequences; no tactical grades."""
from collections import Counter

METHOD = {'version': 1, 'ranking': 'Editorial salience, not a performance rating',
          'weights': {'clock_loss': 100, 'objective_resolution': 95, 'round_closer': 90,
                      'equipment_disadvantage_win': 85, 'advantage_in_loss': 80,
                      'multi_elimination': 70, 'opening': 60},
          'complete_map_ending_bonus': 10,
          'limitations': ['Equipment values are recorded valuations, not purchase spend or win probabilities.',
                         'Timing is observed elapsed time, not an assumed bomb countdown.',
                         'Visibility, intent and alternative opportunities are unknown.']}


def round_insights(match, r, members, subject, state, analysis, metrics):
    facts, candidates = [], []
    opening = {s.player: s for s in r.samples if s.tick == r.live_tick}
    names = {p.id: p.name for p in match.players}
    selected_teams = {r.side_teams.get(str(opening[p].side)) for p in members if p in opening}
    selected_teams.discard(None)
    team = next(iter(selected_teams)) if len(selected_teams) == 1 else None
    label = names[next(iter(members))] if len(members) == 1 else match.teams.get(team, 'Selected players')
    prefix = f'insight:{r.number}:{subject}'
    def fact(kind, text, refs, tick=None, phase='live'):
        row = {'id': prefix + ':' + kind, 'text': text, 'tick': tick, 'phase': phase,
               'evidence_ids': list(dict.fromkeys(refs))}
        facts.append(row)
        return row
    def candidate(kind, observation, consequence, question, missing=()):
        rows = [*observation, *consequence]
        if not rows: return
        candidates.append({'id': prefix + ':candidate:' + kind, 'kind': kind, 'round': r.number,
            'subject': subject, 'phase': rows[0].get('phase', 'live'),
            'salience': METHOD['weights'][kind] + (10 if match.complete and r.number == match.rounds[-1].number else 0),
            'observation_fact_ids': [f['id'] for f in observation],
            'consequence_fact_ids': [f['id'] for f in consequence],
            'evidence_ids': list(dict.fromkeys(ref for f in rows for ref in f['evidence_ids'])),
            'coverage': state['coverage'], 'missing_context': ['visibility', 'communication', *missing],
            'review_question': question})
    if r.live_tick is None: return {'facts': [], 'candidates': []}
    result = fact('result', f"Round {r.number}: {match.teams[r.winner] if r.winner else 'No confirmed winner'}; {r.reason}.", [f'r:{r.number}'], r.end_tick)
    # Require every roster participant at the exact opening for team comparisons.
    complete = set(opening) == {p.id for p in match.players}
    equipment = {}
    if complete:
        for tid in match.teams:
            samples = [s for s in opening.values() if r.side_teams.get(str(s.side)) == tid]
            if not samples: continue
            amounts = {key: sum(getattr(s, key) for s in samples) if all(getattr(s, key) is not None for s in samples) else None
                       for key in ['equipment_value', 'balance']}
            equipment[tid] = amounts['equipment_value']
            details = []
            if amounts['equipment_value'] is not None: details.append(f"recorded equipment value ${amounts['equipment_value']:,}")
            if amounts['balance'] is not None: details.append(f"unspent cash ${amounts['balance']:,}")
            if all(s.defuse_kit is not None for s in samples): details.append(f"{sum(s.defuse_kit for s in samples)} defuse kits")
            if details:
                fact('equipment:' + tid, f"At round {r.number}'s live start, {match.teams[tid]} has " + ', '.join(details) + '. Equipment value is not money spent this round.', [s.id for s in samples], r.live_tick)
    for pid in sorted(members):
        s = opening.get(pid)
        if s is None: continue
        items = [item for item in (s.inventory or []) if 'knife' not in item.lower() and item not in {'Karambit', 'Bayonet', 'M9 Bayonet'}]
        details = []
        if items: details.append('inventory: ' + ', '.join(items))
        if s.armor is not None: details.append(f'{s.armor} armor')
        if s.helmet is not None: details.append('helmet present' if s.helmet else 'no helmet')
        if s.defuse_kit is not None: details.append('defuse kit present' if s.defuse_kit else 'no defuse kit')
        if details: fact('loadout:' + pid, f"At round {r.number}'s live start, {names[pid]} has " + '; '.join(details) + '.', [s.id], r.live_tick)
    if team and r.winner == team and len(equipment) == 2 and all(v is not None for v in equipment.values()):
        other = next(t for t in equipment if t != team)
        if equipment[team] < equipment[other]:
            row = fact('equipment_comparison', f"In round {r.number}, {match.teams[team]} starts with recorded equipment value ${equipment[team]:,}, below {match.teams[other]}'s ${equipment[other]:,}, and wins. This compares valuation, not tactical difficulty or purchase spend.", [s.id for s in opening.values()] + [f'r:{r.number}'], r.end_tick)
            candidate('equipment_disadvantage_win', [row], [result], 'What support and engagements produced this win with lower recorded opening equipment value?', ['purchase history'])
    bomb = [e for e in r.events if r.live_tick <= e.tick <= (r.end_tick or r.observed_until) and e.kind in {'bomb_planted', 'bomb_defused', 'bomb_exploded'}]
    plant = None
    for e in sorted(bomb, key=lambda e: (e.tick, e.id)):
        if e.kind == 'bomb_planted': plant = e
        elif plant:
            dt = (e.tick - plant.tick) / match.tick_rate
            label = 'defused' if e.kind == 'bomb_defused' else 'exploded'
            row = fact('bomb_timing:' + e.id, f"In round {r.number}, the bomb is {label} {dt:.1f} seconds after its recorded plant. This is observed elapsed time, not a configured countdown.", [plant.id, e.id], e.tick)
            # Shared objective context is relevant even when another player acts.
            candidate('objective_resolution', [row], [result], 'What did the available time and teammate positions permit between the plant and objective resolution?', ['bomb countdown setting', 'continuous positions'])
            plant = None
    if plant:
        stop = r.end_tick if r.end_tick is not None else r.observed_until
        row = fact('unresolved_plant_timing', f"In round {r.number}, {((stop-plant.tick)/match.tick_rate):.1f} seconds elapse from the recorded plant to {'the round result' if r.end_tick is not None else 'the final observation'}, without a recorded defuse or explosion in that interval.", [plant.id, f'r:{r.number}'], stop)
        candidate('objective_resolution', [row], [result], 'What did playback show between the plant and the recorded ending?', ['bomb countdown setting'])
    death_ticks = {pid: min(e.tick for e in r.events if e.kind == 'player_death' and e.target == pid)
                   for pid in members if any(e.kind == 'player_death' and e.target == pid for e in r.events)}
    live_kills = [t for t in state['transitions'] if t['kind'] == 'player_death' and t['actor'] in members and death_ticks.get(t['actor'], t['tick']) >= t['tick']
                  and next((e.actor_side != e.target_side and e.actor_side in {2, 3} and e.target_side in {2, 3} for e in r.events if e.id == t['event_id']), False)]
    kill_refs = [row['event_id'] for row in live_kills]
    if live_kills:
        row = fact('live_output', f"In round {r.number}, {label} records {len(live_kills)} live enemy eliminations; {'their roster wins' if team and r.winner == team else 'their roster loses' if team and r.winner else 'the outcome is unconfirmed'}.", kill_refs + [f'r:{r.number}'], live_kills[-1]['tick'])
        if len(live_kills) >= 2: candidate('multi_elimination', [row], [result], 'Which recorded eliminations changed the round state, and what prevented or completed the objective outcome?', ['continuous positions'])
    if team and r.winner and r.winner != team and r.end_tick is not None and r.reason == 'The round clock expires':
        row = fact('clock_loss', f"In round {r.number}, {label} records {metrics['live']['kills']} live enemy eliminations, but {match.teams[team]} loses when the recorded round clock expires. The recorded live interval lasts {((r.end_tick-r.live_tick)/match.tick_rate):.1f} seconds." + (f' The recorded round time setting is {r.time_limit_seconds} seconds.' if r.time_limit_seconds else ''), [f'r:{r.number}', *kill_refs], r.end_tick)
        candidate('clock_loss', [row], [result], 'When did remaining time limit objective options, and what positions and equipment were actually available?', ['continuous positions', 'alternative opportunities'])
    if team and r.winner and r.winner != team:
        advantage = next((t for t in state['transitions'] if t['alive_after'] and len(t['alive_after']) == 2 and t['alive_after'][team] > next(n for tid, n in t['alive_after'].items() if tid != team)), None)
        if advantage:
            other = next(t for t in advantage['alive_after'] if t != team)
            row = fact('advantage_loss', f"In round {r.number}, {match.teams[team]} has a recorded {advantage['alive_after'][team]}-against-{advantage['alive_after'][other]} living-player advantage after {((advantage['tick']-r.live_tick)/match.tick_rate):.1f} seconds, but {match.teams[r.winner]} wins.", [*advantage['evidence_ids'], f'r:{r.number}'], advantage['tick'])
            candidate('advantage_in_loss', [row], [result], 'How did the subsequent exchanges or objective timing change the recorded numerical advantage?', ['continuous positions'])
    for row in live_kills:
        if row['alive_after'] and team and all(n == 0 for tid, n in row['alive_after'].items() if tid != team) and row['tick'] == r.end_tick and r.winner == team:
            closer = fact('closer', f"In round {r.number}, {names[row['actor']]} removes the final living opponent at the recorded result, leaving {row['alive_after'][team]} living {match.teams[team]} players and completing the round win.", [*row['evidence_ids'], f'r:{r.number}'], row['tick'])
            candidate('round_closer', [closer], [result], 'What conditions supported the final engagement?', ['continuous positions'])
    # Existing typed opening fact includes actor, round outcome and explicit timing.
    opener = next((f for f in analysis if 'first recorded live enemy elimination' in f['text'] and 'Neither participant' not in f['text']), None)
    if opener: candidate('opening', [opener], [result], 'What information and support preceded the opening engagement?', ['continuous positions'])
    return {'facts': facts, 'candidates': sorted(candidates, key=lambda c: (-c['salience'], c['id']))}


def select_candidates(candidates, limit=8, per_round=2):
    """Bound the prompt, retaining varied moments without claiming statistical representativeness."""
    result, rounds, kinds = [], Counter(), Counter()
    for c in sorted(candidates, key=lambda c: (-c['salience'], c['round'], c['id'])):
        if rounds[c['round']] >= per_round or kinds[c['kind']] >= 3: continue
        result.append(c); rounds[c['round']] += 1; kinds[c['kind']] += 1
        if len(result) == limit: break
    return result


def analyst_facts(entry):
    """Every selected candidate's facts remain resolvable; full analysis stays in the report."""
    if 'insight_candidates' not in entry: return entry['analysis_facts']
    ids = {fid for c in entry['insight_candidates'] for fid in [*c['observation_fact_ids'], *c['consequence_fact_ids']]}
    selected_rounds = {c['round'] for c in entry['insight_candidates']}
    return [f for f in entry['analysis_facts'] if f['id'] in ids or f['id'].startswith(('movement:', 'mechanics:', 'practice:', 'visual:', 'utility-coach:'))
            or (entry['round'] is not None and ':equipment:' in f['id'])
            or (any(f['id'].startswith(f'situation:{n}:') for n in selected_rounds)
                and (' begins at ' in f['text'] or ' plays the ' in f['text'] or 'first recorded round after a side change' in f['text']))]


def local_insights(entry):
    """Useful factual fallback, also available without any model call."""
    lookup = {f['id']: f for f in entry['analysis_facts']}
    selected = entry['insight_candidates'][:2 if entry['round'] is not None else 3]
    observations = [{**lookup[fid], 'text': 'Observed insight: ' + lookup[fid]['text']}
                    for c in selected for fid in c['observation_fact_ids']]
    if selected: entry['review_prompt']['text'] = 'If playback supplies the missing context, ' + selected[0]['review_question'][0].lower() + selected[0]['review_question'][1:]
    return observations
