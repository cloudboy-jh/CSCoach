"""Conservative movement-at-shot screening, never an accuracy or input diagnosis.

All firearm events remain in denominators. Only upright, grounded, stable rifle
states with a complete local tick history receive a reference-speed comparison.
One first shot per firing burst is the unit for recurrence, not spray bullets.
"""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

PROFILE = json.loads((Path(__file__).parent / 'knowledge/movement_weapons.json').read_text(encoding='utf-8'))
ALIASES = {'ak-47': 'ak47', 'm4a4': 'm4a1', 'm4a1-s': 'm4a1_silencer',
           'galil ar': 'galilar', 'sg 553': 'sg556'}
LIMITS = [
    'Integer demo ticks do not resolve subtick fire timing; adjacent states are a conservative screen, not an error bound.',
    'Reference weapon data is versioned, but the demo game build and server overrides are not verified against it.',
    'No visibility, intended target, movement keys, recoil, spread, or cause of a miss is established.',
    'Damage nearby links a review window to combat; it does not prove any particular shot targeted or hit that enemy.',
    'No nearby damage does not mean no duel: misses and damage-free engagements remain in the full shot list but not the combat-context practice subset.',
    'Playback has not been visually checked by this analysis. Below reference speed does not mean accurate.',
]


def canonical(weapon):
    name = (weapon or '').lower().removeprefix('weapon_')
    return ALIASES.get(name, name)


def firearm(weapon):
    from .parser import UTILITY
    gun = canonical(weapon)
    return bool(gun) and gun not in UTILITY | {'c4', 'inferno', 'taser'} and not any(x in gun for x in ('knife', 'bayonet'))


def speed(sample):
    if not sample or not sample.velocity or not all(math.isfinite(v) for v in sample.velocity):
        return None
    return math.hypot(*sample.velocity[:2])


def _state_reason(states, weapon):
    if any(s is None or speed(s) is None for s in states): return 'missing_tick_or_velocity'
    if any(not s.alive for s in states): return 'life_boundary'
    if any(canonical(s.weapon) != weapon for s in states): return 'weapon_changed_or_unresolved'
    if any(s.move_type is None for s in states): return 'missing_movement_mode'
    if any(s.move_type != 2 for s in states): return 'ladder_or_nonwalking_mode'
    if any(s.airborne is None or s.duck_amount is None or not math.isfinite(s.duck_amount)
           or s.reloading is None or s.scoped is None for s in states): return 'missing_weapon_or_movement_state'
    if any(s.airborne for s in states): return 'airborne_or_recent_landing'
    if any(abs(s.velocity[2]) > 5 for s in states): return 'vertical_motion'
    if any(s.duck_amount > .01 for s in states): return 'crouched_or_transitioning'
    if any(s.reloading for s in states): return 'reload_transition'
    if len({s.scoped for s in states}) > 1: return 'scope_transition'
    return None


