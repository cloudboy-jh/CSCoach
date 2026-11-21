from __future__ import annotations

import math
import hashlib
import statistics
from importlib.metadata import version
from collections import Counter
from pathlib import Path

from .models import Event, Match, Player, Round, Sample

EVENT_TYPES = [
    "round_start", "round_freeze_end", "round_end", "round_officially_ended",
    "player_death", "player_hurt", "player_blind", "weapon_fire", "weapon_reload",
    "smokegrenade_detonate", "hegrenade_detonate", "flashbang_detonate", "inferno_startburn",
    "grenade_thrown", "bomb_pickup", "bomb_dropped", "player_given_c4",
    "bomb_beginplant", "bomb_planted", "bomb_begindefuse", "bomb_defused", "bomb_exploded",
    "player_disconnect", "cs_win_panel_match",
]
REASONS = {1: "The bomb explodes", 7: "The bomb is defused", 8: "Counter-Terrorists win",
           9: "Terrorists win", 12: "The round clock expires", 17: "Terrorists surrender",
           18: "Counter-Terrorists surrender"}
STRING_REASONS = {'bomb_exploded': 'The bomb explodes', 'bomb_defused': 'The bomb is defused',
                  't_killed': 'Counter-Terrorists win', 'ct_killed': 'Terrorists win',
                  'time_ran_out': 'The round clock expires', 't_surrender': 'Terrorists surrender',
                  'ct_surrender': 'Counter-Terrorists surrender'}
UTILITY = {"smokegrenade", "flashbang", "hegrenade", "molotov", "incgrenade", "decoy"}
TRACE_PROPS = ['pitch', 'yaw', 'velocity_X', 'velocity_Y', 'velocity_Z',
               'duck_amount', 'is_walking', 'is_scoped', 'is_airborne', 'move_type',
               'active_weapon_ammo', 'is_in_reload', 'looking_at_weapon', 'INSPECT']
ROUND_TIME_PROP = 'CCSGameRulesProxy.CCSGameRules.m_iRoundTime'


def value(x):
    if x is None or isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def identity(x):
    x = value(x)
    if x is None or str(x) in {"0", "", "None"}:
        return None
    return str(int(x)) if isinstance(x, (int, float)) else str(x)


def integer(x):
    x = value(x)
    return int(x) if x is not None else None


def weapon_name(x):
    return str(x).removeprefix("weapon_") if value(x) else None


def projectile_releases(parser, rows):
    projectiles = {'smokegrenade': 'CSmokeGrenadeProjectile', 'flashbang': 'CFlashbangProjectile',
                   'hegrenade': 'CHEGrenadeProjectile', 'molotov': 'CMolotovProjectile', 'incgrenade': 'CMolotovProjectile'}
    fires = [e for e in rows.get('weapon_fire', []) if weapon_name(e.get('weapon')) in projectiles]
    if not fires:
        return []
    tracks = parser.parse_grenades().dropna(subset=['x', 'y', 'z'])
    starts = []
    for (owner, entity, kind), group in tracks.groupby(['steamid', 'grenade_entity_id', 'grenade_type']):
        group = group.sort_values('tick')
        for _, life in group.groupby((group['tick'].diff().fillna(1) > 1).cumsum()):
            starts.append((identity(owner), kind, int(life.iloc[0]['tick']), int(entity)))
    derived = []
    for event in fires:
        kind = projectiles.get(weapon_name(event.get('weapon')))
        candidates = [s for s in starts if kind and s[0] == identity(event.get('user_steamid'))
                      and s[1] == kind and event['tick'] <= s[2] <= event['tick']+32]
        if len(candidates) == 1:
            s = candidates[0]
            if sum(identity(f.get('user_steamid')) == s[0] and projectiles[weapon_name(f.get('weapon'))] == s[1]
                   and f['tick'] <= s[2] <= f['tick']+32 for f in fires) != 1:
                continue
            derived.append({**event, 'tick': s[2], 'release_basis': 'native_projectile_spawn',
                            'input_tick': int(event['tick']), 'entityid': s[3], 'game_time': None})
    return derived


