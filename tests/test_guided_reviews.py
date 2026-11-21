from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from cs2story.review_service import ReviewService
from cs2story.review_coaching import coaching
from cs2story import server


def wait(service, rid):
    deadline = monotonic()+10
    while monotonic() < deadline:
        result = service.get(rid)
        if result['status'] not in {'queued', 'running'}:
            return result
        sleep(.01)
    raise AssertionError('Review did not finish')


@pytest.fixture
def services(tmp_path, match):
    made = []
    def create(runners=None, path=None):
        service = ReviewService(path or tmp_path/'reviews.db', lambda mid: match if mid == 'match' else None,
                                lambda mid, m: {'match_id': mid, 'map': m.map_name}, runners)
        made.append(service)
        return service
    yield create
    for service in made:
        service.close()
        service.pool.shutdown(wait=True)


def runners(calls, fail=None):
    def run(name):
        def work(match, player, model):
            calls[name] += 1
            if name == fail and calls[name] == 1:
                raise ValueError('private-local-path-and-diagnostic')
            if name == 'coaching':
                return {**coaching(match, player), 'metrics': {'deaths': 2, 'inventory_assessable': 1, 'held_before_death': 1}}
            return {'ok': True}
        return work
    return {name: run(name) for name in ('coaching', 'moments', 'summary')}


def test_overview_is_ready_while_coaching_runs_and_requests_deduplicate(services):
    entered, release = Event(), Event()
    calls = Counter()
    work = runners(calls)
    def slow(*args):
        entered.set()
        assert release.wait(5)
        return {'cards': [], 'metrics': {}}
    work['coaching'] = slow
    service = services(work)
    try:
        first = service.start('match', '1')
        assert first['results']['overview']['players']
        assert entered.wait(2)
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: service.start('match', '1'), range(4)))
        assert {r['id'] for r in results} == {first['id']}
        # Opt in while an earlier stage is still in flight; no lost update.
        service.start('match', '1', written=True)
    finally:
        release.set()
    result = wait(service, first['id'])
    assert result['stages']['summary']['status'] == 'complete'
    assert calls['summary'] == calls['moments'] == 1


def test_retry_only_failed_step_and_completed_results_survive(services):
    calls = Counter()
    service = services(runners(calls, fail='moments'))
    rid = service.start('match', '1', written=True)['id']
    first = wait(service, rid)
    assert first['status'] == 'partial'
    assert first['stages']['moments']['status'] == 'failed'
    assert 'private-local-path' not in str(first)
    assert first['results']['summary']['ok']
    service.retry(rid, 'moments')
    final = wait(service, rid)
    assert final['status'] == 'complete'
    assert calls == {'coaching': 1, 'moments': 2, 'summary': 1}
    service.retry(rid)
    wait(service, rid)
    assert calls['summary'] == 1


def test_restart_exposes_interruption_and_keeps_checkpoints(services, tmp_path):
    calls = Counter()
    old = services(runners(calls))
    rid = old.start('match', '1')['id']
    review = wait(old, rid)
    old.close()
    old.pool.shutdown(wait=True)
    review['status'] = 'running'
    review['stages']['moments']['status'] = 'running'
    review['results'].pop('moments')
    old.store.save(review)
    restarted = services(runners(calls))
    assert restarted.get(rid)['status'] == 'interrupted'
    assert restarted.get(rid)['stages']['coaching']['status'] == 'complete'
    restarted.retry(rid)
    assert wait(restarted, rid)['status'] == 'complete'
    assert calls['coaching'] == 1 and calls['moments'] == 2


