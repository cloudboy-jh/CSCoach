from __future__ import annotations

from collections import Counter

from .models import Event, Match, Player, Round, Sample
from .parser import UTILITY
from .context import match_context, round_context
from .feedback import build_feedback
from .analysis import arc_facts
from .round_state import reconstruct_round, consequence_facts
from .knowledge import tactical_reference

WEAPONS = {"ak47": "AK-47", "m4a1_silencer": "M4A1-S", "m4a1": "M4A4", "awp": "AWP",
           "usp_silencer": "USP-S", "hkp2000": "P2000", "glock": "Glock-18", "p250": "P250",
           "fiveseven": "Five-SeveN", "deagle": "Desert Eagle", "smokegrenade": "smoke grenade",
           "flashbang": "flashbang", "hegrenade": "HE grenade", "molotov": "Molotov",
           "incgrenade": "incendiary grenade", "decoy": "decoy grenade", "inferno": "incendiary fire",
           "knife_t": "a knife", "knife": "a knife", "mac10": "MAC-10", "famas": "FAMAS"}
PLACES = {"TSpawn": "T spawn", "CTSpawn": "CT spawn", "BombsiteA": "bombsite A", "BombsiteB": "bombsite B"}


def place(name):
    return PLACES.get(name, name) if name else "an unlabelled position"


def weapon(name):
    return WEAPONS.get(name, name.replace("_", " ")) if name else "an unrecorded weapon"


def amount(count: int, singular: str, plural: str | None = None):
    return f"{count} {singular if count == 1 else plural or singular + 's'}"


def enemy(e: Event) -> bool:
    return (e.actor is not None and e.target is not None and e.actor != e.target
            and e.actor_side in {2, 3} and e.target_side in {2, 3} and e.actor_side != e.target_side)


def select(match: Match, player: str | None = None, team: str | None = None) -> list[Player]:
    if player is not None and team is not None:
        raise ValueError("Select a player or a team")
    if player is not None:
        by_id = [p for p in match.players if p.id == player]
        found = by_id or [p for p in match.players if p.name.casefold() == player.casefold()]
        if not found:
            raise ValueError("Player not found; use the roster to choose a player ID")
        if len(found) > 1:
            raise ValueError("That name belongs to multiple players; select by player ID")
        return found
    if team is not None:
        by_id = [t for t in match.teams if t == team]
        found = by_id or [t for t, label in match.teams.items() if label.casefold() == team.casefold()]
        if len(found) != 1:
            raise ValueError("Team not found or ambiguous; choose the roster ID A or B")
        return [p for p in match.players if p.team == found[0]]
    return match.players


def facts_to_text(facts: list[dict]) -> str:
    return " ".join(f["text"] for f in facts)


