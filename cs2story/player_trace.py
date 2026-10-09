"""Bounded player-camera evidence, independent of narrative detail filtering."""
import json
import math


def player_trace(match, round_, player, start, end):
    names = {p.id: {'name': p.name, 'team': match.teams[p.team]} for p in match.players}
    samples = sorted((s for s in round_.samples if s.player == player.id and s.alive
                      and start <= s.tick <= end), key=lambda s: s.tick)
    facts = []
    def add(kind, tick, data, refs):
        fact = {'id': f'trace:{round_.number}:{player.id}:{len(facts)}', 'kind': kind,
                'tick': tick, 'seconds': round((tick-round_.live_tick)/match.tick_rate, 3),
                'phase': 'live', 'evidence_ids': refs,
                'text': json.dumps(data, ensure_ascii=False)}
        facts.append(fact)
    events = sorted((e for e in round_.events if start <= e.tick <= end
                     and player.id in {e.actor, e.target, e.assister}), key=lambda e: (e.tick, e.kind != 'player_hurt', e.id))
    combat = [e for e in events if e.kind in {'player_hurt', 'player_death', 'player_blind'}]
    # Select snapshots for changes the camera can actually observe, with bounded
    # input. Opening/location changes matter, then engagement states and inspection.
    chosen = {}
    def choose(s, priority):
        chosen[s.id] = (max(priority, chosen.get(s.id, (0, None))[0]), s)
    if samples:
        choose(samples[0], 100)
        last_place = samples[0].place
        changes = 0
        for s in samples[1:]:
            if s.place and s.place != last_place:
                if changes < 4: choose(s, 80-changes)
                changes += 1; last_place = s.place
        for event in combat:
            state = next((s for s in reversed(samples) if s.tick <= event.tick), None)
            if state and event.tick-state.tick <= match.tick_rate/2:
                choose(state, 85 if event.kind == 'player_death' else 65)
        previous = samples[0]
        for s in samples[1:]:
            for field in ('inspecting_weapon','reloading','scoped','airborne'):
                if getattr(s, field) is True and getattr(previous, field) is not True:
                    choose(s, 90 if field == 'inspecting_weapon' else 70)
            if s.weapon != previous.weapon and s.weapon: choose(s, 75)
            previous = s
        picked = sorted(sorted(chosen.values(), key=lambda x: (-x[0], x[1].tick))[:14], key=lambda x:x[1].tick)
        for _, s in picked:
            state = {'player': player.name, 'seconds': round((s.tick-round_.live_tick)/match.tick_rate,3),
                     'side': 'T' if s.side == 2 else 'CT', 'place': s.place,
                     'weapon': s.weapon, 'health': s.health, 'xyz': s.xyz,
                     'horizontal_speed_units_per_second': round(math.hypot(*s.velocity[:2]),1) if s.velocity else None,
                     'view_pitch_yaw': s.view_angles, 'duck_amount': s.duck_amount,
                     'walking_state': s.walking, 'scoped': s.scoped, 'airborne': s.airborne,
                     'ammo_clip': s.ammo_clip, 'reloading': s.reloading,
                     'weapon_inspection_state': s.inspecting_weapon,
                     'inspect_input_pressed': s.inspect_pressed,
                     'basis': 'state snapshot; unknown fields omitted; no visibility or animation reconstruction'}
            add('player_state', s.tick, {k:v for k,v in state.items() if v is not None}, [s.id])
    # Preserve fatal damage as well as deaths. The older event prose dropped the
    # fatal hit, which made it impossible to describe the build-up to an elimination.
    clusters = []
    for event in combat:
        pair = tuple(sorted(x for x in (event.actor,event.target) if x))
        if clusters and clusters[-1]['pair'] == pair and event.tick-clusters[-1]['events'][-1].tick <= match.tick_rate:
            clusters[-1]['events'].append(event)
        else: clusters.append({'pair':pair,'events':[event]})
    for cluster in clusters:
        records = cluster['events']
        rows = []
        for e in records:
            rows.append({'kind':e.kind, 'seconds':round((e.tick-round_.live_tick)/match.tick_rate,3),
                'actor':names.get(e.actor), 'target':names.get(e.target), 'assister':names.get(e.assister),
                'actor_place':e.place, 'target_place':e.target_place, 'weapon':e.weapon,
                'health_removed':e.damage if e.kind == 'player_hurt' else None,
                'target_health_after':e.health, 'blind_duration_seconds':e.duration if e.kind == 'player_blind' else None, 'shot_context': e.data if e.kind == 'player_death' else None, 'headshot':e.headshot if e.kind == 'player_death' else None})
        add('combat_exchange',records[0].tick,{'events':[{k:v for k,v in row.items() if v is not None} for row in rows],
             'basis':'health removed, not reported overkill; separate records may describe the same fatal hit'},[e.id for e in records])
    reloads = [e for e in events if e.kind == 'weapon_reload']
    for e in reloads[:3]:
        add('reload',e.tick,{'player':player.name,'seconds':round((e.tick-round_.live_tick)/match.tick_rate,3),
                           'action':'reload event','place':e.place},[e.id])
    from .parser import UTILITY
    shots = [e for e in events if e.kind == 'weapon_fire' and e.actor == player.id
             and e.weapon not in UTILITY and not (e.weapon or '').startswith('knife') and e.weapon != 'c4']
    if shots:
        add('firing_span',shots[0].tick,{'player':player.name,'fire_events':len(shots),
            'first_seconds':round((shots[0].tick-round_.live_tick)/match.tick_rate,3),
            'last_seconds':round((shots[-1].tick-round_.live_tick)/match.tick_rate,3),
            'basis':'fire events; not hits, aim quality, targets or continuous shooting'},[e.id for e in shots])
    return sorted(facts,key=lambda f:(f['tick'],f['id']))
