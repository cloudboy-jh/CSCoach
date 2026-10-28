from copy import deepcopy

import pytest

from cs2story.models import Event, Sample
from cs2story.utility import utility_report, round_utility
from cs2story.utility_pro import pro_comparison, pro_database, extract_pro_examples
from cs2story.feedback import build_feedback
from cs2story.insights import analyst_facts
from cs2story.coach import feedback_sections
from cs2story.story import practice_markdown
from test_utility import scenario


def test_throw_recommendation_distinguishes_harm_support_and_unknown_meta():
    from cs2story.utility_decisions import throw_recommendation
    card = {'damage': {}, 'blinds': [], 'coaching': {'alternative': 'Call the pop before the peek.'},
            'lineup_checks': [{'throw_id': 'one', 'matches': [{'lineup_id': 'one-recipe'}]},
                              {'throw_id': 'two', 'matches': [{'lineup_id': 'wrong-release'}]}]}
    def result():
        return throw_recommendation(card, {'evidence_ids': ['one', 'effect']}, 'one')
    assert result()['status'] == 'compare'  # No damage does not imply waste.
    assert result()['meta']['status'] == 'unverified'
    assert result()['lineup_matches'] == [{'lineup_id': 'one-recipe'}]
    card['damage']['enemy'] = 40
    assert result()['status'] == 'keep'
    card['blinds'] = [{'relation': 'friendly'}]
    assert result()['status'] == 'adjust'
    assert result()['alternative'] == 'Call the pop before the peek.'
    card['damage'] = {};card['blinds'] = [];card['held_before_contact'] = True
    assert result()['status'] == 'compare'  # A held second flash does not make the first flash late.
    card['throw_ticks'] = {'one': 120}
    assert throw_recommendation(card, {'contact_tick': 100}, 'one')['status'] == 'test'
    assert throw_recommendation(card, {'contact_tick': 130}, 'one')['status'] == 'compare'
    card['flash_links'] = [{'role': 'self_flash', 'interval_status': 'recorded_overlap'}]
    assert result()['status'] == 'keep'


def test_round_review_keeps_repeated_throws_and_measured_timing(match):
    from cs2story.utility_decisions import utility_feedback
    r = scenario(match, [])
    r.events += [Event(id='early', kind='grenade_thrown', tick=1100, actor='1', actor_side=2, weapon='hegrenade'),
                 Event(id='late', kind='grenade_thrown', tick=3000, actor='1', actor_side=2, weapon='hegrenade')]
    rows, _ = round_utility(match, r, '1')
    data = utility_feedback(rows, 'round:1', limit=None)
    assert len(data['priorities']) == 2
    assert [t['tick'] for p in data['priorities'] for t in p['timing']] == [1100, 3000]
    assert data['priorities'][0]['timing'][0]['seconds'] == round(100 / match.tick_rate, 2)
    assert all(p['assessment']['label'] == 'Review the effect' for p in data['priorities'])
    assert len(utility_feedback(rows, 'overall')['priorities']) == 1


def test_assessment_keeps_observed_support_but_prioritizes_friendly_exposure(match):
    from cs2story.utility_decisions import utility_assessment
    r = scenario(match, ['Flashbang'])
    r.events.append(flash())
    card = flash_card(utility_report(match, '1'))
    assert utility_assessment(card)['label'] == 'Keep the support timing'
    card['blinds'].append({'relation': 'friendly'})
    assert utility_assessment(card)['label'] == 'Adjust the execution'
    card['blinds'] = []
    card['flash_links'] = []
    card['damage']['enemy'] = 30
    assert utility_assessment(card)['label'] == 'Useful recorded damage'


def test_saved_review_backfill_preserves_prose_and_resolves_evidence(match):
    from cs2story.utility_decisions import attach_utility_feedback
    r = scenario(match, [])
    r.events.append(Event(id='release', kind='grenade_thrown', tick=1900, actor='1', actor_side=2, weapon='hegrenade'))
    report = {'feedback': {'rounds': [{'subject_type': 'player', 'subject_id': '1', 'round': 1,
                                      'narrative': [{'text': 'Saved model prose.'}],
                                      'analysis_facts': [{'id': 'utility-coach:1:1:0', 'text': 'Original cited fact.'}]}], 'overall': []}, 'evidence': {}}
    attach_utility_feedback(report, match)
    entry = report['feedback']['rounds'][0]
    assert entry['narrative'] == [{'text': 'Saved model prose.'}]
    assert entry['analysis_facts'][0]['text'] == 'Original cited fact.'
    assert entry['utility_analysis']['priorities'][0]['timing'][0]['evidence_id'] == 'release'
    assert all(ref in report['evidence'] for p in entry['utility_analysis']['priorities'] for ref in p['evidence_ids'])
    before = deepcopy(report)
    attach_utility_feedback(report, match)
    assert report == before