def test_feedback_goal_and_practice_are_bound_to_evidence(services):
    service = services(runners(Counter()))
    rid = service.start('match', '1')['id']
    review = wait(service, rid)
    card = review['results']['coaching']['cards'][0]
    goal = service.set_goal(rid, card['id'])
    for _ in range(2):
        service.log_practice('1', 'same-request', '20 reps', rid, card['id'])
    assert len(service.get(rid)['goal']['sessions']) == 1
    # Selecting the same goal again must not erase recorded sessions.
    assert len(service.set_goal(rid, card['id'])['sessions']) == 1
    with pytest.raises(ValueError, match='changed'):
        service.log_practice('1', 'new-request', '', 'another-review', card['id'])
    with pytest.raises(ValueError, match='advice'):
        service.flag(rid, 'made-up-card', 'missing_context', '')
    service.flag(rid, card['id'], 'missing_context', 'I was trading a teammate')
    assert service.get(rid)['goal']['disputed']
    with pytest.raises(ValueError, match='flagged'):
        service.set_goal(rid, card['id'])
    with pytest.raises(ValueError, match='flagged'):
        service.log_practice('1', 'new-request', '', rid, card['id'])
    restored = service.flag(rid, card['id'], 'resolved', '')
    assert not restored['feedback'] and not restored['goal']['disputed']
    assert len(service.log_practice('1', 'new-request', '', rid, card['id'])['sessions']) == 2


def test_filename_change_does_not_count_as_a_new_match(services, match):
    service = services(runners(Counter()))
    first = wait(service, service.start('match', '1')['id'])
    match.source = 'renamed.dem'
    second = service.start('match', '1')
    assert first['id'] == second['id']
    assert not second['comparison']['available']
    match.rounds[0].events[0].data['distinct_recording'] = True
    third = wait(service, service.start('match', '1')['id'])
    assert third['id'] != first['id']
    assert third['comparison']['available']
    match.map_name = 'de_nuke'
    fourth = wait(service, service.start('match', '1')['id'])
    assert not fourth['comparison']['available']


def test_coaching_has_real_evidence_and_no_empty_match_diagnosis(match):
    ids = {x.id for r in match.rounds for x in [*r.events, *r.samples, *r.movement_samples]}
    result = coaching(match, '1')
    assert result['cards']
    assert len(result['cards']) <= 3
    for card in result['cards']:
        assert card['evidence'] or card['frames']
        assert all(e['id'] in ids for e in card['evidence'])
        assert card['drill']['goal']
    match.rounds = []
    assert not coaching(match, '1')['cards']


def test_guided_endpoints_and_input_validation(match, monkeypatch, tmp_path):
    monkeypatch.setattr(server, 'REVIEW_STORE', tmp_path/'api.db')
    monkeypatch.setattr(server, 'MATCH_STORE', tmp_path/'matches')
    with TestClient(server.app) as client:
        mid = server.remember(match)['match_id']
        service = server.app.state.review_service
        service.runners = runners(Counter())
        response = client.post('/api/reviews', json={'match_id': mid, 'player': '1'})
        assert response.status_code == 200
        rid = response.json()['id']
        review = wait(service, rid)
        assert client.get('/api/reviews').json()['reviews'][0]['id'] == rid
        assert client.get('/api/reviews/'+rid).status_code == 200
        assert client.post('/api/reviews', json={'match_id': mid, 'player': 'missing'}).status_code == 400
        assert client.get('/api/reviews/missing').status_code == 404
        assert client.post('/api/reviews/'+rid+'/feedback', json={'card_id': 'x', 'reason': 'wrong_observation', 'note': 'x'*1501}).status_code == 422
        assert client.post('/api/reviews/'+rid+'/retry', json={'stage': 'invented'}).status_code == 400


def test_compact_history_preserves_comparison_without_heavy_reports(services):
    service = services(runners(Counter()))
    review = wait(service, service.start('match', '1', written=True)['id'])
    compact = service.store.history('1', compact=True)[0]
    assert compact['id'] == review['id']
    assert compact['results']['coaching']['metrics'] == review['results']['coaching']['metrics']
    assert 'cards' not in compact['results']['coaching']
    assert 'moments' not in compact['results'] and 'summary' not in compact['results']
    assert 'match' not in compact
    assert service.get(review['id'])['results']['coaching']['cards']
