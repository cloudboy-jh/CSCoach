"""Local utility review. Observations, editorial alternatives and source recipes stay separate."""
from bisect import bisect_right
from collections import Counter
from math import hypot, isfinite
import json
from pathlib import Path

from .utility_pro import pro_database, pro_comparison
from .utility_decisions import flash_relationships, decision_context, enrich_coaching, utility_feedback

REFERENCE = json.loads((Path(__file__).parent / 'knowledge/utility.json').read_text(encoding='utf-8'))
LABELS = {'smoke': 'Smoke', 'flash': 'Flashbang', 'he': 'HE grenade', 'fire': 'Molotov / incendiary'}
MAPS = {'de_cache': 'Cache', 'de_nuke': 'Nuke', 'de_inferno': 'Inferno', 'de_dust2': 'Dust II',
        'de_mirage': 'Mirage', 'de_ancient': 'Ancient', 'de_anubis': 'Anubis'}
ALIASES = {'smokegrenade': 'smoke', 'smoke': 'smoke', 'flashbang': 'flash', 'flash': 'flash',
           'hegrenade': 'he', 'highexplosivegrenade': 'he', 'he': 'he', 'molotov': 'fire', 'incgrenade': 'fire',
           'incendiarygrenade': 'fire', 'incendiary': 'fire', 'inferno': 'fire'}
DETONATIONS = {'smokegrenade_detonate': 'smoke', 'flashbang_detonate': 'flash',
               'hegrenade_detonate': 'he', 'inferno_startburn': 'fire'}
LIMITS = [
    'A held grenade and a recorded fight identify an option to review, not a proven missed opportunity. Cover, communications and enemy knowledge are unknown.',
    'Effects are grouped by actor and grenade family within the sequence, not attributed to an individual projectile. No trajectory or smoke-coverage reconstruction is available.',
    'No recorded damage or blind event does not mean a wasted throw. Smoke denial, displacement, information and timing can be valuable without damage.',
    'Reference photographs are credited to CSNADES.gg or GO NADE and show published setups, not this player’s replay. Source inspection is not current-build in-game verification.',
    'Professional comparisons are dated examples from a limited demo corpus, not current-meta adoption or success rankings. Matching origin and phase does not establish matching destinations or intent.',
    'Flash support requires the same recorded opponent and a blind interval overlapping contact. Remaining duration is not measured blindness intensity or proof a pop flash was executed.'
]


def family(weapon):
    key = ''.join(c for c in str(weapon or '').lower().removeprefix('weapon_') if c.isalnum())
    return ALIASES.get(key)


def grenade_weapon(weapon):
    """Canonical inventory/throw variant. Never collapse the two fire grenades."""
    key = ''.join(c for c in str(weapon or '').lower().removeprefix('weapon_') if c.isalnum())
    if key == 'molotov':
        return 'molotov'
    if key in {'incgrenade', 'incendiary', 'incendiarygrenade'}:
        return 'incgrenade'
    return {'smoke': 'smokegrenade', 'flash': 'flashbang', 'he': 'hegrenade'}.get(family(weapon))


def utility_library():
    """Browse source recipes without a demo; coverage is derived from the catalog."""
    maps = []
    for key, name in MAPS.items():
        recipes = [l for l in REFERENCE['lineups'] if l['map'] == key]
        missing = [f'{label} {LABELS[kind]}' for side, label in ((2, 'T'), (3, 'CT'))
                   for kind in LABELS if not any(l['side'] == side and l['family'] == kind for l in recipes)]
        maps.append({'id': key, 'name': name, 'count': len(recipes), 'missing': missing})
    db = pro_database()
    return {'kind': 'utility_library', **REFERENCE, 'maps': maps,
            'professional_corpus': {'sources': db['sources'], 'example_count': len(db['examples']), 'scope': db['scope']}}