def action_text(e: Event, pid: str, names: dict[str, str]) -> tuple[str, int] | None:
    """Only observable actions. Return prose and selection priority."""
    n = names[pid]
    actor = names.get(e.actor, "the environment")
    target = names.get(e.target, "an unidentified player")
    loc = f" near {place(e.place)}" if e.place else ""
    victim_loc = f" near {place(e.target_place)}" if e.target_place else ""
    if e.kind == "player_death":
        if e.target == pid:
            if e.actor is None or e.actor == pid or e.weapon in {"world", "planted_c4"}:
                cause = "the bomb blast" if e.weapon == "planted_c4" else "environmental damage"
                return f"{n}'s life ends{victim_loc}, killed by {cause}.", 100
            relation = "teammate " if e.actor_side == e.target_side else ""
            return f"{relation}{actor} ends {n}'s life with {weapon(e.weapon)}{victim_loc}.", 100
        if e.actor == pid and e.target:
            relation = "teammate " if e.actor_side == e.target_side else ""
            head = " — a headshot" if e.headshot else ""
            return f"{n} brings down {relation}{target} with {weapon(e.weapon)}{loc}{head}.", 100
        if e.assister == pid and enemy(e):
            return f"{n} is credited with an assist as {actor} eliminates {target}.", 90
    elif e.kind == "player_hurt" and e.damage:
        if e.actor == pid and e.target != pid:
            # Hurt events can report the shared M4 family code even for an M4A1-S.
            damage_weapon = 'an M4 rifle' if e.weapon == 'm4a1' else weapon(e.weapon)
            return f"{n} deals {e.damage} health damage to {target} with {damage_weapon}{loc}.", 40
        if e.target == pid:
            remaining = f", leaving {e.health} health" if e.health is not None else ""
            return f"{n} takes {e.damage} health damage from {actor}{remaining}.", 40
    elif e.kind == "player_blind":
        duration = f" for {e.duration:.1f} seconds" if e.duration is not None else ""
        if e.target == pid:
            return f"{n} is flashed by {actor}{duration}.", 35
        if e.actor == pid:
            return f"{n}'s flash catches {target}{duration}.", 35
    elif e.actor == pid:
        if e.kind == "weapon_fire" and e.weapon in UTILITY:
            article = "an" if e.weapon in {"hegrenade", "incgrenade"} else "a"
            return f"{n} throws {article} {weapon(e.weapon)}{loc}.", 75
        if e.kind == "weapon_reload":
            return f"{n} reloads{loc}.", 20
        if e.kind == "smokegrenade_detonate":
            # e.place is the thrower's CURRENT label, not the smoke's destination.
            return f"A smoke grenade thrown by {n} blooms.", 45
        if e.kind == "hegrenade_detonate":
            return f"{n}'s HE grenade detonates.", 40
        if e.kind == "inferno_startburn":
            return f"Fire from {n}'s incendiary flares into life.", 45
        if e.kind == "bomb_beginplant":
            return f"{n} begins planting the bomb{loc}.", 85
        if e.kind == "bomb_planted":
            return f"{n} completes the bomb plant{loc}.", 100
        if e.kind == "bomb_begindefuse":
            return f"{n} begins defusing the bomb{loc}.", 85
        if e.kind == "bomb_defused":
            return f"{n} completes the defuse{loc}.", 100
        if e.kind == "player_disconnect":
            return f"{n} disconnects from the server.", 100
    return None


