"""Evidence-bound flash relationships and situation-specific utility alternatives."""
from math import isfinite

from .utility_pro import objective_phase, pro_text


def flash_relationships(match, events, player, lo, hi):
    from .utility import combat, relation
    names = {p.id: p.name for p in match.players}
    dead = min((e.tick for e in events if (e.kind == 'player_death' and e.target == player)
                or (e.kind == 'player_disconnect' and e.actor == player)), default=hi)
    contacts = [e for e in events if lo <= e.tick <= min(hi, dead) and e.kind in {'player_hurt', 'player_death'}
                and relation(e) == 'enemy' and combat(e, e.actor)]
    blinds = [e for e in events if e.kind == 'player_blind']
    links, seen = [], set()
    for contact in contacts:
        for peeker, opponent, side in ((contact.actor, contact.target, contact.actor_side),
                                      (contact.target, contact.actor, contact.target_side)):
            for blind in blinds:
                if blind.actor_side != side or side not in (2, 3) or blind.tick > contact.tick:
                    continue
                if peeker != player and blind.actor != player:
                    continue
                age = (contact.tick - blind.tick) / match.tick_rate
                duration = blind.duration
                if duration is not None and (not isfinite(duration) or duration <= 0):
                    continue
                known = duration is not None and isfinite(duration) and duration > 0
                if (known and age >= duration) or (not known and age > 3):
                    continue
                if blind.target == opponent and relation(blind) == 'enemy':
                    role = 'self_flash' if blind.actor == peeker else 'received_support' if peeker == player else 'provided_support'
                elif blind.target == peeker and peeker == player and relation(blind) in {'self', 'friendly'}:
                    role = 'friendly_exposure'
                else:
                    continue
                key = (blind.id, peeker, opponent, role)
                if key in seen:
                    continue
                seen.add(key)
                remaining = round(duration-age, 2) if known else None
                who = names.get(blind.actor, 'Unknown player')
                fight = f"{names.get(peeker, 'Unknown player')} contacts {names.get(opponent, 'Unknown opponent')}"
                text = (f"{who}'s flash record targets {names.get(blind.target, 'Unknown player')}; {fight} "
                        f"{age:g}s later at tick {contact.tick}. " +
                        (f"{remaining:g}s remains in the recorded blind-duration interval; visual impairment at contact is unmeasured."
                         if known else 'Blind duration is unknown; overlap with the fight is unassessed.'))
                links.append({'role': role, 'thrower': blind.actor, 'peeker': peeker, 'opponent': opponent,
                              'contact_tick': contact.tick, 'blind_tick': blind.tick,
                              'interval_status': 'recorded_overlap' if known else 'unknown_duration',
                              'remaining_seconds': remaining, 'text': text,
                              'evidence_ids': [blind.id, contact.id]})
    return links


def decision_context(events, tick, side, place):
    phase = objective_phase(events, tick)
    site = {'BombsiteA': 'A', 'BombsiteB': 'B'}.get(place)
    if phase == 'postplant':
        role = 'retake' if side == 3 else 'postplant_hold' if side == 2 else 'unknown'
    elif phase == 'preplant' and site:
        role = 'site_take' if side == 2 else 'site_defense' if side == 3 else 'unknown'
    else:
        role = 'map_control'
    return {'phase': phase, 'role': role, 'site': site,
            'basis': 'Bomb-event phase and recorded contact area; role is a practice scenario, not inferred player intent.'}