def match_lineups(map_name, kind, anchor, weapons, context_places, has_contact, catalog=None):
    """Conservative practice retrieval, not a claim of reachability or tactical necessity.

    Published console Z is treated as eye height (+64 standing, +46 crouching).
    Nuke uses mapped origin/contact labels and a 512/64-unit tolerance; added
    maps use 128/48-unit proximity only, with tactical fit explicitly unknown.
    Never use future samples or infer prior knowledge from retrospective contact.
    """
    result = {'matches': [], 'status': 'no_match', 'reason': '',
              'anchor_id': anchor.id if anchor else None, 'anchor_tick': anchor.tick if anchor else None}
    if anchor is None or not anchor.alive or not anchor.xyz or not all(isfinite(v) for v in anchor.xyz):
        result['reason'] = 'No recent living-player position at this decision or release; no lineup selected.'
        return result
    candidates = [l for l in (REFERENCE['lineups'] if catalog is None else catalog)
                  if l['map'] == map_name and l['side'] == anchor.side and l['family'] == kind
                  and l.get('weapon') in weapons]
    if not candidates:
        result['reason'] = 'No inspected recipe for this map, side and exact recorded grenade. Molotov and incendiary are not substituted.'
        return result
    near = []
    for l in candidates:
        x,y,z = anchor.xyz
        horizontal = hypot(x-l['position'][0], y-l['position'][1])
        proximity_only = l.get('matching_mode') == 'nearby_setup_only'
        height = abs(z + l.get('eye_height', 64) - l['position'][2])
        if horizontal > (128 if proximity_only else 512) or height > (48 if proximity_only else 64):
            continue
        if not proximity_only and anchor.place not in l['origin_places']:
            continue
        near.append(l)
        related = sorted(set(context_places) & set(l['context_places']))
        if has_contact and not related and not proximity_only:
            continue
        result['matches'].append({'lineup_id': l['id'], 'horizontal_units': round(horizontal, 1),
            'height_difference_units': round(height, 1), 'anchor_id': anchor.id, 'anchor_tick': anchor.tick,
            'context_places': related, 'basis': 'nearby_setup_only' if proximity_only else 'retrospective_contact' if has_contact else 'recorded_deployment',
            'reason': f'{"CT" if anchor.side == 3 else "T"} {l["grenade"]}; {anchor.place} at tick {anchor.tick}; '
                      f'{horizontal:.0f} units horizontally from {l["origin"]}. '
                      + ('Nearby setup to practise only. Contact-region mapping is unverified; tactical fit is not established. '
                         if proximity_only else f'Recorded contact region: {", ".join(related)} (hindsight, not prior enemy knowledge). '
                         if has_contact else 'Nearby practice setup for this recorded deployment; intended target is unknown. ')
                      + 'Reposition and verify the pictured setup. Route, available time and safety are unassessed.'})
    result['matches'].sort(key=lambda m: (m['horizontal_units'], m['lineup_id']))
    result['matches'] = result['matches'][:2]
    if result['matches']:
        result['status'] = 'practice_matches'
        result['reason'] = ('Nearby photographed setups; tactical fit is unverified.'
                            if all(m['basis'] == 'nearby_setup_only' for m in result['matches']) else
                            'Practice references matched to the recorded situation; not instructions to throw immediately.')
    elif near:
        result['reason'] = 'Nearby recipes do not fit the recorded contact region; no lineup selected.'
    else:
        result['reason'] = 'No inspected setup within its position, height and origin-area checks (Nuke: 512/64 units; other maps: 128/48 units).'
    return result


def event_family(e):
    return DETONATIONS.get(e.kind) or ('flash' if e.kind == 'player_blind' else family(e.weapon))


def relation(e):
    if e.actor == e.target and e.target:
        return 'self'
    if e.actor_side not in (2, 3) or e.target_side not in (2, 3):
        return 'unknown'
    return 'friendly' if e.actor_side == e.target_side else 'enemy'


