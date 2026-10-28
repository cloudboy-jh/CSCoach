"""Spawn eligibility and opening timing; flight time alone never ranks a smoke."""
import json
import math
from pathlib import Path


def spawn_catalog():
    return json.loads((Path(__file__).parent/'knowledge/utility_spawns.json').read_text(encoding='utf-8'))


def spawn_context(match, round_, event, own=None, area=None):
    if event.weapon not in {'smokegrenade', 'weapon_smokegrenade'} or round_.live_tick is None:
        return None
    release_seconds = (event.tick-round_.live_tick)/match.tick_rate
    if release_seconds < 0:
        return None
    landing = (own or {}).get('landing')
    detonation_tick = (landing or {}).get('tick')
    if not isinstance(detonation_tick, (int, float)) or not math.isfinite(detonation_tick) or detonation_tick < event.tick:
        detonation_tick = None
    result = {'status': 'unknown_spawn', 'release_seconds': round(release_seconds, 3),
              'detonation_seconds': round((detonation_tick-round_.live_tick)/match.tick_rate, 3) if detonation_tick is not None else None,
              'timing_basis': 'Seconds since freeze time ended. Detonation starts smoke formation; full sightline coverage is not measured.',
              'recipe': None, 'early_spawn_release': False}
    # A later snapshot can be a travelled-to position, not the assigned spawn.
    starts = [s for s in round_.samples if s.player == event.actor and s.tick == round_.live_tick
              and s.alive and s.xyz and s.side == event.actor_side and s.airborne is False
              and s.duck_amount is not None and s.duck_amount <= .1]
    if len(starts) != 1:
        return result
    start = starts[0]
    candidates = []
    for recipe in spawn_catalog()['spawns']:
        if recipe['map'] != match.map_name or recipe['side'] != event.actor_side:
            continue
        x,y,z = recipe['console_eye_position']
        if math.hypot(start.xyz[0]-x,start.xyz[1]-y) <= 2 and abs(start.xyz[2]-(z-64)) <= 8:
            candidates.append(recipe)
    if len(candidates) != 1:
        result['status'] = 'unmatched_spawn'
        return result
    recipe = candidates[0]
    result.update(status='published_spawn_position_match', recipe=recipe, start_sample_id=start.id,
                  start_position=list(start.xyz), variant_match='not_asserted',
                  eligibility='Position matches this published spawn. The precise aim/input variant and current-build coverage still need verification.')
    # Early timing alone is insufficient: require nearby release evidence too.
    release = [s for s in round_.samples if s.player == event.actor and s.tick == event.tick and s.alive and s.xyz]
    if len(release) == 1:
        distance = math.hypot(release[0].xyz[0]-start.xyz[0],release[0].xyz[1]-start.xyz[1])
        result['release_displacement_units'] = round(distance, 2)
        result['early_spawn_release'] = release_seconds <= 1 and distance <= 32
    if result['early_spawn_release']:
        if area in recipe['target_nav_places'] and result['detonation_seconds'] is not None:
            result['status'] = 'early_spawn_release_to_target'
            result['coaching'] = (f"Keep the early spawn-smoke timing: you released {release_seconds:.2f}s after freeze time ended "
                f"from the position this guide calls spawn #{recipe['source_spawn_number']}. "
                f"The smoke detonated in mid Window at +{result['detonation_seconds']:.2f}s. "
                'That supports an opening mid take. A shorter flight from another setup is not an upgrade without its travel, setup and release time. '
                'Check the bloom and CT sightline before judging when mid was safe; detonation alone does not prove the AWP angle was blocked.')
        else:
            result['coaching'] = (f"You released {release_seconds:.2f}s into the round near a published instant-smoke spawn. "
                'Keep this opening timing in the comparison; verify where your smoke landed before choosing another lineup.')
    return result
