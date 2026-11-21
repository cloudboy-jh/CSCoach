from fastapi.testclient import TestClient
from cs2story import server
from cs2story.match_stats import summarize


def test_stats_link_survives_restart(match, monkeypatch, tmp_path):
    monkeypatch.setattr(server, 'MATCH_STORE', tmp_path)
    with TestClient(server.app) as client:
        mid = server.remember(match)['match_id']
    with TestClient(server.app) as client:
        response = client.get(f'/api/matches/{mid}/stats')
        assert response.status_code == 200
        data = response.json()
        assert data['match']['match_id'] == mid
        assert len(data['players']) == len(match.players)
        assert client.get(f'/matches/{mid}').status_code == 200
        assert client.get('/api/matches/' + 'f'*32 + '/stats').status_code == 404
        assert client.get('/matches/invalid').status_code == 404
        assert len(list(tmp_path.glob('*.json'))) == 1


def test_empty_rounds_have_no_invented_rates(match):
    match.rounds = []
    result = summarize(match)
    assert result['live_rounds'] == 0
    assert all(p['adr'] is None and p['headshot_percent'] is None for p in result['players'])


def test_stats_ignore_friendly_and_pre_live_events(match):
    from cs2story.models import Event
    r = match.rounds[0]
    r.live_tick = r.start_tick + 10
    r.events = [
        Event(id='warmup', tick=r.start_tick, kind='player_death', actor='1', target='2', actor_side=2, target_side=3),
        Event(id='enemy', tick=r.live_tick, kind='player_death', actor='1', target='2', actor_side=2, target_side=3, headshot=True),
        Event(id='friendly', tick=r.live_tick, kind='player_death', actor='1', target='2', actor_side=2, target_side=2),
        Event(id='damage', tick=r.live_tick, kind='player_hurt', actor='1', target='2', actor_side=2, target_side=3, damage=80),
    ]
    match.rounds = [r]
    player = next(p for p in summarize(match)['players'] if p['id'] == '1')
    assert (player['kills'], player['adr'], player['headshot_percent']) == (1, 80.0, 100.0)