def combat(e, player):
    from .movement import firearm
    return (e.kind in {'player_hurt', 'player_death'} and player in (e.actor, e.target)
            and relation(e) == 'enemy' and not family(e.weapon) and firearm(e.weapon))


def recommendation(kind, used, place, side, outcome):
    where = place or 'the recorded contact area'
    if kind == 'flash':
        action = f'If you can throw from cover, coordinate a flash before the next peek at {where}; have the peeker turn away until it pops.'
        benefit = 'A timed pop may reduce the defender’s opportunity to aim while your rifle or a teammate becomes ready to fight.'
        caution = 'Check enemy facing, walls and teammate exposure in playback. Do not delay an immediate trade to equip a flash.'
        drill = 'Repeat the same peek 10 times with a partner: call the pop, turn away and peek after it. Record enemy and friendly blind time; target 8 clean entries without a team flash.'
    elif kind == 'smoke':
        action = f'Before re-engaging at {where}, consider a smoke across one confirmed enemy sightline while retaining a clear route for your own peek or retreat.'
        benefit = 'Isolating one angle may let you cross or fight fewer angles at once, compared with exposing yourself with the smoke still held.'
        caution = 'Confirm the actual sightline and landing coverage. A smoke can also block your trade, give an opponent cover or extinguish useful fire.'
        drill = 'Repeat the crossing 10 times in practice with a partner watching the blocked angle. Target 10 landings with no visible gap on the intended route; keep a rifle ready when crossing.'
    elif kind == 'he':
        action = f'If an opponent is still in a position you have actually confirmed near {where}, test an HE from cover before taking the next fight.'
        benefit = 'Damage before the peek may lower the health you must remove with your rifle; it is useful only if the opponent remains in the blast area.'
        caution = 'Do not use spectator-only positions as player knowledge. Check bounce, cover, friendly exposure and weapon-ready time; avoid a speculative HE during an urgent trade.'
        drill = 'Place a practice opponent in the confirmed position. Throw 10 times, recording damage and where the grenade bursts; compare with a direct rifle peek. Target 8 useful bursts without friendly damage.'
    else:
        action = f'If the route is confirmed, test {"an incendiary" if side == 3 else "a Molotov"} to {"delay the approach" if side == 3 else "clear a held corner"} at {where} before committing to the next duel.'
        benefit = 'Fire may force a defender out of cover or delay an attacker, giving you a more predictable fight or time for support.'
        caution = 'Check fire spread, extinguishing smoke and your own team’s route. Molotov and incendiary recipes are not interchangeable; saving the grenade can be correct.'
        drill = 'Repeat 10 times with the correct side-specific grenade. Check the intended floor area and the opponent’s exit, then practise holding that exit with your rifle. Target 8 useful landings without blocking a teammate.'
    if used:
        comparison = f'{outcome} Compare the recorded timing and landing with the alternative below; this is not a finding that the throw failed.'
    else:
        comparison = f'{LABELS[kind]} was recorded in inventory before contact, with no selected-player throw of that family before the contact in this review window.'
    return {'comparison': comparison, 'alternative': action, 'benefit': benefit, 'check': caution,
            'practice': drill, 'practice_basis': 'Editorial repetition counts and targets, not professional benchmarks.',
            'reference_ids': ['refrag-support', 'refrag-nadr'], 'status': 'conditional_review'}