def _life(match: Match, r: Round, p: Player, names: dict[str, str], detail: str) -> dict | None:
    if r.live_tick is None:
        return None
    limit = r.end_tick if r.end_tick is not None else r.observed_until
    samples = sorted([s for s in r.samples if s.player == p.id and r.live_tick <= s.tick <= limit], key=lambda s: s.tick)
    relevant = [e for e in r.events if r.live_tick <= e.tick <= limit and p.id in {e.actor, e.target, e.assister}]
    alive_samples = [s for s in samples if s.alive]
    if not alive_samples and not relevant:
        return None
    first = alive_samples[0] if alive_samples else None
    start = first.tick if first else min(e.tick for e in relevant)
    endings = [e for e in relevant if e.tick >= start and (e.kind == "player_death" and e.target == p.id
               or e.kind == "player_disconnect" and e.actor == p.id)]
    ending = min(endings, key=lambda e: e.tick) if endings else None
    end = ending.tick if ending else limit
    final = max((s for s in samples if s.tick <= limit), key=lambda s: s.tick, default=None)
    if ending:
        status = "died" if ending.kind == "player_death" else "disconnected"
    elif r.end_tick is None:
        status = "recording_ended"
    elif final and final.tick == r.end_tick and final.alive:
        status = "survived"
    else:
        status = "unknown"
    facts = []
    def add(text, tick, ids, priority=50, phase="live"):
        facts.append({"id": f"f:{r.number}:{p.id}:{len(facts)}", "text": text, "tick": tick,
                      "seconds": round((tick - r.live_tick) / match.tick_rate, 1),
                      "evidence_ids": ids, "priority": priority, "phase": phase})
    if first:
        side = "Terrorist" if first.side == 2 else "Counter-Terrorist"
        intro = f"{p.name} begins on the {side} side"
        if first.place:
            intro += f" at {place(first.place)}"
        if first.weapon:
            intro += f", {weapon(first.weapon)} in hand"
        add(intro + ".", start, [first.id], 100)
    else:
        e = min(relevant, key=lambda e: e.tick)
        add(f"{p.name}'s recorded passage begins with their first observed action; the opening position is unavailable.", start, [e.id], 100)

    route = []
    last_place = first.place if first else None
    for s in samples:
        if start < s.tick <= end and s.alive and s.place and s.place != last_place:
            route.append(s)
            last_place = s.place
    # These are observations at sampled times, never claims about the exact path between them.
    if detail != "full" and len(route) > (3 if detail == "compact" else 6):
        budget = 3 if detail == "compact" else 6
        indices = {round(i * (len(route) - 1) / (budget - 1)) for i in range(budget)}
        route = [s for i, s in enumerate(route) if i in indices]
    for s in route:
        add(f"By {(s.tick - r.live_tick) / match.tick_rate:.1f} seconds, {p.name} is at {place(s.place)}.", s.tick, [s.id], 50)
    kills = {(e.tick, e.actor, e.target) for e in r.events if e.kind == "player_death"}
    for e in relevant:
        if not start <= e.tick <= end:
            continue
        if e.kind == "player_hurt" and (e.tick, e.actor, e.target) in kills:
            continue  # The death sentence describes this hit; stats still retain its damage.
        action = action_text(e, p.id, names)
        if action:
            text, priority = action
            add(f"At {(e.tick - r.live_tick) / match.tick_rate:.1f} seconds, {text}", e.tick, [e.id], priority)
    # A quiet passage still describes recorded firing without claiming aim or target.
    if not any(e.kind in {"player_hurt", "player_death"} for e in relevant):
        shots = [e for e in relevant if e.kind == "weapon_fire" and e.actor == p.id and e.weapon not in UTILITY and e.tick <= end]
        if shots:
            counts = Counter(weapon(e.weapon) for e in shots)
            desc = ", ".join(f"{count} times with {w}" for w, count in counts.items())
            add(f"During this passage, {p.name} fires {desc}; no damage or elimination involving them is recorded.", shots[0].tick, [e.id for e in shots], 60)
    end_sample_ids = [final.id] if final and final.tick == limit else []
    if status == "survived":
        ending_text = f"{p.name} is still alive when the round is decided"
        if final.health is not None:
            ending_text += f", with {final.health} health remaining"
        add(ending_text + ".", end, end_sample_ids + [f"r:{r.number}"], 100)
    elif status == "recording_ended":
        add(f"The recording ends before {p.name}'s life has a confirmed conclusion.", end, [f"r:{r.number}"], 100)
    elif status == "unknown":
        add(f"{p.name}'s survival at round end cannot be confirmed from the available records.", end, [f"r:{r.number}", *end_sample_ids], 100)
    phase_actions = []
    for e in r.events:
        if ending and e.tick > end and e.tick <= limit and (e.actor == p.id or e.assister == p.id) and e.kind in {
            "player_death", "player_hurt", "player_blind", "smokegrenade_detonate", "hegrenade_detonate", "inferno_startburn"
        }:
            phase_actions.append((e, "after_death", "After their death"))
        elif r.end_tick is not None and e.tick > r.end_tick and e.kind not in {"round_start", "round_officially_ended", "cs_win_panel_match"}:
            if p.id in {e.actor, e.target, e.assister}:
                phase_actions.append((e, "post_round", "After the round is decided"))
    for e, phase, prefix in phase_actions:
        if e.kind == "player_hurt" and (e.tick, e.actor, e.target) in kills:
            continue
        action = action_text(e, p.id, names)
        if action and (phase != "post_round" or e.kind in {"player_death", "player_hurt", "bomb_planted", "bomb_defused"}):
            text = action[0]
            after_ending = ending is not None and e.tick > end
            if after_ending and e.kind == "player_death" and e.actor == p.id:
                text = f"{p.name} is credited with eliminating {names.get(e.target, 'an unidentified player')} through {weapon(e.weapon)}."
            elif after_ending and e.kind == "player_hurt" and e.actor == p.id:
                text = f"{weapon(e.weapon)} credited to {p.name} deals {e.damage} health damage to {names.get(e.target, 'an unidentified player')}."
            if phase == "post_round" and after_ending:
                prefix += " and following their recorded life"
            add(f"{prefix}, at {(e.tick - r.live_tick) / match.tick_rate:.1f} seconds, {text}", e.tick, [e.id], action[1], phase)
    facts.sort(key=lambda f: (f["tick"], f["phase"] != "live", f["priority"] != 100))
    if detail != "full":
        optional = [f for f in facts if f["priority"] < 75]
        budget = 5 if detail == "compact" else 10
        keep = {f["id"] for f in sorted(optional, key=lambda f: -f["priority"])[:budget]}
        facts = [f for f in facts if f["priority"] >= 75 or f["id"] in keep]
    from .player_trace import player_trace
    trace = player_trace(match, r, p, start, end)
    active_events = [e for e in relevant if start <= e.tick <= end]
    return {"player_id": p.id, "player": p.name, "team": p.team,
            "start_tick": start, "end_tick": end, "status": status,
            "duration_seconds": round((end - start) / match.tick_rate, 1),
            "trace_facts": trace, "facts": facts, "text": facts_to_text(facts),
            "stats": {"kills": sum(e.kind == "player_death" and e.actor == p.id and enemy(e) for e in active_events),
                      "damage": sum(e.damage for e in active_events if e.kind == "player_hurt" and e.actor == p.id and enemy(e)),
                      "utility_throws": sum(e.kind == "weapon_fire" and e.weapon in UTILITY and e.actor == p.id for e in active_events)}}


