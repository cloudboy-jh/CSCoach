"""A short review with observable evidence and one situation-specific exercise."""
from collections import Counter
from .practice import practice_report, DRILLS
from .story import enemy, select


def live_events(match):
    return [(r, e) for r in match.rounds if r.live_tick is not None for e in r.events
            if r.live_tick <= e.tick <= (r.end_tick if r.end_tick is not None else r.observed_until)]


def coaching(match, player):
    p = select(match, player=player)[0]
    practice = practice_report(match, p.id)
    wanted = {ref for row in practice['observations'][:1] for ref in row['evidence_ids']}
    records = {x.id: {'round': r.number, 'kind': getattr(x, 'kind', 'sample'), **x.model_dump()}
               for r in match.rounds for x in [*r.events, *r.samples, *r.movement_samples] if x.id in wanted}
    cards = []
    for row in practice['observations'][:1]:
        cards.append({'id': 'held:' + row['evidence_ids'][0], 'round': row['round'],
                      'title': 'Find a safe utility window', 'kind': 'utility',
                      'observation': row['text'],
                      'interpretation': 'An option to investigate. Holding utility does not establish that you missed a safe throw.',
                      'action': row['next_step'],
                      'drill': {**DRILLS[2], 'steps': f"On {match.map_name}, revisit round {row['round']}. " + DRILLS[2]['steps']},
                      'evidence': [{'id': ref, **records[ref]} for ref in row['evidence_ids'] if ref in records], 'frames': []})
    # Only previously verified images enter the overview. This does not launch CS2.
    from .visual import load_visual
    from .moments import visual_moments
    review = load_visual(match, p.id)
    if review:
        for moment in visual_moments(review, match.tick_rate)[:1]:
            if not moment['frames'] or moment['kind'] == 'combat':
                continue
            cards.append({'id': 'visual:' + moment['id'], 'round': moment['round'],
                          'title': moment['title'], 'kind': 'clearing',
                          'observation': moment['text'],
                          'interpretation': 'Sampled first-person frames show this geometry. They do not establish player intent or why a duel was lost.',
                          'action': 'Step through the preceding view. Compare the angle being cleared with the angle where contact occurred.',
                          'drill': {**DRILLS[0], 'steps': f"Use the round {moment['round']} route on {match.map_name}. " + DRILLS[0]['steps']},
                          'evidence': [], 'frames': moment['frames']})
    kills = [(r, e) for r, e in live_events(match) if e.kind == 'player_death' and e.actor == p.id and enemy(e)]
    if kills:
        counts = Counter(r.number for r, e in kills)
        round_number = max(counts, key=lambda n: (counts[n], -n))
        events = [e for r, e in kills if r.number == round_number]
        cards.append({'id': 'contribution:' + events[0].id, 'round': round_number,
                      'title': 'Keep this round in your review', 'kind': 'contribution',
                      'observation': f"You recorded {len(events)} enemy elimination(s) during live play in round {round_number}.",
                      'interpretation': 'A recorded contribution. The result alone does not prove the decisions were optimal.',
                      'action': 'Identify the information and teammate support available before contact. Keep the preparation that you can repeat.',
                      'drill': {**DRILLS[3], 'steps': f"Start with round {round_number} on {match.map_name}. " + DRILLS[3]['steps']},
                      'evidence': [{'round': round_number, **e.model_dump()} for e in events], 'frames': []})
    if not cards:
        contact = next(((r, e) for r, e in live_events(match) if e.kind in {'player_hurt', 'player_death'}
                        and p.id in {e.actor, e.target} and enemy(e)), None)
        if contact:
            r, e = contact
            cards.append({'id': 'contact:' + e.id, 'round': r.number, 'title': 'Prepare for this type of contact',
                          'kind': 'first_shot', 'observation': f"Round {r.number} includes recorded enemy contact involving you.",
                          'interpretation': 'A practice scenario, not a diagnosis of poor aim.',
                          'action': 'Rehearse identifying a target and settling before the first shot.',
                          'drill': {**DRILLS[1], 'steps': f"Use {match.map_name} and the round {r.number} engagement as your starting scenario. " + DRILLS[1]['steps']},
                          'evidence': [{'round': r.number, **e.model_dump()}], 'frames': []})
    return {'cards': cards[:3], 'suggested_focus': cards[0]['id'] if cards else None,
            'coverage': 'Shortlist from recorded live events and available reviewed images. Missing visual context is left ungraded.',
            'empty_message': 'This recording does not support a specific coaching priority yet. Try a complete demo with live rounds.'}


def progress_metrics(match, player):
    """Comparable counts with explicit coverage; no invented skill score."""
    p = select(match, player=player)[0]
    deaths = [(r, e) for r, e in live_events(match) if e.kind == 'player_death' and e.target == p.id]
    assessable = 0
    for r, death in deaths:
        fresh = [s for s in [*r.samples, *r.movement_samples] if s.player == p.id and s.alive
                 and s.inventory is not None and r.live_tick <= s.tick <= death.tick
                 and death.tick-s.tick <= match.tick_rate*.5]
        if fresh:
            latest = max(fresh, key=lambda s: s.tick)
            if not any(e.kind == 'grenade_thrown' and e.actor == p.id and latest.tick <= e.tick <= death.tick for e in r.events):
                assessable += 1
    return {'deaths': len(deaths), 'inventory_assessable': assessable,
            'held_before_death': len(practice_report(match, p.id)['observations']),
            'meaning': 'Recorded utility retention before death. A lower count is not automatically better play.'}