def round_utility(match, r, player):
    if r.live_tick is None:
        return [], {'combat_sequences': 0, 'inventory_assessable': 0}
    rate = match.tick_rate
    end = r.end_tick if r.end_tick is not None else r.observed_until
    events = sorted((e for e in r.events if r.live_tick <= e.tick <= end), key=lambda e: (e.tick, e.kind != 'player_hurt', e.id))
    samples = sorted((s for s in r.samples if s.player == player and r.live_tick <= s.tick <= end), key=lambda s: s.tick)
    ticks = [s.tick for s in samples]
    deaths = [e.tick for e in events if (e.kind == 'player_death' and e.target == player)
              or (e.kind == 'player_disconnect' and e.actor == player)]
    dead = min(deaths, default=end + 1)
    throws = [e for e in events if e.actor == player and e.kind == 'grenade_thrown' and family(e.weapon) and e.tick < dead]
    contacts = [e for e in events if combat(e, player) and e.tick <= dead]
    # Overlapping +/-4-second windows form contextual sequences. No spatial/visibility inference.
    anchors = sorted([*throws, *contacts], key=lambda e: (e.tick, e.id))
    intervals = []
    for e in anchors:
        lo, hi = max(r.live_tick, e.tick - round(4 * rate)), min(end, e.tick + round(4 * rate))
        if intervals and lo <= intervals[-1][1]:
            intervals[-1][1] = max(intervals[-1][1], hi)
        else:
            intervals.append([lo, hi])
    rows = []
    coverage = {'combat_sequences': 0, 'inventory_assessable': 0}
    for index, (lo, hi) in enumerate(intervals):
        local_throws = [e for e in throws if lo <= e.tick <= hi]
        local_combat = [e for e in contacts if lo <= e.tick <= hi]
        first = local_combat[0] if local_combat else None
        names = {p.id: p.name for p in match.players}
        opponents = list(dict.fromkeys(names.get(e.target if e.actor == player else e.actor, 'Unknown opponent') for e in local_combat))
        dealt = sum(e.damage for e in local_combat if e.actor == player and e.kind == 'player_hurt')
        taken = sum(e.damage for e in local_combat if e.target == player and e.kind == 'player_hurt')
        outcome_text = (f'Contact with {", ".join(opponents)}: {dealt} recorded firearm damage dealt and {taken} received. '
                        + ('The selected player dies in this sequence.' if any(e.kind == 'player_death' and e.target == player for e in local_combat) else 'No selected-player death recorded in this sequence.')) if first else 'Utility deployment without selected-player firearm damage/death in this window.'
        # A two-second decision lead, with at most .5s of sample age; never use death inventory or round-start carry-forward.
        decision = first.tick - round(2 * rate) if first else None
        sample = None
        if decision is not None:
            coverage['combat_sequences'] += 1
            j = bisect_right(ticks, decision) - 1
            if j >= 0 and decision - ticks[j] <= .5 * rate:
                candidate = samples[j]
                if candidate.alive and candidate.tick < dead and candidate.inventory is not None:
                    sample = candidate
                    coverage['inventory_assessable'] += 1
        contact_state = next((s for s in reversed(samples) if s.tick <= (first.tick if first else local_throws[0].tick)
                              and (first.tick if first else local_throws[0].tick) - s.tick <= .5 * rate), None)
        place = (first.place if first and first.actor == player else first.target_place if first else None) or (contact_state.place if contact_state else None)
        side = contact_state.side if contact_state else (first.actor_side if first and first.actor == player else first.target_side if first else local_throws[0].actor_side)
        observed = [e for e in events if lo <= e.tick <= hi and
                    (e in local_combat or (e.actor == player and event_family(e)) or e.kind.startswith('bomb_'))]
        # Include all-team throw support as context, explicitly not spatially linked.
        support = [e for e in events if lo <= e.tick <= hi and e.kind == 'grenade_thrown'
                   and e.actor != player and family(e.weapon) and side in (2, 3) and e.actor_side == side]
        flash_links = flash_relationships(match, events, player, lo, hi)
        linked_ids = {ref for link in flash_links for ref in link['evidence_ids']}
        observed = sorted({e.id: e for e in [*observed, *support, *[e for e in events if e.id in linked_ids]]}.values(), key=lambda e: (e.tick, e.id))
        context_tick = first.tick if first else local_throws[0].tick
        situation = decision_context(events, context_tick, side, place)
        refs = list(dict.fromkeys(e.id for e in [*observed, *support]))
        refs.extend(e.id for e in events if e.kind in {'bomb_planted', 'bomb_defused', 'bomb_exploded'} and e.tick <= context_tick)
        if sample:
            refs.append(sample.id)
        if contact_state:
            refs.append(contact_state.id)
        cards = []
        held = {family(w) for w in sample.inventory} - {None} if sample else set()
        for kind in LABELS:
            used = [e for e in local_throws if family(e.weapon) == kind]
            before_contact = [e for e in throws if sample and sample.tick <= e.tick <= first.tick and family(e.weapon) == kind]
            missed = kind in held and not before_contact
            support_only = kind == 'flash' and (flash_links or any(family(e.weapon) == kind for e in support))
            if not used and not missed and not support_only:
                continue
            effects = [e for e in observed if e.actor == player and event_family(e) == kind and e.kind in {'player_blind', 'player_hurt'}]
            damage = {rel: sum(e.damage for e in effects if e.kind == 'player_hurt' and relation(e) == rel)
                      for rel in ('enemy', 'friendly', 'self', 'unknown')}
            blinds = [{'target': e.target, 'relation': relation(e), 'seconds': e.duration, 'tick': e.tick, 'evidence_id': e.id} for e in effects if e.kind == 'player_blind']
            outcome = (f'{len(used)} recorded throw(s); {len(blinds)} blind record(s) in this sequence.' if kind == 'flash' else
                       f'{len(used)} recorded throw(s); {damage["enemy"]} recorded enemy damage, {damage["friendly"]} friendly and {damage["self"]} self damage in this sequence.' if kind in {'he', 'fire'} else
                       f'{len(used)} recorded smoke throw(s); sightline coverage is unassessed.')
            if kind == 'flash' and match.extraction.get('available_events') is not None and 'player_blind' not in match.extraction['available_events']:
                outcome = f'{len(used)} recorded flash throw(s); blind events are unavailable in this extraction. Effectiveness is unassessed.'
            coaching = recommendation(kind, bool(used), place, side, outcome)
            if used and first:
                offsets = [round((e.tick - first.tick) / rate, 2) for e in used]
                coaching['comparison'] = ('Throw timing relative to first recorded contact: ' + ', '.join(
                    f'{abs(t):g}s {"before" if t < 0 else "after" if t > 0 else "at"}' for t in offsets) + '. ' + coaching['comparison'])
            if kind == 'flash' and any(b['relation'] in {'friendly','self'} for b in blinds):
                coaching['alternative'] = f'Before repeating this flash near {place or "the contact area"}, call the pop and arrange for teammates to turn away or wait behind cover. Compare their recorded blind times with the enemy blind records.'
                coaching['benefit'] = 'Reducing your own team’s exposure may preserve the entry or trade timing while keeping the flash useful against defenders.'
            if kind in {'he','fire'} and (damage['friendly'] or damage['self']):
                coaching['alternative'] = f'Check the recorded {damage["friendly"]} friendly and {damage["self"]} self damage before repeating this throw. In practice, adjust the landing or release timing so your team is clear of the blast or fire.'
                coaching['benefit'] = 'Preserving friendly health may improve the following fight; compare the adjusted throw’s enemy damage and space denial before adopting it.'
            # Match every native release independently; a merged window can contain
            # multiple positions and both fire variants. Held options use only the
            # pre-contact decision snapshot already validated above.
            checks, pro_anchors = [], []
            for release in ([*used, None] if missed and used else used or ([None] if missed else [])):
                anchor = sample
                if release:
                    j = bisect_right(ticks, release.tick) - 1
                    anchor = samples[j] if j >= 0 and release.tick - ticks[j] <= .5 * rate else None
                weapons = {grenade_weapon(release.weapon)} if release else {grenade_weapon(w) for w in sample.inventory}
                pro_anchors.append((anchor, weapons, decision_context(events, release.tick if release else first.tick, side, place)['phase']))
                nearby_combat = [e for e in local_combat if abs(e.tick - (release.tick if release else first.tick)) <= 4 * rate]
                contexts = [p for e in nearby_combat for p in (e.place, e.target_place) if p]
                check = match_lineups(match.map_name, kind, anchor, weapons, contexts, bool(nearby_combat))
                check['throw_id'] = release.id if release else None
                checks.append(check)
                if anchor:
                    refs.append(anchor.id)
            variants = sorted({grenade_weapon(e.weapon) for e in used} - {None}) if used else sorted({grenade_weapon(w) for w in (sample.inventory if sample else []) if family(w) == kind} - {None})
            label = ('Incendiary' if variants == ['incgrenade'] else 'Molotov' if variants == ['molotov'] else LABELS[kind])
            if kind == 'fire':
                coaching = {k: (v.replace('an incendiary', 'a Molotov') if label == 'Molotov' else
                               v.replace('a Molotov', 'an incendiary') if label == 'Incendiary' else v)
                            if k == 'alternative' else v for k,v in coaching.items()}
            card = {'family': kind, 'label': label, 'status': 'actual_throw' if used else 'held_option' if missed else 'team_support',
                          'weapons': variants, 'lineup_checks': checks,
                          'held_before_contact': missed, 'throw_ids': [e.id for e in used],
                          'throw_ticks': {e.id: e.tick for e in used},
                          'damage': damage, 'blinds': blinds, 'observation': outcome if used else f'{label} held at tick {sample.tick}.' if missed else 'Teammate flash context; own inventory unconfirmed.',
                          'coaching': coaching,
                          'pro_comparison': pro_comparison(match, r.number, player, kind, pro_anchors, situation['phase'])}
            enrich_coaching(card, situation, flash_links, support, first, sample, rate,
                            'grenade_thrown' in match.extraction.get('available_events', []))
            if kind == 'smoke' and len(used) == 1 and not missed:
                from .utility_spawns import spawn_context
                opening = spawn_context(match, r, used[0])
                if opening and opening['early_spawn_release']:
                    card['spawn_context'] = opening
                    refs.append(opening['start_sample_id'])
                    recipe = opening['recipe']
                    coaching.update(
                        comparison=f"You released a smoke {opening['release_seconds']:.2f}s after freeze time ended from a position matching CSNADES spawn #{recipe['source_spawn_number']}.",
                        alternative='Preserve the early spawn release if coverage works. Check the destination and bloom before changing to another setup; a shorter flight alone does not make a smoke faster from round start.',
                        benefit='A spawn-specific release can establish opening map control without first travelling to a separate setup.',
                        practice='Rehearse the recipe for this exact spawn, including its aim and forward/jump/release inputs. Keep a working variant rather than replacing it just because another is published.',
                        check='Verify landing, full smoke coverage and the CT sightline in replay. A spawn match does not prove the precise variant or that opponents could not see.',
                        practice_basis=recipe['source_url'])
                    card['pro_comparison'] = {**card['pro_comparison'], 'examples': [],
                        'reason':'No spawn- and round-start-timing-matched professional replacement has been established.',
                        'basis':'Opening spawn position and recorded release timing; source numbering is specific to CSNADES.'}
            cards.append(card)
        timeline = [{'evidence_id': e.id, 'tick': e.tick, 'seconds': round((e.tick-r.live_tick)/rate, 2),
                     'kind': e.kind, 'actor': e.actor, 'target': e.target, 'weapon': e.weapon,
                     'place': e.place, 'target_place': e.target_place, 'damage': e.damage,
                     'duration': e.duration, 'health': e.health, 'phase': 'after_death' if e.tick > dead else 'live'} for e in observed]
        rows.append({'id': f'utility:{r.number}:{player}:{index}', 'round': r.number,
                     'start_tick': lo, 'end_tick': hi, 'contact_tick': first.tick if first else None,
                     'place': place, 'side': side, 'context': outcome_text, 'situation': situation,
                     'cards': cards, 'timeline': timeline, 'flash_links': flash_links,
                     'inventory': {'status': 'recorded_before_contact' if sample else 'unavailable_or_stale' if first else 'not_applicable',
                                   'tick': sample.tick if sample else None, 'items': sample.inventory if sample else None},
                     'team_throw_ids': [e.id for e in support], 'evidence_ids': list(dict.fromkeys(refs))})
    return rows, coverage