def enrich_coaching(card, context, flash_links, team_throws, first, sample, rate, throws_available):
    from .utility import family
    kind, coach = card['family'], card['coaching']
    role, site = context['role'], context['site']
    if card['held_before_contact']:
        held_text = (f"{card['label']} was in your inventory at tick {sample.tick}, about "
                     f"{(first.tick-sample.tick)/rate:.2f}s before contact. No release of that family was recorded between that snapshot and contact.")
        later = any(t > first.tick for t in card.get('throw_ticks', {}).values())
        coach['comparison'] = held_text + ((' You did throw it later in this sequence. ' if later else ' Another release of this family is recorded in this sequence. ') + coach['comparison'] if card['throw_ids'] else '')
        if not throws_available:
            coach['comparison'] += ' Throw-stream coverage is unconfirmed; this does not establish that you kept it unused.'
    if kind == 'smoke' and role in {'site_take', 'retake', 'postplant_hold', 'site_defense'}:
        task = {'site_take': f'taking {site} site', 'retake': 'retaking the planted site',
                'postplant_hold': 'holding the planted site', 'site_defense': f'defending {site} site'}[role]
        coach['alternative'] = (f'For {task}, choose the sightline that prevents your next move. '
                                'Practise smoking that angle before the crossing, with a teammate covering the release; move once the smoke has bloomed and keep the trade route open.')
        coach['benefit'] = 'The smoke has a job tied to your next move: reduce the angles your rifle must handle while the team crosses or clears.'
    if kind == 'flash':
        received = [x for x in flash_links if x['role'] == 'received_support' and x['interval_status'] == 'recorded_overlap']
        own = [x for x in flash_links if x['role'] == 'self_flash' and x['interval_status'] == 'recorded_overlap']
        provided = [x for x in flash_links if x['role'] == 'provided_support' and x['interval_status'] == 'recorded_overlap']
        exposure = any(x['role'] == 'friendly_exposure' for x in flash_links) or any(b['relation'] in {'friendly', 'self'} for b in card['blinds'])
        coach['self_flash_option'] = ('If you must set up your own peek, practise a pop flash from cover: check the defender’s view, '
                                     'turn from the burst and have your rifle ready before exposing yourself. The demo does not establish pop-flash execution.')
        coach['team_flash_option'] = ('If a teammate can cover the throw, agree who flashes and who peeks; use a call tied to the burst, '
                                     'then enter with the rifle ready. An entry player need not throw their own flash.')
        if exposure:
            coach['alternative'] = 'Before repeating this flash-and-peek timing, call the pop and arrange for you and your teammates to turn away or wait behind cover. Compare friendly exposure with the opponent’s recorded blind interval.'
            coach['benefit'] = 'Reduce friendly exposure while preserving the timing that lets your rifle enter or trade.'
        elif received:
            coach['alternative'] = 'Build on the teammate flash already linked to your opponent: rehearse the same call and peek timing before adding a redundant self flash.'
            coach['benefit'] = 'Existing support can let you keep your rifle ready; the recorded blind interval is a timing reference, not proof the defender could not see.'
        elif own:
            coach['alternative'] = 'Your own flash already has a recorded interval overlapping contact with this opponent. Rehearse the burst-to-peek timing and rifle readiness before adding another flash.'
        elif provided:
            coach['alternative'] = 'Keep the flash-and-peek pairing you provided, then practise switching back to your rifle and joining the trade after the burst.'
        else:
            coach['alternative'] = coach['self_flash_option'] if card['throw_ids'] else coach['team_flash_option'] + ' ' + coach['self_flash_option']
        card['flash_links'] = flash_links
        if not card['throw_ids'] and not card['held_before_contact']:
            coach['comparison'] = 'No selected-player flash release or recent held flash is established in this sequence. Review the recorded teammate support below.'
    relevant = [e for e in team_throws if family(e.weapon) == kind]
    card['team_context'] = [{'actor': e.actor, 'tick': e.tick, 'evidence_id': e.id,
                             'seconds_from_contact': round((e.tick-first.tick)/rate, 2) if first else None} for e in relevant]
    coach['reference_basis'] = 'Editorial alternative informed by the training references. Professional examples below are independent recorded analogues, not proof this alternative wins.'


