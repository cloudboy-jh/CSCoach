"""Combat geometry and actionable practice, with observations separate from prescriptions.

Yaw alignment is measured to a recorded combat opponent's horizontal position.
It is deliberately not a visibility, hitbox, recoil, or crosshair-height rating.
Practice goals are editorial exercises, not inferred professional benchmarks.
"""
from collections import Counter
import math

from .movement import canonical, firearm

VERSION = 'combat_practice_v1'
METHOD = {
    'version': VERSION,
    'alignment': 'Absolute wrapped yaw difference to the horizontal bearing of a recorded combat opponent.',
    'lookback_seconds': .25,
    'encounter_gap_seconds': 1,
    'limits': ['Combat events identify an opponent, not the intended target of every shot.',
               'Horizontal alignment does not establish visibility, head height, recoil, spread or why a duel was lost.',
               'Smoke, walls, flashes and other threats can explain a turn; no aim fault is assigned from geometry alone.'],
    'practice_targets': 'Suggested exercise goals, not observed results or professional benchmarks.',
}


def yaw_offset(observer, target):
    if not observer or not target or not observer.xyz or not target.xyz or not observer.view_angles:
        return None
    values = (*observer.xyz, *target.xyz, *observer.view_angles)
    if not all(math.isfinite(v) for v in values):
        return None
    dx, dy = target.xyz[0] - observer.xyz[0], target.xyz[1] - observer.xyz[1]
    if math.hypot(dx, dy) < 1:
        return None
    return (math.degrees(math.atan2(dy, dx)) - observer.view_angles[1] + 180) % 360 - 180


def round_encounters(match, r, player):
    if r.live_tick is None:
        return []
    end = min(r.end_tick if r.end_tick is not None else r.observed_until,
              min((e.tick for e in r.events if
                   (e.kind == 'player_death' and e.target == player) or
                   (e.kind == 'player_disconnect' and e.actor == player)), default=r.observed_until))
    events = sorted((e for e in r.events if r.live_tick <= e.tick <= end and
                     e.kind in {'player_hurt', 'player_death'} and player in {e.actor, e.target}
                     and e.actor_side in {2, 3} and e.target_side in {2, 3}
                     and e.actor and e.target
                     and e.actor_side != e.target_side and firearm(e.weapon)), key=lambda e: (e.tick, e.id))
    samples = {(s.tick, s.player): s for s in [*r.samples, *r.movement_samples]}
    names = {p.id: p.name for p in match.players}
    encounters, previous = [], {}
    for event in events:
        opponent = event.target if event.actor == player else event.actor
        last = previous.get(opponent)
        previous[opponent] = event.tick
        if last is not None and event.tick - last <= match.tick_rate:
            continue  # Damage/death duplicates and sprays are one encounter.
        lo = max(r.live_tick, event.tick - math.ceil(.25 * match.tick_rate))
        points, refs = [], [event.id]
        for tick in range(lo, event.tick + 1):
            a, b = samples.get((tick, player)), samples.get((tick, opponent))
            # A death-tick snapshot may already contain a dead pawn; do not treat it as aim.
            if not a or not b or not a.alive or not b.alive or a.side == b.side:
                continue
            offset = yaw_offset(a, b)
            if offset is not None:
                points.append({'tick': tick, 'offset_degrees': round(offset, 3)})
                refs.extend([a.id, b.id])
        a = samples.get((event.tick, player))
        nearby = [e for e in events if e.target == player and abs(e.tick-event.tick) <= .75*match.tick_rate]
        attackers = sorted({e.actor for e in nearby})
        refs.extend(e.id for e in nearby)
        complete = len(points) == event.tick - lo + 1 and event.tick-lo == math.ceil(.25*match.tick_rate)
        initial = abs(points[0]['offset_degrees']) if complete else None
        final = abs(points[-1]['offset_degrees']) if complete else None
        encounters.append({
            'id': f'mechanics:{r.number}:{player}:{event.id}', 'round': r.number,
            'tick': event.tick, 'opponent': opponent, 'opponent_name': names.get(opponent, 'opponent'),
            'weapon': canonical(a.weapon) if a else (canonical(event.weapon) if event.actor == player else None),
            'place': a.place if a else None,
            'contact': 'dealt_damage' if event.actor == player else 'received_damage',
            'alignment_status': 'measured' if complete else 'insufficient_paired_ticks',
            'initial_yaw_error_degrees': initial, 'contact_yaw_error_degrees': final,
            'alignment_reduction_degrees': round(initial-final, 3) if complete else None,
            'window': {'start_tick': lo, 'end_tick': event.tick,
                       'available_ticks': len(points), 'requested_ticks': event.tick-lo+1},
            'points': points, 'nearby_attackers': attackers,
            'evidence_ids': list(dict.fromkeys(refs)),
        })
    return encounters


