import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from cs2story import utility_examples as examples
from cs2story.moments import key_moments
from cs2story.server import app, remember


def comparison(kind='flash'):
    return {'throw_id': 'throw1', 'round': 1, 'family': kind, 'label': kind.title(),
            'origin': 'Outside', 'photos': [], 'coaching': 'Review the recorded sequence.',
            'recommendation': {'status': 'adjust', 'observation': 'Friendly exposure recorded.',
                               'alternative': 'Call the pop and turn away.', 'evidence_ids': ['throw1']}}


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(examples, 'STORE', tmp_path)
    return tmp_path


def test_selected_moment_images_exist_before_response_and_reuse_cache(match, store):
    args = dict(review={'windows': []}, utility={'visual_comparisons': [comparison()]})
    result = key_moments(match, match.players[0].id, **args)
    moment = next(m for m in result['moments'] if m['kind'] == 'utility')
    assert moment['frames'] == [] and moment['capture']['kind'] == 'utility'
    pair = moment['examples']
    assert pair['status'] == 'ready'
    assert pair['evidence_ids'] == ['throw1']
    assert 'Friendly exposure' in pair['observation']
    files = list(store.glob('*/*.svg'))
    assert len(files) == 2
    mtimes = {str(p): p.stat().st_mtime_ns for p in files}
    key_moments(match, match.players[0].id, **args)
    assert mtimes == {str(p): p.stat().st_mtime_ns for p in files}
    for path in files:
        ET.fromstring(path.read_text(encoding='utf-8'))
        assert match.map_name in path.read_text(encoding='utf-8')


@pytest.mark.parametrize('family', ['smoke', 'flash', 'he', 'fire'])
def test_diagrams_are_distinct_escaped_and_scoped_to_player_match_and_advice(store, family):
    moment = {'id': 'm1', 'round': 2, 'text': 'Advice', 'recommendation': {'alternative': 'One'}}
    item = {**comparison(family), 'origin': '<script>alert("x")</script>'}
    pair = examples.prepare_examples('a'*64, 'p1', 'de_nuke', moment, item)
    files = list(store.glob('*/*.svg'))
    assert len(files) == 2 and files[0].read_bytes() != files[1].read_bytes()
    for file in files:
        svg = ET.fromstring(file.read_text(encoding='utf-8'))
        assert not svg.findall('.//{http://www.w3.org/2000/svg}script')
    other_player = examples.prepare_examples('a'*64, 'p2', 'de_nuke', moment, item)
    other_match = examples.prepare_examples('b'*64, 'p1', 'de_nuke', moment, item)
    moment['recommendation']['alternative'] = 'Two'
    other_advice = examples.prepare_examples('a'*64, 'p1', 'de_nuke', moment, item)
    assert len({p['images'][0]['url'] for p in (pair, other_player, other_match, other_advice)}) == 4


def test_api_returns_ready_images_without_capture_and_rejects_invalid_paths(match, store, monkeypatch):
    from cs2story import utility, utility_replay
    monkeypatch.setattr(utility, 'utility_report', lambda *a: {'visual_comparisons': [comparison()]})
    monkeypatch.setattr(utility_replay, 'capture_throw', lambda *a, **k: pytest.fail('No game launch needed'))
    with TestClient(app) as client:
        mid = remember(match)['match_id']
        response = client.post('/api/moments', json={'match_id': mid, 'player': match.players[0].id})
        assert response.status_code == 200
        pair = next(m['examples'] for m in response.json()['moments'] if m['kind'] == 'utility')
        for image in pair['images']:
            result = client.get(image['url'])
            assert result.status_code == 200 and 'image/svg+xml' in result.headers['content-type']
            assert result.headers['x-content-type-options'] == 'nosniff'
        for url in ['/api/utility/examples/not-a-key/good.svg', '/api/utility/examples/'+'a'*64+'/other.svg',
                    '/api/utility/examples/'+'a'*64+'/good.svg']:
            assert client.get(url).status_code == 404


def test_held_utility_gets_examples_without_a_fake_throw(match, store):
    card = {'family': 'smoke', 'label': 'Smoke', 'held_before_contact': True, 'throw_ids': [],
            'coaching': {'comparison': 'Smoke held before contact.', 'alternative': 'Test a covered crossing.'}}
    report = {'sequences': [{'id': 'seq1', 'round': 1, 'place': 'Outside', 'cards': [card],
                             'evidence_ids': ['sample1']}], 'visual_comparisons': []}
    result = key_moments(match, match.players[0].id, review={'windows': []}, utility=report)
    moment = next(m for m in result['moments'] if m['kind'] == 'utility')
    assert moment['capture'] is None and 'throw_id' not in moment
    assert moment['examples']['evidence_ids'] == ['sample1']
    assert moment['examples']['observation'] == 'Smoke held before contact.'