def utility_assessment(card):
    """Approve only the measured contribution, never an unseen tactical outcome."""
    harm = card['damage'].get('friendly', 0) + card['damage'].get('self', 0)
    exposure = any(b['relation'] in {'friendly', 'self'} for b in card['blinds'])
    exposure |= any(x['role'] == 'friendly_exposure' for x in card.get('flash_links', []))
    if harm or exposure:
        return {'label': 'Adjust the execution', 'text': 'Friendly damage or flash exposure is recorded. Check team spacing and release timing before repeating this sequence.'}
    supported = any(x['role'] in {'received_support', 'provided_support', 'self_flash'}
                    and x['interval_status'] == 'recorded_overlap' for x in card.get('flash_links', []))
    if supported:
        return {'label': 'Keep the support timing', 'text': 'The recorded opponent blind interval overlaps contact. Keep this flash-and-peek pairing as a practice baseline; visibility and rifle readiness still need replay review.'}
    if card['damage'].get('enemy', 0) > 0:
        return {'label': 'Useful recorded damage', 'text': 'Enemy utility damage is recorded in this sequence without recorded friendly damage. Keep the damaging contribution as a baseline; effects are sequence totals, not attribution to a particular release.'}
    return {'label': 'Review the effect', 'text': 'The available records do not establish whether this utility choice worked. Check coverage, destination and follow-up before replacing or approving it.'}


def throw_recommendation(card, row, throw_id, spawn=None):
    """Explain a change without treating missing effects or historical use as a meta grade."""
    coach = card.get('coaching', {})
    damage, blinds = card.get('damage', {}), card.get('blinds', [])
    links = card.get('flash_links', [])
    harm = damage.get('friendly', 0) + damage.get('self', 0)
    exposure = any(b['relation'] in {'friendly', 'self'} for b in blinds)
    exposure |= any(x['role'] == 'friendly_exposure' for x in links)
    supported = any(x['role'] in {'received_support', 'provided_support', 'self_flash'}
                    and x['interval_status'] == 'recorded_overlap' for x in links)
    status, label = 'compare', 'Compare before changing'
    reason = 'The recorded effects do not establish that a different throw would be better.'
    if harm or exposure:
        status, label = 'adjust', 'Adjust this utility sequence'
        reason = 'Friendly damage or flash exposure is recorded in this sequence. Change the spacing or timing and test again.'
    elif spawn and spawn.get('status') == 'early_spawn_release_to_target':
        status, label = 'keep', 'Keep the opening timing'
        reason = spawn['coaching']
    elif supported or damage.get('enemy', 0) > 0:
        status, label = 'keep', 'Keep the useful contribution'
        reason = ('A recorded opponent blind interval overlaps contact.' if supported else 'Enemy utility damage is recorded without friendly damage in this sequence.')
    elif (card.get('held_before_contact') and row.get('contact_tick') is not None
          and card.get('throw_ticks', {}).get(throw_id, -1) > row['contact_tick']):
        status, label = 'test', 'Test an earlier setup'
        reason = 'This grenade family was held before contact and released later. Test using it before exposing yourself, if cover and team timing permit.'
    checks = [c for c in card.get('lineup_checks', []) if c.get('throw_id') == throw_id]
    return {'status': status, 'label': label, 'reason': reason,
            'observation': coach.get('comparison', card.get('observation', 'Recorded release; effect not assessed.')),
            'alternative': coach.get('alternative', 'Give the throw a specific job, then compare its coverage and timing in practice.'),
            'benefit': coach.get('benefit', 'Judge the space or support created for the next fight.'),
            'practice': coach.get('practice'), 'check': coach.get('check'),
            'lineup_matches': [m for check in checks for m in check['matches']],
            'evidence_ids': row.get('evidence_ids', [throw_id]),
            'scope': 'Effects and advice describe this utility sequence; individual projectile attribution is not established.',
            'meta': {'status': 'unverified', 'label': 'Current meta not verified',
                     'reason': 'The reference library contains dated setups, not current adoption or success rankings. An old source or an unmatched throw does not establish that your utility is out of meta.'}}