def utility_report(match, player):
    from .story import select
    from .context import match_context
    p = select(match, player=player)[0]
    sequences, coverage = [], Counter()
    for r in match.rounds:
        rows, counts = round_utility(match, r, p.id)
        sequences.extend(rows)
        coverage.update(counts)
    available = match.extraction.get('available_events')
    coverage['throw_events_available'] = 'grenade_thrown' in available if available is not None else None
    coverage['blind_events_available'] = 'player_blind' in available if available is not None else None
    context, evidence = match_context(match)
    refs = {ref for row in sequences for ref in row['evidence_ids']}
    for r in match.rounds:
        for e in r.events:
            if e.id in refs:
                evidence[e.id] = {'round': r.number, **e.model_dump()}
        for s in r.samples:
            if s.id in refs:
                evidence[s.id] = {'round': r.number, 'kind': 'sample', **s.model_dump()}
    counts = {kind: {'throws': sum(len(c['throw_ids']) for row in sequences for c in row['cards'] if c['family'] == kind),
                     'held_options': sum(c['held_before_contact'] for row in sequences for c in row['cards'] if c['family'] == kind)} for kind in LABELS}
    catalog = [x for x in REFERENCE['lineups'] if x['map'] == match.map_name]
    db = pro_database()
    from .utility_replay import visual_comparisons, tutorial_catalog
    from .utility_spawns import spawn_catalog
    return {'kind': 'utility_report', 'version': 3, 'source': match.source, 'map': match.map_name,
            'synthetic': match.synthetic, 'player': p.model_dump(), 'sequences': sequences,
            'pro_tutorials': [t for t in tutorial_catalog()['tutorials'] if t['map'] == match.map_name],
            'spawn_guides': [t for t in spawn_catalog()['spawns'] if t['map'] == match.map_name],
            'summary': counts, 'coverage': dict(coverage), 'match_context': context, 'evidence': evidence,
            'extraction': match.extraction, 'reference': {**REFERENCE, 'lineups': catalog}, 'limitations': LIMITS,
            'coaching': utility_feedback(sequences, f'overall:{p.id}'),
            'professional_corpus': {'sources': db['sources'], 'example_count': len(db['examples']), 'scope': db['scope']},
            'visual_comparisons': visual_comparisons(match, p.id, sequences),
            'method': {'sequence_padding_seconds': 4, 'inventory_lead_seconds': 2, 'inventory_max_age_seconds': .5,
                       'lineup_matching': 'All recipes require map, recorded side and exact grenade. Nuke also checks origin area, <=512 horizontal and <=64 vertical units and mapped retrospective contact regions. Other maps require <=128 horizontal and <=48 vertical units and are explicitly nearby-setup-only: tactical fit is unverified. Published eye coordinates use a +64 demo-origin adjustment (+46 for crouching recipes); this convention is approximate. Each release uses its own <=0.5s-old sample; held options use the pre-contact snapshot. No pathfinding, reachability, safety or prior enemy-knowledge inference.',
                       'scope': 'Selected-player live throws and enemy firearm damage/death windows; excludes decoys and post-round cleanup.',
                       'missing': 'No missed-shot-only encounters, projectile attribution, line-of-sight, tactical intent or exact input reconstruction.'}}