def build_story(match: Match, player: str | None = None, team: str | None = None, detail="standard") -> dict:
    if detail not in {"compact", "standard", "full"}:
        raise ValueError("Detail must be compact, standard, or full")
    chosen = select(match, player, team)
    names = {p.id: p.name for p in match.players}
    geography, evidence = match_context(match)
    states = {r.number: reconstruct_round(match, r) for r in match.rounds}
    feedback = build_feedback(match, chosen, enemy, states)
    for r in match.rounds:
        evidence[f"r:{r.number}"] = {"kind": "round_metadata", "round": r.number,
                                   "live_tick": r.live_tick, "end_tick": r.end_tick,
                                   "winner": r.winner, "reason": r.reason}
        evidence[f'r:{r.number}']['time_limit_seconds'] = r.time_limit_seconds
        evidence[f"r:{r.number}"]["side_teams"] = r.side_teams
        for e in r.events:
            evidence[e.id] = {"round": r.number, "phase": "freeze" if r.live_tick is None or e.tick < r.live_tick
                             else "post_round" if r.end_tick is not None and e.tick > r.end_tick else "live",
                             **e.model_dump()}
        for s in [*r.samples, *r.movement_samples]:
            evidence[s.id] = {"round": r.number, "kind": "sample", **s.model_dump()}
    scenes = []
    for r in match.rounds:
        context_facts = round_context(match, r, chosen, geography)
        context = facts_to_text(context_facts)
        lives = [life for p in chosen if (life := _life(match, r, p, names, detail)) is not None]
        scenes.append({"round": r.number, "winner": r.winner, "context": context,
                       "state": states[r.number],
                       "context_facts": context_facts,
                       "context_evidence_ids": list(dict.fromkeys(i for f in context_facts for i in f["evidence_ids"])), "lives": lives})
        for life in lives:
            life['consequence_facts'] = consequence_facts(match, r, {life['player_id']}, scenes[-1]['state'])
            entry = next(e for e in feedback['rounds'] if e['round'] == r.number and e['subject_type'] == 'player' and e['subject_id'] == life['player_id'])
            from .insights import analyst_facts
            life['insight_facts'] = [f for f in analyst_facts(entry) if f['id'].startswith('insight:')]
            life['insight_candidates'] = entry['insight_candidates']
    # Count observed competitive actions, including explicitly labelled post-round action.
    # Exclude freeze time and match-end cleanup from player performance totals.
    counted = [e for r in match.rounds if r.live_tick is not None for e in r.events if e.tick >= r.live_tick]
    summary_facts = []
    def summary(text, ids):
        summary_facts.append({"id": f"summary:{len(summary_facts)}", "text": text, "evidence_ids": ids})
    winners = Counter(r.winner for r in match.rounds if r.winner)
    score = ", ".join(f"{match.teams[t]} {winners[t]}" for t in match.teams)
    summary(f"On {match.map_name}, the recorded round results total {score}.", [f"r:{r.number}" for r in match.rounds])
    if match.complete:
        summary(f'The recording is marked complete; its final recorded round is round {match.rounds[-1].number}.', ['m:context', f'r:{match.rounds[-1].number}'])
    summary_facts.extend(arc_facts(match))
    if geography["game_type"] == "bomb_objective":
        format_text = (" Sourced format: " + geography["format"] + ".") if match.broadcast_context else " The queue and match format are unconfirmed."
        summary("This recording contains bomb-objective play: planting creates a bomb to defend or defuse; eliminations and the round clock also shape the result." + format_text, [*geography["evidence_ids"], "rules:bomb", *(["m:broadcast"] if match.broadcast_context else [])])
    else:
        summary(f"Game type: {geography['game_type']}. The recording does not establish a standard match format.", ["m:context"])
    if geography["observed_places"]:
        summary("The map's observed place labels include " + ", ".join(geography["observed_places"]) + ". These identify recorded positions, not proven routes or control.", ["m:context"])
    if not match.complete:
        summary("The demo has no match-end marker; these totals describe the recorded portion.", [f"r:{match.rounds[-1].number}"])
    if "surrender" in match.rounds[-1].reason.lower():
        summary(f"The final recorded result is: {match.rounds[-1].reason}.", [f"r:{match.rounds[-1].number}"])
    stats = []
    for p in chosen:
        kills = [e for e in counted if e.kind == "player_death" and e.actor == p.id and enemy(e)]
        deaths = [e for e in counted if e.kind == "player_death" and e.target == p.id]
        assists = [e for e in counted if e.kind == "player_death" and e.assister == p.id and enemy(e)]
        damage = [e for e in counted if e.kind == "player_hurt" and e.actor == p.id and enemy(e)]
        plants = [e for e in counted if e.kind == "bomb_planted" and e.actor == p.id]
        defuses = [e for e in counted if e.kind == "bomb_defused" and e.actor == p.id]
        utility = [e for e in counted if e.kind == "weapon_fire" and e.weapon in UTILITY and e.actor == p.id]
        lives = [l for sc in scenes for l in sc["lives"] if l["player_id"] == p.id]
        headshots = sum(e.headshot for e in kills)
        data = {"player_id": p.id, "player": p.name, "kills": len(kills), "deaths": len(deaths),
                "assists": len(assists), "damage": sum(e.damage for e in damage),
                "headshots": headshots, "plants": len(plants), "defuses": len(defuses),
                "utility_throws": len(utility), "survived_live_rounds": sum(l["status"] == "survived" for l in lives)}
        stats.append(data)
        text = (f"{p.name}'s recorded match yields {amount(len(kills), 'enemy elimination')}, {amount(len(deaths), 'death')}, "
                f"{amount(len(assists), 'assist')}, and {data['damage']} health damage to opponents.")
        if headshots:
            text += f" {amount(headshots, 'elimination')} {'is a headshot' if headshots == 1 else 'are headshots'}."
        if plants or defuses:
            text += f" Their objective work includes {amount(len(plants), 'completed plant')} and {amount(len(defuses), 'completed defuse')}."
        summary(text, list(dict.fromkeys(e.id for e in [*kills, *deaths, *assists, *damage, *plants, *defuses])) or [f"r:{r.number}" for r in match.rounds])
        best = max(lives, key=lambda l: (l["stats"]["kills"], l["stats"]["damage"]), default=None)
        if best and best["stats"]["kills"]:
            best_scene = next(sc for sc in scenes if best in sc["lives"])
            refs = [e.id for e in counted if e.kind == "player_death" and e.actor == p.id and enemy(e)
                    and evidence[e.id]["round"] == best_scene["round"] and best["start_tick"] <= e.tick <= best["end_tick"]]
            summary(f"Their highest-elimination live passage comes in round {best_scene['round']}, with {amount(best['stats']['kills'], 'enemy elimination')}.", refs)
    selected_label = chosen[0].name if player is not None else match.teams[chosen[0].team] if team is not None else "All players"
    return {"title": f"{selected_label} — {match.map_name}", "source": match.source,
            "map": match.map_name, "mode": "cinematic_factual", "writer": "deterministic",
            "synthetic": match.synthetic, "complete": match.complete, "detail": detail,
            "match_context": geography, "feedback": feedback,
            "knowledge_context": tactical_reference(geography),
            "summary": facts_to_text(summary_facts), "summary_facts": summary_facts,
            "stats": stats, "rounds": scenes, "evidence": evidence, "warnings": match.warnings,
            "notes": ["Times are seconds from the recorded live start, at demo tick precision.",
                      "Round-result totals cover this recording and are not a verified final series score.",
                      "Damage is health removed, capped against prior health; warmup and match-end cleanup are excluded.",
                      "The prose describes observable actions; it does not infer intent, emotion, vision, or voice communication."]}