def attach_utility_feedback(report, match):
    """Refresh saved report coaching locally, preserving all generated prose."""
    from .utility import round_utility
    entries = report.get('feedback', {})
    all_entries = entries.get('rounds', []) + entries.get('overall', [])
    players = {e['subject_id'] for e in all_entries if e['subject_type'] == 'player'}
    for player in players:
        by_round = {r.number: round_utility(match, r, player)[0] for r in match.rounds}
        for entry in all_entries:
            if entry['subject_type'] != 'player' or entry['subject_id'] != player:
                continue
            number = entry.get('round')
            sequences = by_round.get(number, []) if number is not None else [s for rows in by_round.values() for s in rows]
            data = utility_feedback(sequences, f'reader-v2:{number if number is not None else "overall"}:{player}',
                                    limit=None if number is not None else 3)
            entry['utility_analysis'] = data
            # Older model passages may still cite their original utility facts.
            entry['analysis_facts'] = [f for f in entry.get('analysis_facts', []) if not f['id'].startswith('utility-coach:reader-v2:')] + data['facts']
    refs = {ref for e in all_entries for p in e.get('utility_analysis', {}).get('priorities', []) for ref in p['evidence_ids']}
    evidence = report.setdefault('evidence', {})
    for r in match.rounds:
        for event in r.events:
            if event.id in refs:
                evidence[event.id] = {'round': r.number, **event.model_dump()}
        for sample in r.samples:
            if sample.id in refs:
                evidence[sample.id] = {'round': r.number, 'kind': 'sample', **sample.model_dump()}
    return report


def utility_feedback(sequences, scope, limit=3):
    """Bounded, deterministic priorities shared by the story, model and exports."""
    candidates = [(row, card) for row in sequences for card in row['cards']]
    def priority(item):
        _, c = item
        harm = c['damage'].get('friendly', 0) + c['damage'].get('self', 0) or any(b['relation'] in {'friendly', 'self'} for b in c['blinds'])
        supported = any(x['role'] in {'received_support', 'self_flash'} and x['interval_status'] == 'recorded_overlap' for x in c.get('flash_links', []))
        return (-bool(harm), -(c['held_before_contact'] and not supported), -bool(c['pro_comparison']['examples']))
    # Round review retains every sequence; only the match summary is bounded.
    if limit is not None:
        candidates.sort(key=priority)
    selected, seen = [], set()
    for row, c in candidates:
        # Overall priorities represent different utility families, not three copies of one drill.
        if limit is not None and c['family'] in seen:
            continue
        seen.add(c['family'])
        coach = c['coaching']
        examples = c['pro_comparison']['examples']
        timing = [{'tick': e['tick'], 'seconds': e['seconds'], 'weapon': e['weapon'],
                   'evidence_id': e['evidence_id']} for e in row.get('timeline', [])
                  if e['evidence_id'] in c['throw_ids']]
        selected.append({'id': f'utility-coach:{scope}:{len(selected)}', 'round': row['round'],
            'timing': timing, 'assessment': utility_assessment(c),
            'family': c['family'], 'title': c['label'], 'observation': coach['comparison'],
            'alternative': coach['alternative'], 'benefit': coach['benefit'], 'practice': coach['practice'],
            'check': coach['check'], 'evidence_ids': row['evidence_ids'],
            'pro_examples': [{'text': pro_text(ex), 'source_url': ex['source']['source_url'],
                              'id': ex['id'], 'source': ex['source'], 'evidence': ex['evidence']} for ex in examples],
            'pro_status': c['pro_comparison']['reason'], 'pro_scope': c['pro_comparison']['limitation']})
        if limit is not None and len(selected) == limit:
            break
    facts = [{'id': p['id'], 'kind': 'utility_decision', 'phase': 'feedback',
              'text': f"Round {p['round']}. " + ' '.join(f"{t['weapon']} released {t['seconds']:g}s into live play (tick {t['tick']})." for t in p['timing']) +
                      f" {p['assessment']['label']}: {p['assessment']['text']} What you did: {p['observation']} Alternative to test: {p['alternative']} "
                      f"Why: {p['benefit']} Practice: {p['practice']} Verify: {p['check']} "
                      + ' '.join(x['text'] for x in p['pro_examples']) + ' ' + p['pro_scope'],
              'evidence_ids': p['evidence_ids'], 'professional_references': p['pro_examples']} for p in selected]
    return {'priorities': selected, 'facts': facts,
            'method': 'Utility decisions use recorded throws, recent inventory, exact-opponent flash intervals and contextual professional examples. Alternatives and practice targets are conditional editorial prescriptions.'}
