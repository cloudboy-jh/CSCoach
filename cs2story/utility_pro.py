"""Small, reproducible professional-demo corpus; examples are not meta rankings."""
from bisect import bisect_right
from functools import lru_cache
import json
from math import hypot, isfinite
from pathlib import Path


@lru_cache(maxsize=1)
def pro_database():
    return json.loads((Path(__file__).parent / 'knowledge/utility_pro.json').read_text(encoding='utf-8'))


def objective_phase(events, tick):
    planted = any(e.kind == 'bomb_planted' and e.tick <= tick for e in events)
    finished = any(e.kind in {'bomb_defused', 'bomb_exploded'} and e.tick <= tick for e in events)
    return 'resolved' if finished else 'postplant' if planted else 'preplant'


def extract_pro_examples(match, source_id):
    """Retain native releases and their own recent state, never label inferred inputs."""
    from .utility import family, grenade_weapon, combat
    examples = []
    players = {p.id: p for p in match.players}
    for r in match.rounds:
        if r.live_tick is None:
            continue
        end = r.end_tick if r.end_tick is not None else r.observed_until
        events = sorted((e for e in r.events if r.live_tick <= e.tick <= end), key=lambda e: (e.tick, e.id))
        for pid, p in players.items():
            samples = sorted((s for s in r.samples if s.player == pid and s.tick >= r.live_tick), key=lambda s: s.tick)
            ticks = [s.tick for s in samples]
            dead = min((e.tick for e in events if (e.kind == 'player_death' and e.target == pid)
                        or (e.kind == 'player_disconnect' and e.actor == pid)), default=end + 1)
            for e in events:
                weapon = grenade_weapon(e.weapon)
                if e.kind != 'grenade_thrown' or e.actor != pid or not weapon or e.tick >= dead:
                    continue
                i = bisect_right(ticks, e.tick) - 1
                s = samples[i] if i >= 0 and e.tick - ticks[i] <= .5 * match.tick_rate else None
                if not s or not s.alive or s.side != e.actor_side or not s.place or not s.xyz or not all(isfinite(v) for v in s.xyz):
                    continue
                contact = next((c for c in events if e.tick <= c.tick <= min(dead, e.tick + 6 * match.tick_rate)
                                and combat(c, pid)), None)
                refs = [e, s] + ([contact] if contact else [])
                examples.append({'id': f'{source_id}:{e.id}', 'source_id': source_id,
                    'map': match.map_name, 'side': s.side, 'family': family(e.weapon), 'weapon': weapon,
                    'player_id': pid, 'player': p.name, 'team': match.teams[p.team], 'round': r.number,
                    'tick': e.tick, 'seconds': round((e.tick-r.live_tick)/match.tick_rate, 2),
                    'origin': s.place, 'position': list(s.xyz), 'phase': objective_phase(events, e.tick),
                    'next_contact_seconds': round((contact.tick-e.tick)/match.tick_rate, 2) if contact else None,
                    'contact_place': (contact.place if contact.actor == pid else contact.target_place) if contact else None,
                    'evidence': [{'kind': 'sample', **x.model_dump()} if x is s else x.model_dump() for x in refs]})
    return examples


def pro_comparison(match, round_number, player, kind, anchors, phase, database=None):
    db = database if database is not None else pro_database()
    sources = {s['id']: s for s in db['sources']}
    matches = []
    for ex in db['examples']:
        if ex['map'] != match.map_name or ex['family'] != kind:
            continue
        source = sources[ex['source_id']]
        same_demo = (match.extraction.get('demo_sha256') == source['demo_sha256']
                     or Path(match.source).name == source['demo_name'])
        if same_demo and ex['round'] == round_number and ex['player_id'] == player:
            continue
        for anchor in anchors:
            sample, weapons = anchor[:2]
            anchor_phase = anchor[2] if len(anchor) > 2 else phase
            if ex['phase'] != anchor_phase:
                continue
            if not sample or not sample.alive or not sample.xyz or not all(isfinite(v) for v in sample.xyz):
                continue
            if ex['side'] != sample.side or ex['weapon'] not in weapons or ex['origin'] != sample.place:
                continue
            distance = hypot(sample.xyz[0]-ex['position'][0], sample.xyz[1]-ex['position'][1])
            height = abs(sample.xyz[2]-ex['position'][2])
            if distance > 512 or height > 96:
                continue
            matches.append({**ex, 'source': source, 'distance_units': round(distance, 1),
                            'anchor_id': sample.id, 'evidence': ex['evidence']})
            break
    matches.sort(key=lambda x: (x['distance_units'], x['id']))
    # One example per round/player, so a double flash cannot occupy both slots.
    selected, seen = [], set()
    # Prefer distinct professional players when equally contextual examples exist.
    distinct, players_seen = [], set()
    for ex in matches:
        if ex['player_id'] not in players_seen:
            distinct.append(ex)
            players_seen.add(ex['player_id'])
    for ex in distinct + matches:
        key = (ex['source_id'], ex['round'], ex['player_id'])
        if key not in seen:
            selected.append(ex)
            seen.add(key)
        if len(selected) == 2:
            break
    return {'status': 'matched_examples' if selected else 'no_comparable_example', 'examples': selected,
            'basis': 'Same map, side, exact grenade, origin area and bomb phase; within 512 horizontal and 96 vertical units. Timing and position analogues, not verified matching destinations or inputs.',
            'limitation': db['scope'],
            'reason': 'Historical professional examples for this situation.' if selected else
                      'No comparable professional example in the current corpus. The practice alternative remains editorial guidance.'}


def pro_text(ex):
    timing = (f" Their next recorded firearm contact was {ex['next_contact_seconds']:g}s later at {ex['contact_place'] or 'an unrecorded location'}."
              if ex['next_contact_seconds'] is not None else ' No personal firearm contact recorded in the next six seconds.')
    return (f"{ex['player']} ({ex['team']}) — {ex['source']['title']}, {ex['source']['played_on']}, "
            f"round {ex['round']}, tick {ex['tick']}: {ex['weapon']} from {ex['origin']}, {ex['seconds']:g}s into live play." + timing)