def markdown(report: dict, citations: bool = True, include_feedback: bool = False) -> str:
    def prose(facts, as_bullets=False):
        if as_bullets:
            return '\n'.join('- ' + f['text'].replace('\n', '\n  ') +
                (' [' + ', '.join(f['evidence_ids']) + ']' if citations else '') for f in facts)
        parts = []
        previous = None
        previous_paragraph = None
        for f in facts:
            phase = f.get("phase")
            new_block = (previous in {"live", "after_death", "post_round"} and phase in {"live", "after_death", "post_round"} and phase != previous) or f.get("paragraph") != previous_paragraph
            separator = "\n\n" if new_block else " "
            parts.append((separator if parts else "") + f["text"] + (" [" + ", ".join(f["evidence_ids"]) + "]" if citations else ""))
            previous = phase
            previous_paragraph = f.get("paragraph")
        return "".join(parts)
    lines = [f"# {report['title']}", "", "Synthetic test data." if report["synthetic"] else f"Source: {report['source']}", "",
             "## Match overview", "", prose(report.get("summary_narrative", report["summary_facts"]), bool(report.get('summary_narrative')))]
    if report.get('opening_narrative'):
        c = report['match_context']
        lines = [f"# {' vs '.join(c['teams'].values())}", '',
                 f"Counter-Strike 2 · {report['map']} · {c['game_type']} · {c.get('game_mode', 'unknown')}",
                 c['format'], '', '## The setting', '', prose(report['opening_narrative'], True)]
        for tid, team in c['teams'].items():
            lines += ['', f'### {team}', ', '.join(p['name'] for p in c['roster'] if p['team'] == tid)]
        lines += ['', f"Following {report['title'].split(' — ')[0]}"]
    for scene in report["rounds"]:
        lines += ["", f"## Round {scene['round']}"]
        if not scene.get("team_narrative"):
            lines += ["", prose(scene.get("context_narrative", scene["context_facts"]), bool(scene.get('context_narrative')))]
        for life in scene["lives"]:
            lines += ["", f"### {life['player']} · {life['status'].replace('_', ' ')}", "", prose(life.get("narrative", life["facts"]), bool(life.get('narrative')))]
        if scene.get("team_narrative"):
            lines += ["", prose(scene["team_narrative"], True)]
    if include_feedback:
        lines += ["", "## Performance review", "", report["feedback"]["method"], ""]
        for entry in report["feedback"]["rounds"]:
            lines += practice_markdown(entry)
            lines += [prose(entry['narrative'], True) if entry.get('narrative') else prose([entry["observation"], *entry.get('insight_observations', [])]), ""]
            if not entry.get('narrative'):
                lines += [entry["review_prompt"]["label"] + ": " + entry["review_prompt"]["text"], ""]
        lines += ["", "## Overall performance review", ""]
        for entry in report["feedback"]["overall"]:
            lines += practice_markdown(entry)
            if not entry.get('player_summary'):
                lines += [prose(entry['narrative'], True) if entry.get('narrative') else prose([entry["observation"], *entry.get('insight_observations', [])]), ""]
            if entry.get('movement_analysis'):
                movement = entry['movement_analysis']
                lines += ['', '### Movement at shot: ' + entry['subject'], '', movement['text'],
                          'Playback: ' + movement['playback_status'].replace('_', ' ')]
                for pattern in movement['summary']['patterns']:
                    lines += [pattern['practice'], pattern['target']]
                lines += [f"[Weapon data]({movement['profile']['source']}) · [Reference criterion]({movement['profile']['criterion_source']})"]
            if not entry.get('narrative'):
                lines += [entry['review_prompt']['label'] + ': ' + entry['review_prompt']['text'], '']
    if report.get('conclusion_narrative'):
        lines += ['', '## Conclusion', '', prose(report['conclusion_narrative'], True)]
    if include_feedback:
        from .player_summary import summary_markdown
        lines += [summary_markdown([e.get('player_summary') for e in report['feedback']['overall']], citations)]
    lines += ["", "## Reading the narrative", "", *[f"- {note}" for note in report["notes"]],
              *[f"- {warning}" for warning in report["warnings"]], ""]
    return "\n".join(lines)


