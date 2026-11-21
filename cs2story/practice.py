"""Evidence-backed review prompts and drills; never infer intent from a death."""
from .story import select
from .utility import family, LABELS


DRILLS = [
    {'title': 'Clear angles in an order', 'steps': 'Choose one route on the same map. List common ground-level, elevated and off-angle positions. Walk it from cover and expose one position at a time. Repeat 10 times, then vary the target position with a partner.', 'goal': 'Record which angles were exposed together. Change your route or clearing order before changing sensitivity.'},
    {'title': 'Aim after movement', 'steps': 'In a practice server, alternate 20 left and right peeks. Stop, make one deliberate adjustment, then fire a single shot. Record first-shot hits; repeat at the same distance.', 'goal': 'Compare your own first-shot hit rate across sessions. Speed up only when accuracy stays consistent.'},
    {'title': 'Test a useful lineup', 'steps': 'Choose a specific purpose: block a sightline, flash a teammate into contact, or clear a position. Repeat the throw 10 times from the same setup. Check landing, timing, gaps and teammate exposure from both sides.', 'goal': 'A repeatable landing alone is not enough. Confirm that teammates can use its timing and that the thrower can rejoin the play.'},
    {'title': 'Read the next decision', 'steps': 'Choose five rounds. In each one, pause just before contact. Write down known enemy information, unknown areas, remaining time and a safe next action. Resume and compare. Do not use spectator-only information to judge the decision.', 'goal': 'Keep one decision that was reasonable with the information available, even if the duel was lost.'},
    {'title': 'Buy as a team', 'steps': 'Before buying, agree whether the team is saving, forcing or buying together. Check teammates’ weapons, armor, utility and CT defuse coverage. Plan the following round before spending the last money.', 'goal': 'Review three buy phases. A low balance alone is not a bad buy; judge the team plan, equipment carried forward and available information.'},
    {'title': 'T-side pistol preparation', 'steps': 'Agree an entry route, a trading partner and a bomb carrier. Assign any purchased utility a purpose and timing. Rehearse entry spacing and the post-plant positions twice.', 'goal': 'Review whether players could trade and reach the objective together. Avoid treating one fixed rush as the correct strategy on every map.'},
    {'title': 'CT-side pistol preparation', 'steps': 'Agree initial coverage, who gathers information, when to fall back, and who covers defusing if a kit is bought. Rehearse a paired retake and avoid feeding separate duels.', 'goal': 'Review rotation information and teammate support, not just whether the site was lost.'},
]


def practice_report(match, player):
    p = select(match, player=player)[0]
    observations = []
    for r in match.rounds:
        if r.live_tick is None:
            continue
        for death in r.events:
            if death.kind != 'player_death' or death.target != p.id or not r.live_tick <= death.tick <= (r.end_tick or r.observed_until):
                continue
            samples = [s for s in [*r.samples, *r.movement_samples] if s.player == p.id
                       and s.alive and s.inventory is not None and r.live_tick <= s.tick <= death.tick
                       and death.tick - s.tick <= match.tick_rate * .5]
            if not samples:
                continue
            sample = max(samples, key=lambda s: s.tick)
            # A release after this snapshot makes the remaining inventory uncertain.
            if any(e.actor == p.id and e.kind == 'grenade_thrown' and sample.tick <= e.tick <= death.tick for e in r.events):
                continue
            held = sorted({family(w) for w in sample.inventory} - {None})
            if not held:
                continue
            options = {
                'flash': 'flash for a teammate’s peek, with the pop timed before contact and teammates turned away',
                'smoke': 'smoke a second sightline before crossing or taking the first duel; check for gaps and nearby pushes',
                'fire': 'use fire to test a suspected position before exposing yourself; account for spread and an escape route',
                'he': 'use an HE only with a supported enemy location and a safe release, rather than throwing blindly',
            }
            observations.append({'round': r.number, 'evidence_ids': [sample.id, death.id],
                'text': f"{', '.join(LABELS[k] for k in held)} recorded {round((death.tick-sample.tick)/match.tick_rate, 2)} seconds before death" + (f" near {sample.place}." if sample.place else '.'),
                'next_step': 'Review the last safe moment before contact. Options to test: ' + '; '.join(options[k] for k in held) + '. Check teammate exposure and time to equip. Saving utility can be reasonable; this snapshot does not prove a safe throw existed.'})
    return {'player': p.name, 'observations': observations,
            'coverage': 'Only live inventory snapshots within half a second before death, with no intervening recorded throw. Missing evidence is not an empty inventory.',
            'drills': DRILLS, 'scope': 'Practice suggestions, not additional match diagnoses. Exact lineups require a verified map, position and current execution.'}