def flash(actor='2', target='3', tick=1968, duration=2, actor_side=2, target_side=3):
    return Event(id='blind', kind='player_blind', tick=tick, actor=actor, target=target,
                 actor_side=actor_side, target_side=target_side, duration=duration)


def flash_card(report):
    return next(c for s in report['sequences'] for c in s['cards'] if c['family'] == 'flash')


def test_later_throw_does_not_erase_precontact_held_option(match):
    r = scenario(match, ['Flashbang'])
    r.events.append(Event(id='late', kind='grenade_thrown', tick=2050, actor='1', actor_side=2, weapon='flashbang'))
    report = utility_report(match, '1')
    card = flash_card(report)
    assert card['status'] == 'actual_throw' and card['held_before_contact']
    assert report['summary']['flash'] == {'throws': 1, 'held_options': 1}
    assert 'later in this sequence' in card['coaching']['comparison']
    assert len(card['lineup_checks']) == 2


def test_teammate_flash_links_exact_opponent_and_preserves_existing_support(match):
    r = scenario(match, ['Flashbang'])
    r.events.append(flash())
    report = utility_report(match, '1')
    card = flash_card(report)
    assert card['flash_links'][0]['role'] == 'received_support'
    assert card['flash_links'][0]['remaining_seconds'] == 1.5
    assert 'already linked' in card['coaching']['alternative']
    assert all(ref in report['evidence'] for link in card['flash_links'] for ref in link['evidence_ids'])


@pytest.mark.parametrize('kwargs', [dict(target='4'), dict(tick=2001), dict(duration=.5), dict(duration=0),
                                   dict(actor_side=3), dict(duration=float('nan'))])
def test_unrelated_expired_future_or_invalid_blind_is_not_support(match, kwargs):
    r = scenario(match, ['Flashbang'])
    r.events.append(flash(**kwargs))
    card = flash_card(utility_report(match, '1'))
    assert not card['flash_links']
    assert 'already linked' not in card['coaching']['alternative']


def test_unknown_duration_never_claims_overlap(match):
    r = scenario(match, ['Flashbang'])
    r.events.append(flash(duration=None))
    card = flash_card(utility_report(match, '1'))
    assert card['flash_links'][0]['interval_status'] == 'unknown_duration'
    assert card['flash_links'][0]['remaining_seconds'] is None
    assert 'already linked' not in card['coaching']['alternative']


def test_teammate_support_without_player_grenade_is_not_missed_opportunity(match):
    r = scenario(match, [])
    r.events.append(flash())
    report = utility_report(match, '1')
    card = flash_card(report)
    assert card['status'] == 'team_support' and not card['held_before_contact']
    assert report['summary']['flash'] == {'throws': 0, 'held_options': 0}
    assert 'No selected-player' in card['coaching']['comparison']


def test_self_flash_and_provided_support_have_separate_roles(match):
    r = scenario(match, ['Flashbang'])
    r.events += [flash(actor='1'), Event(id='team-hit', kind='player_hurt', tick=2010, actor='2', target='3',
                                      actor_side=2, target_side=3, weapon='ak47', damage=20)]
    links = flash_card(utility_report(match, '1'))['flash_links']
    assert {x['role'] for x in links} == {'self_flash', 'provided_support'}
    assert all('visual impairment' in x['text'] for x in links)


def test_team_flash_exposure_overrides_positive_support(match):
    r = scenario(match, ['Flashbang'])
    r.events += [flash(), flash(actor='1', target='1', target_side=2).model_copy(update={'id': 'selfblind'})]
    card = flash_card(utility_report(match, '1'))
    assert {x['role'] for x in card['flash_links']} == {'received_support', 'friendly_exposure'}
    assert 'turn away' in card['coaching']['alternative']


def test_no_live_support_coaching_after_selected_player_death(match):
    r = scenario(match, ['Flashbang'])
    r.events += [flash(actor='1'), Event(id='dead', kind='player_death', tick=1990, actor='3', target='1', actor_side=3, target_side=2, weapon='ak47'),
                 Event(id='team-hit', kind='player_hurt', tick=2050, actor='2', target='3', actor_side=2, target_side=3, weapon='ak47')]
    assert all(x['contact_tick'] <= 1990 for s in utility_report(match, '1')['sequences'] for x in s['flash_links'])


