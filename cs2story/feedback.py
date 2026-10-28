"""Descriptive performance feedback, separated from coaching hypotheses."""
from collections import Counter

from .models import Match
from .analysis import situation_facts
from .round_state import reconstruct_round, consequence_facts
from .insights import round_insights, select_candidates, local_insights, METHOD
from .movement import round_movement, movement_feedback
from .mechanics import round_encounters, mechanics_feedback
from .utility import round_utility
from .utility_decisions import utility_feedback


def build_feedback(match: Match, chosen, enemy, states=None) -> dict:
    states = states or {r.number: reconstruct_round(match, r) for r in match.rounds}
    groups = [("player", p.id, p.name, {p.id}) for p in chosen]
    groups += [("team", t, match.teams[t], {p.id for p in match.players if p.team == t})
               for t in dict.fromkeys(p.team for p in chosen)]
    rounds, overall = [], []
    for kind, gid, label, members in groups:
        totals = {phase: Counter() for phase in ("live", "after_death", "post_round")}
        refs = []
        utility_sequences = []
        for r in match.rounds:
            if r.live_tick is None:
                continue
            metrics = {phase: Counter() for phase in totals}
            ids = []
            deaths = {}
            for e in sorted(r.events, key=lambda e: (e.tick, e.id)):
                if e.tick < r.live_tick:
                    continue
                contributions = []
                if e.actor in members:
                    if e.kind == "player_death" and enemy(e): contributions.append((e.actor, "kills", 1))
                    if e.kind == "player_hurt" and enemy(e): contributions.append((e.actor, "damage", e.damage))
                    if e.kind == "bomb_planted": contributions.append((e.actor, "plants", 1))
                    if e.kind == "bomb_defused": contributions.append((e.actor, "defuses", 1))
                if e.target in members and e.kind == "player_death": contributions.append((e.target, "deaths", 1))
                if e.assister in members and e.kind == "player_death" and enemy(e): contributions.append((e.assister, "assists", 1))
                for pid, metric, value in contributions:
                    phase = "post_round" if r.end_tick is not None and e.tick > r.end_tick else (
                        "after_death" if pid in deaths and e.tick > deaths[pid] else "live")
                    metrics[phase][metric] += value
                if contributions:
                    ids.append(e.id)
                if e.kind == "player_death": deaths.setdefault(e.target, e.tick)
            for phase in totals: totals[phase].update(metrics[phase])
            refs += [f"r:{r.number}", *ids]
            entry = _entry(kind, gid, label, metrics, [f"r:{r.number}", *ids], r.number, r.end_tick is None)
            entry["analysis_facts"] = situation_facts(match, r, members, enemy)
            entry['analysis_facts'] += consequence_facts(match, r, members, states[r.number])
            insights = round_insights(match, r, members, kind + ':' + gid, states[r.number], entry['analysis_facts'], entry['metrics'])
            entry['analysis_facts'] += insights['facts']
            entry['all_insight_candidates'] = insights['candidates']
            entry['insight_candidates'] = select_candidates(insights['candidates'], limit=3, per_round=3)
            entry['insight_observations'] = local_insights(entry)
            if kind == 'player':
                entry['movement_analysis'] = movement_feedback(round_movement(match, r, gid), f'{r.number}:{gid}')
                entry['analysis_facts'] += entry['movement_analysis']['facts']
                entry['mechanics_analysis'] = mechanics_feedback(round_encounters(match, r, gid), entry['movement_analysis'], f'{r.number}:{gid}')
                entry['analysis_facts'] += entry['mechanics_analysis']['facts']
                sequences, _ = round_utility(match, r, gid)
                utility_sequences.extend(sequences)
                entry['utility_analysis'] = utility_feedback(sequences, f'{r.number}:{gid}', limit=None)
                entry['analysis_facts'] += entry['utility_analysis']['facts']
            rounds.append(entry)
        entry = _entry(kind, gid, label, totals, refs or ["m:context"], None, not match.complete)
        entry["analysis_facts"] = [f for row in rounds if row['subject_type'] == kind and row['subject_id'] == gid for f in row['analysis_facts']]
        entry['all_insight_candidates'] = [c for row in rounds if row['subject_type'] == kind and row['subject_id'] == gid for c in row['all_insight_candidates']]
        entry['insight_candidates'] = select_candidates(entry['all_insight_candidates'])
        entry['insight_observations'] = local_insights(entry)
        if kind == 'player':
            shots = [shot for row in rounds if row['subject_type'] == kind and row['subject_id'] == gid
                     for shot in row['movement_analysis']['shots']]
            entry['movement_analysis'] = movement_feedback(shots, f'overall:{gid}')
            entry['analysis_facts'] = [f for f in entry['analysis_facts'] if not f['id'].startswith('movement:')]
            entry['analysis_facts'] += entry['movement_analysis']['facts']
            encounters = [e for row in rounds if row['subject_type'] == kind and row['subject_id'] == gid
                          for e in row['mechanics_analysis']['encounters']]
            entry['mechanics_analysis'] = mechanics_feedback(encounters, entry['movement_analysis'], f'overall:{gid}')
            entry['analysis_facts'] = [f for f in entry['analysis_facts'] if not f['id'].startswith(('mechanics:', 'practice:'))]
            entry['analysis_facts'] += entry['mechanics_analysis']['facts']
            entry['utility_analysis'] = utility_feedback(utility_sequences, f'overall:{gid}')
            entry['analysis_facts'] = [f for f in entry['analysis_facts'] if not f['id'].startswith('utility-coach:')]
            entry['analysis_facts'] += entry['utility_analysis']['facts']
        overall.append(entry)
    return {"rounds": rounds, "overall": overall, 'insight_method': METHOD,
            "method": "Observed enemy eliminations, deaths, assists, capped enemy health damage and completed objectives. Live, after-death and post-round contributions are separate. No tactical rating is assigned."}


def _entry(kind, gid, label, metrics, ids, round_number, partial):
    fields = ("kills", "deaths", "assists", "damage", "plants", "defuses")
    metrics = {phase: {key: counts[key] for key in fields} for phase, counts in metrics.items()}
    live = metrics["live"]
    scope = f"round {round_number}" if round_number is not None else "the recorded match"
    text = (f"{label} in {scope}: {live['kills']} live enemy eliminations, {live['deaths']} live deaths, "
            f"{live['assists']} live assists and {live['damage']} live enemy health damage; "
            f"{live['plants']} completed plants and {live['defuses']} completed defuses during live play.")
    for phase, heading in [("after_death", "After-death credit"), ("post_round", "Post-round action")]:
        m = metrics[phase]
        if any(m.values()):
            text += f" {heading}: " + ", ".join(f"{m[k]} {k}" for k in fields if m[k]) + "."
    if partial: text += " Coverage is partial; missing events cannot be assessed."
    # Review questions are suggestions, never conclusions about the player's decisions.
    prompt = ("Review the completed objective against playback: what support was available around the bomb?"
              if live["plants"] or live["defuses"] else
              "Review the recorded engagements against playback: were teammate support and alternative positions available?")
    return {"subject_type": kind, "subject_id": gid, "subject": label, "round": round_number,
            "metrics": metrics, "observation": {"text": text, "evidence_ids": list(dict.fromkeys(ids))},
            "review_prompt": {"label": "Coaching question — requires playback", "text": prompt}}