def round_movement(match, r, player):
    if r.live_tick is None: return []
    end = min(r.end_tick if r.end_tick is not None else r.observed_until,
              min((e.tick for e in r.events if e.tick >= r.live_tick and
                   ((e.kind == 'player_death' and e.target == player)
                    or (e.kind == 'player_disconnect' and e.actor == player))), default=r.observed_until))
    states = {s.tick: s for s in [*r.samples, *r.movement_samples] if s.player == player}
    shots = sorted((e for e in r.events if e.actor == player and e.kind == 'weapon_fire'
                    and firearm(e.weapon) and r.live_tick <= e.tick <= end), key=lambda e: (e.tick, e.id))
    combat = [e for e in r.events if e.kind in {'player_hurt', 'player_death'}
              and player in {e.actor, e.target} and e.actor_side in {2, 3}
              and e.target_side in {2, 3} and e.actor_side != e.target_side
              and firearm(e.weapon) and r.live_tick <= e.tick <= end]
    rows, previous, burst = [], None, None
    for e in shots:
        weapon = canonical(e.weapon)
        first = previous is None or e.tick - previous.tick > .5 * match.tick_rate or canonical(previous.weapon) != weapon
        if first: burst = e.id
        previous = e
        lo, hi = max(r.live_tick, e.tick - math.ceil(.3 * match.tick_rate)), min(end, e.tick + math.ceil(.2 * match.tick_rate))
        local = [states.get(t) for t in range(e.tick - math.ceil(.125 * match.tick_rate), e.tick + 2)]
        anchors = [states.get(t) for t in (e.tick - 1, e.tick, e.tick + 1)]
        nearby = [c for c in combat if abs(c.tick - e.tick) <= .75 * match.tick_rate]
        profile = PROFILE['weapons'].get(weapon)
        reason = 'unsupported_weapon' if not profile else _state_reason(local, weapon)
        threshold, speeds, status = None, [speed(s) for s in anchors], 'unresolved'
        if not reason:
            threshold = profile['max_speed'][int(anchors[1].scoped)] * PROFILE['speed_fraction']
            # A 2 u/s deadband prevents rounding noise near the reference cutoff.
            status = ('above_reference' if min(speeds) > threshold + 2 else
                      'below_reference' if max(speeds) < threshold - 2 else 'timing_sensitive')
            reason = 'crossing_or_near_reference' if status == 'timing_sensitive' else None
        window = [states[t] for t in range(lo, hi + 1) if t in states]
        crossing = None
        if status == 'above_reference':
            # First observed above->below transition; a missing or changing state
            # ends the search, rather than inventing a stop through a gap.
            for t in range(e.tick + 1, hi + 1):
                a, b = states.get(t - 1), states.get(t)
                if _state_reason([a, b], weapon): break
                if a.scoped != anchors[1].scoped: break
                if speed(a) >= threshold and speed(b) < threshold:
                    crossing = {'from_tick': t - 1, 'to_tick': t,
                                'after_shot_ms': [round((t - 1 - e.tick) * 1000 / match.tick_rate, 2),
                                                  round((t - e.tick) * 1000 / match.tick_rate, 2)]}
                    break
        refs = list(dict.fromkeys([e.id, *[s.id for s in local if s], *[s.id for s in window], *[c.id for c in nearby]]))
        rows.append({'id': 'movement:' + e.id, 'kind': 'movement_at_shot', 'player': player,
                     'round': r.number, 'tick': e.tick, 'seconds_from_live': round((e.tick-r.live_tick)/match.tick_rate, 3),
                     'weapon': weapon, 'burst_id': burst, 'first_in_burst': first,
                     'status': status, 'reason': reason, 'reference_speed': round(threshold, 3) if threshold else None,
                     'speed_before_at_after': [round(v, 3) if v is not None else None for v in speeds],
                     'anchor_ticks': [e.tick-1, e.tick, e.tick+1], 'tick_interval_ms': round(1000/match.tick_rate, 3),
                     'review_window': {'start_tick': lo, 'end_tick': hi, 'available_ticks': len(window),
                                       'requested_ticks': hi-lo+1, 'playback_status': 'not_reviewed'},
                     'observed_slowdown': crossing, 'nearby_combat_ids': [c.id for c in nearby],
                     'evidence_ids': refs, 'profile_id': PROFILE['id']})
    return rows


def summarize(rows):
    statuses = Counter(row['status'] for row in rows)
    first = [row for row in rows if row['first_in_burst']]
    eligible = [row for row in first if row['status'] in {'above_reference', 'below_reference'}]
    linked = [row for row in eligible if row['nearby_combat_ids']]
    by_weapon = defaultdict(list)
    for row in linked: by_weapon[row['weapon']].append(row)
    patterns = []
    for weapon, candidates in sorted(by_weapon.items()):
        high = [row for row in candidates if row['status'] == 'above_reference']
        # Editorial minimum, not a confidence interval or population estimate.
        if len(candidates) >= 5 and len(high) >= 3 and len({row['round'] for row in high}) >= 2:
            limit = sorted({row['reference_speed'] for row in high})
            patterns.append({'weapon': weapon, 'above': len(high), 'eligible': len(candidates),
                             'rounds': sorted({row['round'] for row in high}), 'reference_speeds': limit,
                             'instance_ids': [row['id'] for row in high],
                             'practice': f'After reviewing these {weapon} openings for deliberate moving fire, practice 30 standing strafe-stop single shots with the same weapon and scope state. Alternate left and right; separate the stop from the trigger press.',
                             'target': f'Practice target (not a pro benchmark): at least 27/30 openings below the applicable reference speed ({", ".join(str(v) for v in limit)} u/s), with complete grounded tick evidence. Count unresolved attempts separately and repeat them; then compare the next 20 eligible combat-linked openings to {len(high)}/{len(candidates)} above reference.',
                             'evidence_ids': list(dict.fromkeys(ref for row in candidates for ref in row['evidence_ids']))})
    return {'firearm_shots': len(rows), 'shot_statuses': dict(statuses), 'burst_openings': len(first),
            'eligible_openings': len(eligible), 'above_openings': sum(r['status'] == 'above_reference' for r in eligible),
            'combat_linked_eligible_openings': len(linked),
            'excluded_reasons': dict(Counter(row['reason'] for row in rows if row['reason'])),
            'patterns': patterns}


