"""Actual grenade views and destination-based alternatives, with native provenance."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

from .utility import family, grenade_weapon, REFERENCE
from .utility_spawns import spawn_context
from .utility_decisions import throw_recommendation

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / 'output' / 'utility-replay'
VERSION = 3
BURSTS = {'smoke': 'smokegrenade_detonate', 'flash': 'flashbang_detonate',
          'he': 'hegrenade_detonate', 'fire': 'inferno_startburn'}
PROJECTILES = {'smoke': 'CSmokeGrenadeProjectile', 'flash': 'CFlashbangProjectile',
               'he': 'CHEGrenadeProjectile', 'fire': 'CMolotovProjectile'}


def _point(row, keys=('x', 'y', 'z')):
    values = [row.get(k) for k in keys]
    return values if all(type(x) in (int, float) and math.isfinite(x) for x in values) else None


def load_details(match):
    digest = match.extraction.get('demo_sha256', '')
    if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        return None
    try:
        data = json.loads((STORE / digest / 'throws.json').read_text(encoding='utf-8'))
        expected = {e.id for r in match.rounds for e in r.events if e.kind == 'grenade_thrown' and family(e.weapon)
                    and r.live_tick is not None and r.live_tick <= e.tick <= (r.end_tick or r.observed_until)}
        if data.get('version') == VERSION and data.get('source_sha256') == digest and set(data.get('throws', {})) == expected:
            return data
    except (OSError, ValueError):
        pass
    return None


def extract_details(match, demo):
    """Join native projectile lifetimes to throws and detonation entities.

    Fire spawns a new inferno entity: require a unique owner/time candidate whose
    ignition is near the end of the molotov track. Ambiguity is left unmatched.
    """
    from demoparser2 import DemoParser
    from .parser import value, identity
    with Path(demo).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != match.extraction.get('demo_sha256'):
        raise ValueError('The original demo does not match this analysis.')
    cached = load_details(match)
    if cached:
        return cached
    parser = DemoParser(str(demo))
    throws = [(r, e) for r in match.rounds if r.live_tick is not None for e in r.events
              if e.kind == 'grenade_thrown' and family(e.weapon) and r.live_tick <= e.tick <= (r.end_tick or r.observed_until)]
    starts = defaultdict(list)
    tracks = parser.parse_grenades().dropna(subset=['x', 'y', 'z'])
    tracks = tracks[tracks['grenade_type'].isin(PROJECTILES.values())]
    for (owner, entity, kind), group in tracks.groupby(['steamid', 'grenade_entity_id', 'grenade_type']):
        group = group.sort_values('tick')
        # Entity slots can be reused; a gap starts a new projectile lifetime.
        for _, life in group.groupby((group['tick'].diff().fillna(1) > 1).cumsum()):
            first, last = life.iloc[0].to_dict(), life.iloc[-1].to_dict()
            starts[(str(int(owner)), kind, int(first['tick']))].append({
                'entity_id': int(entity), 'end_tick': int(last['tick']), 'end_position': _point(last)})
    available = set(parser.list_game_events())
    bursts = {kind: parser.parse_event(event).to_dict('records') if event in available else [] for kind, event in BURSTS.items()}
    wanted = sorted({t for _, e in throws for t in range(max(0, e.tick-40), e.tick+1)})
    props = ['X', 'Y', 'Z', 'pitch', 'yaw', 'is_alive', 'is_airborne', 'duck_amount', 'active_weapon_name',
             'FIRE', 'RIGHTCLICK', 'FORWARD', 'BACK', 'LEFT', 'RIGHT', 'WALK',
             'Grenade.m_flThrowStrength', 'Grenade.m_bJumpThrow']
    rows = parser.parse_ticks(props, ticks=wanted).to_dict('records')
    states = {(identity(s['steamid']), int(s['tick'])): {k: value(v) for k, v in s.items()} for s in rows}
    result = {}
    for r, e in throws:
        kind = family(e.weapon)
        candidates = [x for t in (e.tick, e.tick+1) for x in starts.get((e.actor, PROJECTILES[kind], t), [])]
        track = candidates[0] if len(candidates) == 1 else None
        landing = None
        if track:
            effects = [b for b in bursts[kind] if identity(b.get('user_steamid')) == e.actor
                       and e.tick <= b['tick'] <= min(r.end_tick or r.observed_until, e.tick+16*match.tick_rate)
                       and _point(b)]
            if kind == 'fire':
                effects = [b for b in effects if abs(b['tick']-track['end_tick']) <= 8
                           and math.dist(_point(b), track['end_position']) <= 96]
            else:
                effects = [b for b in effects if b.get('entityid') == track['entity_id']
                           and b['tick'] <= track['end_tick']+8]
            if len(effects) == 1:
                b = effects[0]
                landing = {'position': _point(b), 'tick': int(b['tick']), 'entity_id': int(b['entityid']),
                           'flight_seconds': round((b['tick']-e.tick)/match.tick_rate, 3),
                           'basis': 'unique_owner_track_endpoint' if kind == 'fire' else 'native_projectile_entity',
                           'event_kind': BURSTS[kind]}
        native = [states.get((e.actor, t)) for t in range(e.tick-16, e.tick+1)]
        valid = all(s and s.get('is_alive') and _point(s, ('X', 'Y', 'Z'))
                    and grenade_weapon(s.get('active_weapon_name')) == grenade_weapon(e.weapon) for s in native)
        control = None
        if valid:
            s = native[-1]
            positions = [_point(x, ('X', 'Y', 'Z')) for x in native]
            displacement = max(math.dist(positions[0], p) for p in positions)
            strength, jump = s.get('Grenade.m_flThrowStrength'), s.get('Grenade.m_bJumpThrow')
            stable = (all(x['pitch'] is not None and x['yaw'] is not None for x in native)
                      and max(abs(x['pitch']-s['pitch']) for x in native) <= 1.5
                      and max(abs((x['yaw']-s['yaw']+180)%360-180) for x in native) <= 1.5)
            stationary = displacement <= 8 and all(x.get('is_airborne') is False for x in native)
            posture_stable = all(x.get('duck_amount') is not None for x in native) and (
                all(x['duck_amount'] >= .9 for x in native) or all(x['duck_amount'] <= .1 for x in native))
            control = {'position': positions[-1], 'pitch': s['pitch'], 'yaw': s['yaw'], 'strength': strength,
                       'jump_throw': jump, 'stationary': stationary, 'aim_stable': stable,
                       'crouched': s.get('duck_amount') is not None and s['duck_amount'] >= .9,
                       'tutorial_ready': stationary and stable and posture_stable and strength in (0, .5, 1) and jump is False,
                       'native_states': native}
        result[e.id] = {'throw_id': e.id, 'player': e.actor, 'round': r.number, 'tick': e.tick,
                        'weapon': grenade_weapon(e.weapon), 'side': e.actor_side, 'landing': landing,
                        'controls': control, 'projectile': track}
    data = {'version': VERSION, 'source_sha256': digest, 'throws': result}
    folder = STORE / digest
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / 'throws.tmp'
    temporary.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    temporary.replace(folder / 'throws.json')
    return data


def same_destination(own, example):
    """An area candidate, never proof of equivalent smoke coverage or flash effect."""
    if own['weapon'] != example['weapon'] or own['side'] != example['side']:
        return None
    a, b = own.get('landing'), example.get('landing')
    if not a or not b:
        return None
    x, y = a['position'], b['position']
    distance, height = math.hypot(x[0]-y[0], x[1]-y[1]), abs(x[2]-y[2])
    if distance > 96 or height > 48:
        return None
    return round(distance, 1)


def capture_throw(match, demo, player, throw_id, progress=lambda **kw: None):
    from .visual_capture import render_plan, fingerprint
    r, e = next(((r, e) for r in match.rounds for e in r.events if e.id == throw_id
                 and e.kind == 'grenade_thrown' and e.actor == player), (None, None))
    if not e or r.live_tick is None or not r.live_tick <= e.tick <= (r.end_tick or r.observed_until):
        raise ValueError('Choose a live recorded throw by the selected player.')
    lo = max(r.live_tick, e.tick-round(match.tick_rate))
    hi = min(r.end_tick or r.observed_until, e.tick+round(.25*match.tick_rate))
    plan = [{'id': f'r{r.number}-t{lo}-{hi}', 'round': r.number, 'start_tick': lo, 'end_tick': hi,
             'event_ids': [e.id], 'frame_stride': 1, 'capture_purpose': 'utility_throw'}]
    root, receipts = render_plan(match, demo, player, plan, progress=progress)
    receipt = receipts[0]
    photos = []
    for role, offset in [('Your setup', -.75), ('Your aim before release', -.25), ('Around release', 0), ('Just after release', .125)]:
        frame = min(receipt['frames'], key=lambda f: abs(f['tick']-(e.tick+offset*match.tick_rate)))
        photos.append({'role': role, 'tick': frame['tick'], 'url': f"/api/visual/frame/{fingerprint(match)}/{player}/{receipt['id']}/{frame['file']}",
                       'sha256': frame['sha256'], 'file': str(root/receipt['id']/frame['file'])})
    return {'throw_id': e.id, 'throw_tick': e.tick, 'player': player,
            'source_sha256': match.extraction['demo_sha256'], 'photos': photos, 'perspective': 'Actual first-person demo replay',
            'timing_uncertainty_ticks': receipt['timing_uncertainty_ticks']}


def load_throw_capture(match, player, throw_id):
    digest = match.extraction.get('demo_sha256', '')
    if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        return None
    safe = hashlib.sha256(f'{player}:{throw_id}'.encode()).hexdigest()
    try:
        data = json.loads((STORE/digest/(safe+'.json')).read_text(encoding='utf-8'))
        event = next((e for r in match.rounds for e in r.events if e.id == throw_id and e.actor == player and e.kind == 'grenade_thrown'), None)
        if (not event or data['throw_id'] != throw_id or not data.get('photos') or data.get('throw_tick') != event.tick
                or data.get('player') != player or data.get('source_sha256') != digest):
            return None
        if all(hashlib.sha256(Path(p['file']).read_bytes()).hexdigest() == p['sha256'] for p in data['photos']):
            return data
    except (ValueError, OSError, KeyError):
        pass
    return None


def save_throw_capture(match, player, capture):
    safe = hashlib.sha256(f"{player}:{capture['throw_id']}".encode()).hexdigest()
    folder = STORE/match.extraction['demo_sha256']
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder/(safe+'.tmp')
    temporary.write_text(json.dumps(capture, ensure_ascii=False), encoding='utf-8')
    temporary.replace(folder/(safe+'.json'))


def tutorial_catalog():
    path = Path(__file__).parent / 'knowledge/utility_tutorials.json'
    return json.loads(path.read_text(encoding='utf-8'))


def landing_area(match, own):
    """Conservative callout inference from nearby native navigation samples.

    A callout is an area match, never exact coverage or line of sight.
    Require several samples to agree and reject nearby conflicting labels.
    """
    if not own or not own.get('landing'):
        return None
    point = own['landing']['position']
    samples = [s for r in match.rounds for s in r.samples if s.xyz and s.place
               and abs(s.xyz[2]-point[2]) <= 32 and math.dist(s.xyz, point) <= 48]
    if len(samples) < 3 or len({s.place for s in samples}) != 1:
        return None
    return samples[0].place


def visual_comparisons(match, player, sequences):
    """Put actual replay photos first; never promote origin-only analogues here."""
    details = load_details(match)
    catalog = tutorial_catalog()
    results = []
    events = {e.id: (r, e) for r in match.rounds for e in r.events}
    for row in sequences:
        for card in row['cards']:
            for tid in card['throw_ids']:
                r, e = events[tid]
                own = details['throws'].get(tid) if details else None
                area = landing_area(match, own)
                spawn = spawn_context(match, r, e, own, area)
                capture = load_throw_capture(match, player, tid)
                options = []
                if own:
                    for tutorial in catalog['tutorials']:
                        if tutorial['map'] != match.map_name:
                            continue
                        if tutorial.get('verification') == 'published_photos_and_pro_usage_inspected':
                            if (area in tutorial.get('target_nav_places', []) and own['side'] == tutorial['side']
                                    and own['weapon'] == tutorial['weapon']):
                                options.append((96, tutorial['id'], tutorial))
                            continue
                        if tutorial.get('verification') != 'replay_and_native_controls_inspected':
                            continue
                        if tutorial['source_sha256'] == match.extraction.get('demo_sha256') and tutorial['throw_id'] == tid:
                            continue
                        distance = same_destination(own, tutorial)
                        if distance is not None:
                            options.append((distance, tutorial['id'], tutorial))
                options.sort(key=lambda x: (x[0], x[1]))
                alternative = options[0][2] if options else None
                # An early release from a matched spawn is a different timing
                # problem from a repositioned setup, even with the same landing.
                if spawn and spawn['early_spawn_release']:
                    alternative = None
                reason = 'Render this throw to compare its landing with photographed pro setups.'
                heading = 'Your throw'
                if own and not alternative:
                    reason = 'No photographed pro tutorial matches this landing area yet. Nearby throws with different destinations are not offered as replacements.'
                if alternative:
                    heading = alternative['job']
                    controls = own.get('controls') or {}
                    if alternative.get('verification') == 'published_photos_and_pro_usage_inspected':
                        flight = own['landing']['flight_seconds']
                        reason = f"Your {card['label'].lower()} detonates in {alternative['target']} after {flight:.1f}s of flight. "
                        reason += ('This is another setup for that area, not a demonstrated timing improvement. '
                                   'Compare travel from your spawn, preparation, release, flight and bloom before choosing it.')
                    elif controls.get('stationary') is False and alternative['controls']['stationary']:
                        reason = 'These throws use different movement inputs. Movement may be required for your lineup; compare the full setup and outcome before changing your release.'
                    elif controls.get('tutorial_ready'):
                        reason = 'Your release already resembles this pro technique. Keep what works; use the pictures to check your setup and aim rather than change it just because it is different.'
                    else:
                        reason = 'Try the photographed pro setup for the same landing area, then compare its coverage from the opponent’s view.'
                if spawn and spawn.get('coaching'):
                    reason = spawn['coaching']
                    heading = 'Keep your opening timing' if spawn['status'] == 'early_spawn_release_to_target' else 'Review your spawn setup'
                results.append({'throw_id': tid, 'round': r.number, 'family': card['family'], 'label': card['label'],
                    'recommendation': throw_recommendation(card, row, tid, spawn),
                    'practice_lineup_ids': [l['id'] for l in REFERENCE['lineups'] if l['map'] == match.map_name
                                           and l['side'] == e.actor_side and l['weapon'] == grenade_weapon(e.weapon)],
                    'origin': e.place, 'title': heading, 'photos': [{k:v for k,v in p.items() if k != 'file'} for p in capture['photos']] if capture else [],
                    'photo_status': 'ready' if capture else 'not_rendered', 'alternative': alternative, 'coaching': reason,
                    'spawn_context': spawn, 'spawn_tutorial': spawn['recipe'] if spawn and spawn['early_spawn_release'] else None,
                    'verdict': 'keep_opening_timing' if spawn and spawn['status'] == 'early_spawn_release_to_target' else 'review',
                    'comparison_note': ('Same target area, not proven identical coverage. Check gaps, teammate exposure and timing in practice. Published flight times may differ with the game build.' if alternative else None),
                    'evidence': {'throw': e.model_dump(), 'details': own, 'landing_nav_area': area,
                                 'match_basis': 'spawn_specific_review' if spawn and spawn['early_spawn_release'] else 'nearby_native_nav_samples_to_published_target' if alternative and alternative.get('target_nav_places') else 'native_endpoints' if alternative else None,
                                 'spawn': spawn,
                                 'matching_distance_units': options[0][0] if alternative and options and not alternative.get('target_nav_places') else None}})
    return results
