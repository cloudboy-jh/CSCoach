"""Low-cost recorded match totals; never invokes narrative generation."""
from collections import Counter
from .story import enemy


def summarize(match):
    rounds = [r for r in match.rounds if r.live_tick is not None]
    events = [e for r in rounds for e in r.events if e.tick >= r.live_tick]
    score = Counter(r.winner for r in rounds if r.winner)
    players = []
    for player in match.players:
        kills = [e for e in events if e.kind == 'player_death' and e.actor == player.id and enemy(e)]
        damage = sum(e.damage for e in events if e.kind == 'player_hurt' and e.actor == player.id and enemy(e))
        players.append({
            'id': player.id, 'name': player.name, 'team': player.team,
            'kills': len(kills),
            'deaths': sum(e.kind == 'player_death' and e.target == player.id for e in events),
            'assists': sum(e.kind == 'player_death' and e.assister == player.id and enemy(e) for e in events),
            'adr': round(damage / len(rounds), 1) if rounds else None,
            'headshot_percent': round(100 * sum(e.headshot for e in kills) / len(kills), 1) if kills else None,
        })
    return {'players': players, 'score': {team: score[team] for team in match.teams},
            'complete': match.complete, 'live_rounds': len(rounds),
            'scope': 'Recorded live rounds, including post-round events. ADR uses recorded live rounds; HS% uses enemy kills. Missing match-end markers indicate a partial recording.'}
