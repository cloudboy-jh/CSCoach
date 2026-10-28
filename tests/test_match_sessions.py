from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from cs2story import server


def test_utility_survives_restart_and_memory_eviction(match, monkeypatch, tmp_path):
    monkeypatch.setattr(server, 'MATCH_STORE', tmp_path)
    with TestClient(server.app) as client:
        saved = server.remember(match)
        for _ in range(3):
            server.remember(match)
        assert saved['match_id'] not in server.app.state.matches
        assert client.post('/api/utility', json={'match_id': saved['match_id'], 'player': '1'}).status_code == 200
    with TestClient(server.app) as client:
        response = client.post('/api/utility', json={'match_id': saved['match_id'], 'player': '1'})
        assert response.status_code == 200
        assert response.json()['player']['id'] == '1'
        assert client.post('/api/utility', json={'match_id': '../outside', 'player': '1'}).status_code == 404


def test_old_session_restores_only_its_retained_demo(match, monkeypatch, tmp_path):
    monkeypatch.setattr(server, 'MATCH_STORE', tmp_path / 'sessions')
    monkeypatch.setattr(server, 'DEMO_STORE', tmp_path)
    digest = 'a' * 64
    (tmp_path / (digest + '.dem')).write_bytes(b'fixture')
    match.extraction['demo_sha256'] = digest
    seen = []
    def parse(path):
        seen.append(path)
        return match
    monkeypatch.setattr(server, 'parse_worker', parse)
    with TestClient(server.app) as client, ThreadPoolExecutor() as pool:
        original = server.app.state.pool
        server.app.state.pool = pool
        try:
            body = {'match_id': 'expired', 'demo_sha256': digest, 'source': 'yesterday.dem'}
            response = client.post('/api/matches/restore', json=body)
            assert response.status_code == 200
            saved = response.json()
            assert saved['source'] == 'yesterday.dem' and saved['demo_sha256'] == digest
            assert client.post('/api/utility', json={'match_id': saved['match_id'], 'player': '1'}).status_code == 200
            assert seen == [str(tmp_path / (digest + '.dem'))]
            for invalid in [None, '../demo', 'b' * 64]:
                assert client.post('/api/matches/restore', json={**body, 'demo_sha256': invalid}).status_code == 404
            match.extraction['demo_sha256'] = 'b' * 64
            assert client.post('/api/matches/restore', json=body).status_code == 409
        finally:
            server.app.state.pool = original
