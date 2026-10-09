"""Recording-derived geography and objective context; no inferred routes or format."""
from collections import Counter

from .models import Match, Round
from .analysis import progression, score_text


def match_context(match: Match) -> tuple[dict, dict]:
    bomb = [e for r in match.rounds for e in r.events if e.kind in {
        "bomb_planted", "bomb_defused", "bomb_exploded", "bomb_beginplant", "bomb_begindefuse"
    } and r.live_tick is not None and r.live_tick <= e.tick <= (r.end_tick or r.observed_until)]
    mode = match.game_type or ("bomb_objective" if bomb else "unknown")
    places = Counter(s.place for r in match.rounds for s in r.samples
                     if s.alive and s.place and r.live_tick is not None
                     and r.live_tick <= s.tick <= (r.end_tick or r.observed_until))
    context = {"map": match.map_name, "game_type": mode,
               "teams": dict(match.teams),
               "roster": [p.model_dump() for p in match.players],
               "game_mode": match.game_mode or match.broadcast_context.get('game_mode', 'unknown'),
               "game_type_basis": "provided metadata" if match.game_type else "observed bomb events" if bomb else "unavailable",
               "observed_places": sorted(places),
               "format": "unknown; round limit, competitive queue and overtime rules are not inferred"}
    context["progression"] = progression(match)
    context['complete'] = match.complete
    context['recorded_rounds'] = [r.number for r in match.rounds]
    if match.broadcast_context:
        context["broadcast"] = match.broadcast_context
        context["format"] = match.broadcast_context["format"]
    context["extraction"] = match.extraction
    evidence = {"m:context": {"kind": "match_metadata", **context},
                "rules:bomb": {"kind": "game_rule", "scope": "standard bomb objective",
                               "text": "Terrorists can plant the bomb; Counter-Terrorists can defuse a planted bomb. Eliminations and the round clock also affect the result."}}
    context["evidence_ids"] = ["m:context", *[e.id for e in bomb]]
    if match.broadcast_context:
        evidence["m:broadcast"] = {"kind": "external_context", **match.broadcast_context}
    return context, evidence


def round_context(match: Match, r: Round, chosen, geography: dict) -> list[dict]:
    facts = []
    def add(text, ids, tick=None, phase="context"):
        facts.append({"id": f"context:{r.number}:{len(facts)}", "text": text,
                      "evidence_ids": ids, "tick": tick, "phase": phase})
    if r.live_tick is not None:
        sides = []
        for side, label in [("2", "Terrorist"), ("3", "Counter-Terrorist")]:
            if side in r.side_teams:
                sides.append(f"{match.teams[r.side_teams[side]]} on the {label} side")
        if sides:
            add(f"Round {r.number} opens on {match.map_name}: " + "; ".join(sides) + ".", ["m:context", f"r:{r.number}"], r.live_tick)
        row = next(x for x in geography["progression"] if x["round"] == r.number)
        add("The recorded score before this round is " + score_text(match, row["score_before"]) + ".", row["evidence_ids"], r.live_tick)
        index = match.rounds.index(r)
        if index and r.side_teams != match.rounds[index-1].side_teams:
            add('This is the first recorded round after the sides change.', [f'r:{match.rounds[index-1].number}', f'r:{r.number}'], r.live_tick)
        openings = []
        for p in chosen:
            samples = [s for s in r.samples if s.player == p.id and s.alive and s.place
                       and r.live_tick <= s.tick <= (r.end_tick or r.observed_until)]
            if samples:
                openings.append(min(samples, key=lambda s: s.tick))
        if openings:
            names = {p.id: p.name for p in chosen}
            labels = [f'{names[s.player]} at {s.place}' for s in openings]
            add("First recorded live positions: " + "; ".join(labels) +
                ". These samples do not establish map control.", [s.id for s in openings], max(s.tick for s in openings))
        for e in sorted(r.events, key=lambda e: (e.tick, e.id)):
            if not r.live_tick <= e.tick <= (r.end_tick or r.observed_until):
                continue
            if e.kind not in {"bomb_planted", "bomb_defused", "bomb_exploded"}:
                continue
            loc = f" at {e.place}" if e.place and e.kind != "bomb_exploded" else ""
            action = {"bomb_planted": f"The bomb is planted{loc}; the objective now centers on the planted bomb",
                      "bomb_defused": f"The bomb is defused{loc}; the planted threat is removed",
                      "bomb_exploded": "The bomb explodes; the planted objective is completed"}[e.kind]
            add(f"At {(e.tick-r.live_tick)/match.tick_rate:.1f} seconds, {action}.", [e.id, "rules:bomb"], e.tick, "live")
    else:
        add("No live start is recorded.", [f"r:{r.number}"])
    winner = match.teams.get(r.winner, "Unknown roster") if r.winner else None
    add((f"{winner} takes the recorded round. " if winner else "") + r.reason + ".", [f"r:{r.number}"], r.end_tick)
    return facts
