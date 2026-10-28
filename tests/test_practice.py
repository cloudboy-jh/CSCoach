from cs2story.models import Sample, Event
from cs2story.practice import practice_report
from cs2story.parse_cache import cached_parse


def setup_death(match):
    r = match.rounds[0]
    tick = r.live_tick + 64
    r.events = [Event(id='test-death', tick=tick, kind='player_death', target=match.players[0].id)]
    r.samples = [Sample(id='test-inventory', tick=tick-8, player=match.players[0].id,
                        side=2, alive=True, inventory=['smokegrenade', 'flashbang'])]
    r.movement_samples = []
    return r


def test_death_inventory_has_sources_without_claiming_mistake(match):
    setup_death(match)
    report = practice_report(match, match.players[0].id)
    row = report['observations'][0]
    assert row['evidence_ids'] == ['test-inventory', 'test-death']
    assert 'Flashbang' in row['text'] and 'Smoke' in row['text']
    assert 'does not prove a safe throw' in row['next_step']
    assert len(report['drills']) == 7


def test_stale_or_released_inventory_is_not_unused_utility(match):
    r = setup_death(match)
    r.samples[0].tick -= 64
    assert not practice_report(match, match.players[0].id)['observations']
    r = setup_death(match)
    r.events.append(Event(id='release', tick=r.samples[0].tick+1, kind='grenade_thrown', actor=match.players[0].id, weapon='smokegrenade'))
    assert not practice_report(match, match.players[0].id)['observations']


def test_parse_reuse_and_changed_input_invalidation(tmp_path, match):
    demo = tmp_path / 'match.dem'
    demo.write_bytes(b'first-demo')
    calls = []
    def parser(path):
        calls.append(path)
        return match.model_copy(deep=True)
    store = tmp_path / 'cache'
    first = cached_parse(demo, parser, store)
    second = cached_parse(demo, parser, store)
    assert first == second and len(calls) == 1
    demo.write_bytes(b'different-demo')
    cached_parse(demo, parser, store)
    assert len(calls) == 2
    for file in store.glob('*.json'):
        file.write_text('broken')
    cached_parse(demo, parser, store)
    assert len(calls) == 3