def practice_markdown(entry):
    lines=[]
    for p in entry.get('utility_analysis', {}).get('priorities', []):
        lines += [f"Utility timing · Round {p['round']} · {t['seconds']}s into live play · {t['weapon']} released (tick {t['tick']})" for t in p.get('timing', [])]
        if p.get('assessment'):
            lines += [p['assessment']['label'] + ': ' + p['assessment']['text']]
        lines += ['', '#### Utility · '+p['title']+f" · Round {p['round']}",
                  'What you did: '+p['observation'], 'What to try instead: '+p['alternative'],
                  'Why: '+p['benefit'], 'Practice: '+p['practice'], 'Check: '+p['check'],
                  *[x['text']+' '+x['source_url'] for x in p['pro_examples']], p['pro_status'], p['pro_scope']]
    if entry.get('visual_analysis'):
        v=entry['visual_analysis']
        lines += ['', '### Visual review: '+entry['subject']+(f" · Round {entry['round']}" if entry['round'] else ''),
                  f"{v['assessed_windows']}/{v['reviewed_windows']} rendered combat windows have assessable weapon-ready placement."]
        lines += [f"Round {w['round']}: {f['text']}" for w in v['windows'] for f in w['findings']]
    for d in entry.get('mechanics_analysis',{}).get('practice_plan',[]):
        lines += ['', '#### '+d['title'],d['reason'],d['steps'],d['target']]
    return lines