def test_alternative_grenade_must_be_held_in_the_same_sequence(match, store):
    own = {'family': 'he', 'label': 'HE', 'throw_ids': ['throw1']}
    held = {'family': 'flash', 'label': 'Flash', 'held_before_contact': True, 'throw_ids': [],
            'coaching': {'comparison': 'Flash held before contact.', 'alternative': 'Try a coordinated flash.'}}
    unrelated = {'family': 'smoke', 'label': 'Smoke', 'held_before_contact': True, 'throw_ids': []}
    report = {'visual_comparisons': [comparison('he')], 'sequences': [
        {'id': 'seq1', 'round': 1, 'cards': [own, held], 'evidence_ids': ['held-flash']},
        {'id': 'seq2', 'round': 2, 'cards': [unrelated], 'evidence_ids': ['other-round']}]}
    result = key_moments(match, match.players[0].id, review={'windows': []}, utility=report)
    moment = next(m for m in result['moments'] if m['id'] == 'utility:throw1')
    assert [o['label'] for o in moment['utility_alternatives']] == ['Flash']
    option = moment['utility_alternatives'][0]
    assert option['evidence_ids'] == ['held-flash'] and option['image']['url'].endswith('/good.svg')
    held['held_before_contact'] = False
    result = key_moments(match, match.players[0].id, review={'windows': []}, utility=report)
    assert not next(m for m in result['moments'] if m['id'] == 'utility:throw1')['utility_alternatives']


@pytest.mark.parametrize('fails', [False, True])
def test_automatic_replay_batch_is_bounded_reused_and_preserves_examples(match, store, monkeypatch, fails):
    import copy
    import time
    from cs2story import moments, utility_replay, visual_capture, server
    captures = []
    base = key_moments(match, match.players[0].id, review={'windows': []}, utility={'visual_comparisons': [comparison()]})
    def report(*args):
        data = copy.deepcopy(base)
        if captures and not fails:
            next(m for m in data['moments'] if m['kind'] == 'utility')['frames'] = [{'url': '/actual-replay.jpg'}]
        return data
    def capture(*args):
        captures.append(args[3])
        if fails:
            raise ValueError('CS2 is already running.')
        return {'throw_id': args[3]}
    monkeypatch.setattr(moments, 'key_moments', report)
    monkeypatch.setattr(server, 'original_demo', lambda m: 'retained.dem')
    monkeypatch.setattr(visual_capture, 'availability', lambda: {'available': True})
    monkeypatch.setattr(utility_replay, 'extract_details', lambda *a: {})
    monkeypatch.setattr(utility_replay, 'load_throw_capture', lambda *a: None)
    monkeypatch.setattr(utility_replay, 'capture_throw', capture)
    monkeypatch.setattr(utility_replay, 'save_throw_capture', lambda *a: None)
    with TestClient(app) as client:
        mid = remember(match)['match_id']; body = {'match_id': mid, 'player': match.players[0].id}
        first = client.post('/api/moments', json=body).json()
        jid = first['replay_preparation']['id']
        assert next(m for m in first['moments'] if m['kind'] == 'utility')['examples']['status'] == 'ready'
        for _ in range(100):
            state = client.get('/api/moments/preparation/'+jid).json()
            if state['status'] not in {'queued', 'running'}:
                break
            time.sleep(.01)
        assert state['status'] == ('partial' if fails else 'complete')
        assert captures == ['throw1']
        assert state['report']['moments']
        if fails:
            assert 'CS2 is already running' in state['message']
            assert client.post('/api/moments', json=body).json()['replay_preparation']['id'] == jid
        else:
            assert client.post('/api/moments', json=body).json()['replay_preparation']['status'] == 'not_needed'
        assert captures == ['throw1']


def test_player_story_prepares_replays_before_opening_gallery(match, store, monkeypatch):
    from cs2story import server
    prepared = []
    async def prepare(source, report):
        prepared.append(report['player_id'])
    monkeypatch.setattr(server, 'prepare_moment_replays', prepare)
    with TestClient(app) as client:
        mid = remember(match)['match_id']
        response = client.post('/api/story', json={'match_id': mid, 'player': match.players[0].id, 'writer': 'local'})
        assert response.status_code == 200
        assert prepared == [match.players[0].id]


def test_photographed_alternatives_require_a_precontact_setup_match():
    from cs2story.moments import held_practice_reference
    assert held_practice_reference({}) is None
    check = {'throw_id': 'actual-throw', 'matches': [{'lineup_id': 'nuke-flash-roof'}]}
    assert held_practice_reference({'lineup_checks': [check]}) is None
    check['throw_id'] = None
    reference = held_practice_reference({'lineup_checks': [check]})
    assert reference['title'] == 'A Site from T Roof'
    assert len(reference['photos']) == 2
    assert all(p['url'].startswith('/static/utility-reference/') for p in reference['photos'])