def parse_demo(path: str | Path, sample_seconds: float = 0.25) -> Match:
    """Parse one extracted SourceTV CS2 .dem; never fetch URLs or unpack archives."""
    from demoparser2 import DemoParser

    path = Path(path)
    if not 0.25 <= sample_seconds <= 5:
        raise ValueError("Sampling must be between 0.25 and 5 seconds")
    with path.open("rb") as f:
        if f.read(8) != b"PBDEMS2\0":
            raise ValueError("Expected an extracted CS2 .dem file (PBDEMS2 header)")
    parser = DemoParser(str(path))
    header = parser.parse_header()
    available = set(parser.list_game_events())
    # demoparser2 synthesizes these from game-state transitions in newer demos;
    # list_game_events reports raw events and can omit both boundary names.
    wanted = [n for n in EVENT_TYPES if n in available or n in {'round_start', 'round_end'}]
    frames = dict(parser.parse_events(
        wanted, player=["last_place_name", "team_num", "team_clan_name"],
        other=["total_rounds_played", "is_warmup_period", "game_time"],
    ))
    rows = {n: [d for d in df.to_dict("records") if not d.get("is_warmup_period")]
            for n, df in frames.items()}
    # Newer demos omit grenade_thrown. Require a unique native projectile
    # spawn shortly after the matching weapon input; do not use input time
    # as release time, or infer throws from detonation positions.
    if 'grenade_thrown' not in available:
        rows['grenade_thrown'] = projectile_releases(parser, rows)
    warnings = []
    times = sorted({(int(d["tick"]), float(d["game_time"]))
                    for records in rows.values() for d in records if value(d.get("game_time")) is not None})
    rates = [(b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(times, times[1:])
             if b[1] > a[1] and b[0] > a[0]]
    tick_rate = round(statistics.median(rates), 3) if rates else 64.0
    if not rates:
        warnings.append("Tick rate was unavailable; timestamps assume 64 ticks per second.")
    if not 16 <= tick_rate <= 256:
        raise ValueError("Cannot establish a plausible demo tick rate")
    freezes = rows.get("round_freeze_end", [])
    ends = sorted(rows.get("round_end", []), key=lambda d: d["tick"])
    starts = rows.get("round_start", [])
    if not freezes and not ends:
        raise ValueError("No competitive round boundaries found in this demo")
    last_tick = max(d["tick"] for records in rows.values() for d in records)
    intervals = []
    previous_end = -1
    for end in ends:
        end_tick = int(end["tick"])
        candidates = [f for f in freezes if previous_end < f["tick"] <= end_tick]
        freeze = candidates[-1] if candidates else None
        candidates_start = [s for s in starts if previous_end < s["tick"] <= (freeze or end)["tick"]]
        start = candidates_start[-1]["tick"] if candidates_start else (freeze or end)["tick"]
        intervals.append((int(start), freeze, end))
        previous_end = end_tick
    trailing = [f for f in freezes if f["tick"] > previous_end]
    if trailing:
        f = trailing[-1]
        possible = [s["tick"] for s in starts if previous_end < s["tick"] <= f["tick"]]
        intervals.append((int(max(possible) if possible else f["tick"]), f, None))
        warnings.append("The last round has no result; it is marked as a partial recording.")
    if not intervals:
        raise ValueError("No usable rounds found")

    step = max(1, round(tick_rate * sample_seconds))
    ticks = set()
    bounds = []
    for i, (start, freeze, end) in enumerate(intervals):
        boundary = intervals[i + 1][0] if i + 1 < len(intervals) else last_tick + 1
        stop = min(boundary - 1, last_tick)
        live = int(freeze["tick"]) if freeze else None
        if live is not None:
            ticks.update(range(live, stop + 1, step))
        ticks.add(live if live is not None else start)
        if end:
            ticks.add(int(end["tick"]))
        bounds.append((start, live, end, stop, boundary))
    # Capture state at each action as well as the regular cadence. Native velocity
    # needs consecutive tick history; two preceding ticks support each query.
    # Only cadence/action states and explicit shooter windows are retained.
    for records in rows.values():
        ticks.update(int(d['tick']) for d in records if any(start <= d['tick'] < boundary for start, _, _, _, boundary in bounds))
    # Retain every available tick for the shooter from 300 ms before to 200 ms
    # after each firearm event. Overlapping windows merge; no interpolation.
    dense_ticks = {}
    for d in rows.get('weapon_fire', []):
        pid, gun, tick = identity(d.get('user_steamid')), weapon_name(d.get('weapon')), int(d['tick'])
        if not pid or gun in UTILITY or gun == 'c4' or (gun or '').startswith('knife'):
            continue
        bound = next((b for b in bounds if b[1] is not None and b[1] <= tick <= (int(b[2]['tick']) if b[2] else b[3])), None)
        if bound:
            lo = max(bound[1], tick - math.ceil(.3 * tick_rate))
            hi = min(int(bound[2]['tick']) if bound[2] else bound[3], tick + math.ceil(.2 * tick_rate))
            dense_ticks.setdefault(pid, set()).update(range(lo, hi + 1))
    # Paired combat windows retain BOTH participants, including the player who
    # takes damage without firing. Never interpolate an enemy from cadence data.
    for d in rows.get('player_hurt', []):
        tick = int(d['tick'])
        actor, target = identity(d.get('attacker_steamid')), identity(d.get('user_steamid'))
        if not actor or not target or actor == target:
            continue
        bound = next((b for b in bounds if b[1] is not None and b[1] <= tick <= (int(b[2]['tick']) if b[2] else b[3])), None)
        if bound:
            window = range(max(bound[1], tick - math.ceil(.25 * tick_rate)), tick + 1)
            for pid in (actor, target):
                dense_ticks.setdefault(pid, set()).update(window)
    retained_ticks = ticks.union(*(dense_ticks.values()))
    query_ticks = {t - offset for t in retained_ticks for offset in (0, 1, 2) if t - offset >= 0}
    tick_df = parser.parse_ticks(
        ["X", "Y", "Z", "health", "is_alive", "team_num", "team_clan_name",
         "last_place_name", "active_weapon_name", "balance", "current_equip_value", "inventory",
         "armor_value", "has_helmet", "has_defuser", ROUND_TIME_PROP, *TRACE_PROPS], ticks=sorted(query_ticks),
    )
    raw_samples = [d for d in tick_df[tick_df['tick'].isin(retained_ticks)].to_dict('records')
                   if d['tick'] in ticks or d['tick'] in dense_ticks.get(identity(d['steamid']), ())]
    players = {}
    teams = {"A": "Roster A", "B": "Roster B"}
    normalized_rounds = []
    for idx, (start, live, end, stop, boundary) in enumerate(bounds):
        samples_here = [d for d in raw_samples if start <= d["tick"] < boundary]
        first_tick = min((d["tick"] for d in samples_here), default=start)
        roster = [d for d in samples_here if d["tick"] == first_tick and integer(d.get("team_num")) in {2, 3}]
        side_teams = {}
        # Team numbers are sides, not team identities. Follow roster overlap through swaps.
        votes = {side: Counter(players[identity(d["steamid"])].team for d in roster
                               if integer(d["team_num"]) == side and identity(d["steamid"]) in players)
                 for side in (2, 3)}
        if not players:
            side_teams = {"2": "A", "3": "B"}
        else:
            direct = votes[2]["A"] + votes[3]["B"]
            swapped = votes[2]["B"] + votes[3]["A"]
            if direct == swapped == 0:
                warnings.append(f"Round {idx + 1}: team identity could not be recovered from roster overlap.")
                side_teams = normalized_rounds[-1].side_teams.copy()
            else:
                side_teams = {"2": "A" if direct >= swapped else "B", "3": "B" if direct >= swapped else "A"}
        for d in samples_here:
            pid = identity(d["steamid"])
            side = integer(d.get("team_num"))
            if not pid or side not in {2, 3}:
                continue
            team = side_teams[str(side)]
            if pid not in players:
                players[pid] = Player(id=pid, name=str(d["name"]), team=team)
            elif players[pid].team != team and d["tick"] == first_tick:
                warnings.append(f"Round {idx + 1}: {players[pid].name} changed roster; team selection uses their original roster.")
            clan = value(d.get("team_clan_name"))
            if clan:
                teams[team] = str(clan)
        samples = [Sample(id=f"s:{d['tick']}:{identity(d['steamid'])}", tick=int(d["tick"]),
                          player=identity(d["steamid"]), side=int(d["team_num"]), alive=bool(d["is_alive"]),
                          health=integer(d.get("health")), place=value(d.get("last_place_name")) or None,
                          weapon=weapon_name(d.get("active_weapon_name")),
                          velocity=tuple(float(d[k]) for k in ('velocity_X','velocity_Y','velocity_Z'))
                          if all(value(d.get(k)) is not None for k in ('velocity_X','velocity_Y','velocity_Z')) else None,
                          view_angles=tuple(float(d[k]) for k in ('pitch','yaw'))
                          if all(value(d.get(k)) is not None for k in ('pitch','yaw')) else None,
                          duck_amount=value(d.get('duck_amount')),
                          walking=bool(d['is_walking']) if value(d.get('is_walking')) is not None else None,
                          scoped=bool(d['is_scoped']) if value(d.get('is_scoped')) is not None else None,
                          airborne=bool(d['is_airborne']) if value(d.get('is_airborne')) is not None else None,
                          move_type=integer(d.get('move_type')),
                          ammo_clip=integer(d.get('active_weapon_ammo')),
                          reloading=bool(d['is_in_reload']) if value(d.get('is_in_reload')) is not None else None,
                          inspecting_weapon=bool(d['looking_at_weapon']) if value(d.get('looking_at_weapon')) is not None else None,
                          inspect_pressed=bool(d['INSPECT']) if value(d.get('INSPECT')) is not None else None,
                          balance=integer(d.get('balance')) if d['tick'] == live else None,
                          equipment_value=integer(d.get('current_equip_value')) if d['tick'] == live else None,
                          inventory=list(d['inventory']) if isinstance(d.get('inventory'), (list, tuple)) else None,
                          armor=integer(d.get('armor_value')) if d['tick'] == live else None,
                          helmet=bool(d['has_helmet']) if d['tick'] == live and value(d.get('has_helmet')) is not None else None,
                          defuse_kit=bool(d['has_defuser']) if d['tick'] == live and value(d.get('has_defuser')) is not None else None,
                          xyz=tuple(float(d[k]) for k in ("X", "Y", "Z"))
                          if all(value(d.get(k)) is not None for k in ("X", "Y", "Z")) else None)
                   for d in samples_here if identity(d["steamid"]) in players and integer(d.get("team_num")) in {2, 3}]
        events = []
        for kind, records in rows.items():
            for event_idx, d in enumerate(records):
                tick = int(d["tick"])
                if not start <= tick < boundary:
                    continue
                attacker_event = kind in {"player_death", "player_hurt", "player_blind"}
                actor_prefix = "attacker" if attacker_event else "user"
                actor = identity(d.get(actor_prefix + "_steamid"))
                target = identity(d.get("user_steamid")) if attacker_event else None
                assister = identity(d.get("assister_steamid")) if kind == "player_death" else None
                for prefix in ([actor_prefix, "user", "assister"] if attacker_event else ["user"]):
                    pid = identity(d.get(prefix + "_steamid"))
                    side = integer(d.get(prefix + "_team_num"))
                    if pid and pid not in players:
                        if side not in {2, 3}:
                            continue
                        players[pid] = Player(id=pid, name=str(d.get(prefix + "_name") or pid), team=side_teams[str(side)])
                events.append(Event(
                    id=f"e:{kind}:{event_idx}", tick=tick, kind=kind,
                    actor=actor if actor in players else None,
                    target=target if target in players else None,
                    assister=assister if assister in players else None,
                    actor_side=integer(d.get(actor_prefix + "_team_num")),
                    target_side=integer(d.get("user_team_num")) if attacker_event else None,
                    place=value(d.get(actor_prefix + "_last_place_name")) or None,
                    target_place=value(d.get("user_last_place_name")) if attacker_event else None,
                    weapon=weapon_name(d.get("weapon")), reported_damage=int(d.get("dmg_health") or 0),
                    health=integer(d.get("health")), headshot=bool(d.get("headshot", False)),
                    duration=value(d.get("blind_duration")),
                    data={k: value(d[k]) for k in ("winner", "reason", "site", "haskit", "x", "y", "z", "thrusmoke", "penetrated", "assistedflash", "attackerblind", "attackerinair", "noscope", "distance", "release_basis", "input_tick", "entityid") if k in d},
                ))
        events.sort(key=lambda e: (e.tick, e.kind != "player_hurt", e.id))
        health = {s.player: s.health for s in samples if s.tick == first_tick and s.health is not None}
        for e in events:
            if e.kind == "player_hurt" and e.target:
                prior = health.get(e.target, 100)
                e.damage = min(max(0, prior), max(0, e.reported_damage))
                health[e.target] = e.health if e.health is not None else max(0, prior - e.damage)
        end_tick = int(end["tick"]) if end else None
        winner_side = {'T': '2', 'CT': '3'}.get(str(end['winner']), str(end['winner'])) if end else None
        winner = side_teams.get(winner_side) if end else None
        raw_reason = end['reason'] if end else None
        reason = (STRING_REASONS.get(raw_reason, str(raw_reason)) if isinstance(raw_reason, str)
                  else REASONS.get(int(raw_reason), str(end.get('message', 'Round ended')))) if end else 'Recording ends before the round result'
        # The live-start counter is pre-result; synthesized end counters can already
        # include the just-completed round. Using the latter shifts every scene.
        number = int((intervals[idx][1] or end).get('total_rounds_played', idx)) + 1
        if live is None:
            warnings.append(f"Round {number}: freeze-end is absent; no live-play narrative is inferred.")
        normalized_rounds.append(Round(number=number, start_tick=start, live_tick=live,
                                       time_limit_seconds=next((integer(d.get(ROUND_TIME_PROP)) for d in roster if integer(d.get(ROUND_TIME_PROP)) and integer(d.get(ROUND_TIME_PROP)) > 0), None),
                                       end_tick=end_tick, observed_until=stop, boundary_tick=boundary,
                                       winner=winner, reason=reason, side_teams=side_teams, events=events,
                                       samples=[s for s in samples if s.tick in ticks],
                                       movement_samples=[s for s in samples if s.tick not in ticks]))
    if not normalized_rounds or not players:
        raise ValueError("No players or playable rounds found")
    if "player_hurt" not in available:
        warnings.append("Damage events are unavailable; zero recorded damage does not mean no damage occurred.")
    unit = "second" if sample_seconds == 1 else "seconds"
    warnings.append(f"General movement is sampled every {sample_seconds:g} {unit}; short movements outside dense shooting windows can be missed. Place labels come directly from the demo.")
    with path.open('rb') as source_file:
        demo_sha256 = hashlib.file_digest(source_file, 'sha256').hexdigest()
    return Match(extraction={'version': 'utility_context_v1', 'parser': 'demoparser2==' + version('demoparser2'),
                 'available_events': sorted(available),
                 'derived_throw_count': sum(e.data.get('release_basis') == 'native_projectile_spawn' for r in normalized_rounds for e in r.events),
                 'throw_coverage': 'native_event_stream' if 'grenade_thrown' in available else 'unique_input_projectile_pairs_partial',
                 'inventory_scope': 'all_retained_snapshots',
                 'demo_sha256': demo_sha256,
                 'combat_windows': {'before_seconds': .25, 'participants': 'both', 'interpolated': False},
                 'shooting_windows': {'before_seconds': .3, 'after_seconds': .2,
                                      'requested_stride_ticks': 1, 'interpolated': False},
                 'shot_timing': 'integer event tick; subtick fire time unavailable',
                 'state_cadence_seconds': sample_seconds, 'event_anchored': True,
                 'fields': TRACE_PROPS, 'velocity_basis': 'native adjacent tick history',
                 'limits': ['Snapshots do not establish visibility or unobserved routes.',
                            'Inspect input is distinct from weapon inspection state.',
                            'Walking state does not establish audible footsteps.']}, source=path.name, map_name=header.get("map_name", "unknown"), tick_rate=tick_rate,
                 sample_seconds=sample_seconds, complete=bool(rows.get("cs_win_panel_match")),
                 players=list(players.values()), teams=teams, rounds=normalized_rounds,
                 warnings=list(dict.fromkeys(warnings)))