def movement_feedback(rows, scope):
    summary = summarize(rows)
    refs = list(dict.fromkeys(ref for row in rows for ref in row['evidence_ids']))
    text = (f"Movement-at-shot reference screen: {summary['above_openings']}/{summary['eligible_openings']} eligible burst openings above reference speed; "
            f"{summary['burst_openings']} total openings and {summary['firearm_shots']} firearm shots. "
            f"{summary['combat_linked_eligible_openings']} eligible openings have nearby enemy damage/death context. "
            'Unknown visibility; this is not a counter-strafing score or proof of why a shot missed.')
    facts = [{'id': f'movement:{scope}:summary', 'kind': 'movement_summary', 'phase': 'live',
              'text': text, 'evidence_ids': refs or ['m:context'], 'data': summary}]
    # Keep prompts bounded, while every shot and all windows stay in the report.
    examples = sorted(rows, key=lambda row: (not row['first_in_burst'], row['status'] != 'above_reference', row['round'], row['tick']))[:6]
    for row in examples:
        facts.append({'id': row['id'], 'kind': 'movement_at_shot', 'phase': 'live', 'tick': row['tick'],
                      'text': json.dumps(row), 'evidence_ids': row['evidence_ids']})
    for i, pattern in enumerate(summary['patterns']):
        facts.append({'id': f'movement:{scope}:pattern:{i}', 'kind': 'movement_pattern', 'phase': 'live',
                      'text': json.dumps(pattern), 'evidence_ids': pattern['evidence_ids']})
    return {'summary': summary, 'text': text, 'shots': rows, 'facts': facts,
            'profile': PROFILE, 'limitations': LIMITS, 'playback_status': 'not_reviewed',
            'method': {'burst_gap_seconds': .5, 'combat_context_radius_seconds': .75,
                       'grounded_lookback_seconds': .125, 'reference_deadband_units_per_second': 2,
                       'recurrence_minimum': '3 above-reference openings, 5 eligible combat-linked openings, 2 rounds per weapon; editorial screen, not statistical significance'}}


def movement_report(match, player):
    """A local, no-model report with only the selected player's relevant evidence."""
    from .story import select
    from .context import match_context
    p = select(match, player=player)[0]
    rows = [row for r in match.rounds for row in round_movement(match, r, p.id)]
    analysis = movement_feedback(rows, 'overall:' + p.id)
    from .mechanics import round_encounters, mechanics_feedback
    encounters = [e for r in match.rounds for e in round_encounters(match, r, p.id)]
    mechanics = mechanics_feedback(encounters, analysis, 'overall:' + p.id)
    round_practice = [{'subject': p.name, 'round': r.number,
        'mechanics_analysis': mechanics_feedback([e for e in encounters if e['round']==r.number],
            movement_feedback([s for s in rows if s['round']==r.number], f'{r.number}:{p.id}'), f'{r.number}:{p.id}')}
        for r in match.rounds if r.live_tick is not None]
    refs = {ref for row in rows for ref in row['evidence_ids']}
    refs.update(ref for e in mechanics['encounters'] for ref in e['evidence_ids'])
    context, evidence = match_context(match)
    for r in match.rounds:
        for e in r.events:
            if e.id in refs: evidence[e.id] = {'round': r.number, **e.model_dump()}
        for s in [*r.samples, *r.movement_samples]:
            if s.id in refs: evidence[s.id] = {'round': r.number, 'kind': 'sample', **s.model_dump()}
    return {'kind': 'movement_report', 'source': match.source, 'map': match.map_name,
            'synthetic': match.synthetic, 'match_context': context, 'evidence': evidence,
            'round_practice': round_practice,
            'entry': {'subject': p.name, 'subject_id': p.id, 'subject_type': 'player',
                      'round': None, 'movement_analysis': analysis, 'mechanics_analysis': mechanics}, 'extraction': match.extraction}