def test_site_take_and_retake_use_recorded_bomb_phase(match):
    r = scenario(match, ['Smoke Grenade'])
    r.events[0].target_place = 'BombsiteA'
    report = utility_report(match, '1')
    assert report['sequences'][0]['situation']['role'] == 'site_take'
    assert 'taking A site' in report['sequences'][0]['cards'][0]['coaching']['alternative']
    r.events[0].actor_side, r.events[0].target_side = 2, 3
    for s in r.samples: s.side = 3
    r.events.append(Event(id='plant', tick=1500, kind='bomb_planted', actor='3', actor_side=2))
    report = utility_report(match, '1')
    assert report['sequences'][0]['situation']['role'] == 'retake'
    assert 'plant' in report['sequences'][0]['evidence_ids']
    assert 'retaking' in report['sequences'][0]['cards'][0]['coaching']['alternative']


def pro_fixture(match):
    db = pro_database()
    ex = next(e for e in db['examples'] if e['weapon'] == 'incgrenade')
    match.map_name = ex['map']
    sample = Sample(id='anchor', player='1', tick=100, alive=True, side=ex['side'], xyz=ex['position'], place=ex['origin'])
    subset = {'sources': db['sources'], 'examples': [deepcopy(ex)], 'scope': db['scope']}
    return ex, sample, subset


@pytest.mark.parametrize('change', ['none', 'map', 'side', 'variant', 'phase', 'height', 'distance', 'place', 'dead', 'missing_position'])
def test_pro_matching_respects_context_and_exact_grenade(match, change):
    ex, s, db = pro_fixture(match)
    phase, weapons = ex['phase'], {ex['weapon']}
    if change == 'map': match.map_name = 'de_mirage'
    if change == 'side': s.side = 5-s.side
    if change == 'variant': weapons = {'molotov'}
    if change == 'phase': phase = 'postplant' if phase == 'preplant' else 'preplant'
    if change == 'height': s.xyz = (s.xyz[0], s.xyz[1], s.xyz[2]+97)
    if change == 'distance': s.xyz = (s.xyz[0]+513, s.xyz[1], s.xyz[2])
    if change == 'place': s.place = None
    if change == 'dead': s.alive = False
    if change == 'missing_position': s.xyz = None
    result = pro_comparison(match, 1, '1', 'fire', [(s, weapons)], phase, db)
    assert bool(result['examples']) == (change == 'none')


def test_same_pro_player_round_cannot_benchmark_itself(match):
    ex, s, db = pro_fixture(match)
    match.extraction['demo_sha256'] = db['sources'][0]['demo_sha256']
    assert not pro_comparison(match, ex['round'], ex['player_id'], 'fire', [(s, {ex['weapon']})], ex['phase'], db)['examples']


def test_pro_database_has_complete_auditable_records():
    db = pro_database()
    assert len({e['id'] for e in db['examples']}) == len(db['examples']) == 319
    assert {e['weapon'] for e in db['examples']} == {'smokegrenade', 'flashbang', 'hegrenade', 'molotov', 'incgrenade'}
    assert not db['sources'][0]['blind_events_available']
    for ex in db['examples']:
        assert ex['evidence'][0]['kind'] == 'grenade_thrown'
        assert ex['evidence'][0]['tick'] == ex['tick']
        assert ex['evidence'][1]['kind'] == 'sample'
        assert ex['evidence'][1]['tick'] <= ex['tick']
        assert ex['phase'] in {'preplant', 'postplant'}


def test_pro_builder_rejects_unverified_match(match):
    from scripts.build_utility_pro import build
    with pytest.raises(ValueError, match='nonsynthetic'):
        build(match, {}, 'a'*64, 'fake', 'Fake match', '2026-10-15')
    match.synthetic = False
    with pytest.raises(ValueError, match='hashes'):
        build(match, {}, 'a'*64, 'fake', 'Fake match', '2026-10-15')


def test_utility_reaches_round_overall_model_facts_and_markdown(match):
    scenario(match)
    chosen = [p for p in match.players if p.id == '1']
    feedback = build_feedback(match, chosen, lambda e: e.actor_side != e.target_side)
    for entry in [feedback['rounds'][0], feedback['overall'][0]]:
        assert entry['utility_analysis']['priorities']
        assert any(f['id'].startswith('utility-coach:') for f in analyst_facts(entry))
        sections, _ = feedback_sections([entry])
        assert sections['player:1']['utility_priorities']
        assert 'What you did:' in '\n'.join(practice_markdown(entry))
        assert 'What to try instead:' in '\n'.join(practice_markdown(entry))
        for p in entry['utility_analysis']['priorities']:
            assert p['evidence_ids'] and p['practice'] and p['pro_scope']