def _drill(kind, reason, refs, scope, basis):
    drills = {
        'preaim': ('Pre-aim before the peek',
            'In an offline map, place a stationary target at a common angle. Start behind cover, set your crosshair at the target’s head height, then peek and stop before one shot. Alternate left and right for 20 repetitions.',
            'Aim for 16/20 first-shot hits without a large correction after exposing yourself. Record misses and repeat the weaker side.'),
        'micro': ('Small correction, then one shot',
            'Use a stationary target and your match weapon. Start the crosshair just to the left or right of the head, make one small correction, settle, and fire one shot. Alternate sides for 30 repetitions; reset between shots.',
            'Aim for 24/30 first-shot head hits. Count attempts needing a second correction separately; reduce those on the next set before adding speed.'),
        'isolation': ('Turn two threats into separate peeks',
            'Set up two targets visible from different sides of cover in offline practice. Use the cover to expose only one target, stop and fire a short burst, then return to cover before changing angles. Repeat 10 sequences on each side.',
            'Complete 16/20 sequences with only one target exposed at a time and a first-burst hit. Count simultaneous exposure as a failed repetition.'),
        'stop': ('Separate the stop from the shot',
            'With the same rifle and scope state, alternate left and right strafes toward a stationary target. Release the strafe, settle, and fire one shot. Reset for 30 repetitions.',
            'Aim for 27/30 stationary first shots on target. If recording practice, compare eligible opening-shot speeds with this match’s weapon reference.'),
    }
    title, steps, target = drills[kind]
    return {'id': f'practice:{scope}:{kind}', 'kind': kind, 'title': title,
            'basis': basis, 'reason': reason, 'steps': steps, 'target': target,
            'evidence_ids': list(dict.fromkeys(refs)) or ['m:context']}


def mechanics_feedback(encounters, movement, scope):
    measured = [e for e in encounters if e['alignment_status'] == 'measured']
    drills = []
    pressure = next((e for e in encounters if len(e['nearby_attackers']) >= 2), None)
    if pressure:
        drills.append(_drill('isolation',
            f"Round {pressure['round']}: {len(pressure['nearby_attackers'])} opponents dealt firearm damage in the surrounding combat window. Practise handling that multi-opponent situation with cover.",
            pressure['evidence_ids'], scope, 'scenario_practice'))
    # An attacker behind the player is not evidence of poor pre-aim. Select only
    # outgoing damage with a modest starting bearing and a closely aligned end.
    corrections = sorted((e for e in measured if e['contact'] == 'dealt_damage'
                          and 10 <= e['initial_yaw_error_degrees'] <= 45
                          and e['contact_yaw_error_degrees'] <= 5 and
                          e['alignment_reduction_degrees'] >= 5),
                         key=lambda e: -e['alignment_reduction_degrees'])
    if corrections:
        e = corrections[0]
        drills.append(_drill('preaim',
            f"Round {e['round']}, against {e['opponent_name']}: your horizontal alignment changed from {e['initial_yaw_error_degrees']:.1f}° off their recorded position to {e['contact_yaw_error_degrees']:.1f}° during the quarter-second combat window. Practise arriving with less adjustment left to make.",
            e['evidence_ids'], scope, 'measured_alignment'))
    patterns = movement['summary']['patterns']
    if patterns:
        p = patterns[0]
        drills.append(_drill('stop',
            f"{p['weapon']}: {p['above']} of {p['eligible']} eligible combat-linked openings were above the movement reference. Use this exercise for standing shots where stopping is intended.",
            p['evidence_ids'], scope, 'measured_movement'))
    if not drills:
        e = measured[0] if measured else (encounters[0] if encounters else None)
        shots = movement['shots']
        if e or shots:
            reason = (f"Round {e['round']} includes a firearm exchange with {e['opponent_name']}. Use a short first-shot precision set to train the next exchange."
                      if e else 'Your recorded firing gives a weapon context for a first-shot precision set.')
            if e and e['weapon']:
                reason += f" Use your {e['weapon']}."
            drills.append(_drill('micro', reason,
                e['evidence_ids'] if e else shots[0]['evidence_ids'], scope, 'scenario_practice'))
    drills = drills[:2]
    facts = [{'id': d['id'], 'kind': 'practice_prescription', 'phase': 'live',
              'text': f"{d['reason']} Suggested exercise: {d['steps']} Practice goal: {d['target']} Basis: {d['basis']}; this prescription is not a diagnosis of an aim fault.",
              'evidence_ids': d['evidence_ids']} for d in drills]
    for e in sorted(measured, key=lambda e: -e['alignment_reduction_degrees'])[:6]:
        facts.append({'id': e['id'], 'kind': 'combat_alignment', 'phase': 'live',
                      'text': f"Round {e['round']}: horizontal bearing error to combat opponent {e['opponent_name']} changed from {e['initial_yaw_error_degrees']} to {e['contact_yaw_error_degrees']} degrees. This is geometry, not confirmed visible-target crosshair placement.",
                      'evidence_ids': e['evidence_ids']})
    return {'version': VERSION, 'encounters': encounters, 'practice_plan': drills, 'facts': facts,
            'coverage': {'combat_encounters': len(encounters), 'measured_alignment_windows': len(measured),
                         'unmeasured_reasons': dict(Counter(e['alignment_status'] for e in encounters if e not in measured)),
                         'visible_target_rating': 'not_available', 'crosshair_height_rating': 'not_available'},
            'method': METHOD}
