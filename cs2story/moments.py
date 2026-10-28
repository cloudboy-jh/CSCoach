"""Selected coaching moments linked to actual replay images, never invented views."""
from .story import select
from .visual_capture import fingerprint, capture_plan


TITLES = {
    'placement_low': 'Review elevation and clearing order', 'placement_high': 'Review elevation and clearing order',
    'placement_wide': 'Review the angle you were clearing', 'correction_reversal': 'Settle the crosshair',
    'multiple_visible_threats': 'Practise isolating one duel', 'placement_ready': 'Keep this preparation',
}


def held_practice_reference(card):
    """Use only a setup already matched to the pre-contact inventory snapshot."""
    from .utility import REFERENCE
    ids = [m['lineup_id'] for check in card.get('lineup_checks', []) if check.get('throw_id') is None
           for m in check.get('matches', [])]
    recipe = next((r for r in REFERENCE['lineups'] if r['id'] in ids), None)
    if not recipe:
        return None
    return {'title': recipe['title'], 'source_url': recipe['source_url'],
            'steps': [recipe['execution']['steps'], recipe['use']],
            'photos': [{'url': recipe[key]['url'], 'role': role}
                       for key, role in [('position_photo', 'Where to stand'), ('aim_photo', 'Where to aim')]
                       if recipe.get(key)]}


def visual_moments(review, tick_rate):
    moments = []
    for window in review['windows']:
        findings = sorted(window['findings'], key=lambda f: f['kind'] == 'placement_ready')
        finding = findings[0] if findings else {'kind': 'combat', 'frame_ids': [],
            'text': 'Step through this recorded exchange. These frames did not support a specific crosshair or duel-isolation diagnosis.'}
        frames = []
        for row in sorted(window['frames'], key=lambda f: f['tick']):
            url = f"/api/visual/frame/{review['match_signature']}/{review['player_id']}/{window['id']}/{row['file']}"
            annotations = []
            # Overlays are derived only from agreed visible geometry in this exact frame.
            if row['frame_id'] in finding['frame_ids']:
                for i, target in enumerate(row.get('targets', [])):
                    annotations.append({'kind': 'box', 'box': target['head_box'], 'label': f'Visible head {i+1}'})
                if (finding['kind'] in {'placement_low', 'placement_high', 'placement_wide', 'correction_reversal'}
                        and row.get('status') == 'measured' and row.get('prefire') and row.get('crosshair')):
                    box = row['target']['head_box']
                    annotations.append({'kind': 'arrow', 'start': row['crosshair'],
                                        'end': [(box[0]+box[2])/2, (box[1]+box[3])/2],
                                        'label': 'Observed crosshair-to-head separation'})
            finding_ticks = [f['tick'] for f in window['frames'] if f['frame_id'] in finding['frame_ids']]
            label = ('Finding' if row['frame_id'] in finding['frame_ids'] else
                     'Before' if finding_ticks and row['tick'] < min(finding_ticks) else
                     'After' if finding_ticks and row['tick'] > max(finding_ticks) else 'Context')
            frames.append({'id': row['frame_id'], 'url': url, 'tick': row['tick'],
                           'seconds': round((row['tick']-window['start_tick'])/tick_rate, 3),
                           'label': label,
                           'annotations': annotations, 'crosshair': row.get('crosshair'),
                           'status': row['status'], 'reason': row.get('reason')})
        moments.append({'id': window['id'], 'round': window['round'], 'kind': finding['kind'],
                        'title': TITLES.get(finding['kind'], 'Review the exchange'), 'text': finding['text'],
                        'frames': frames, 'focus': next((i for i,f in enumerate(frames) if f['label']=='Finding'), 0),
                        'source': 'Your first-person replay', 'capture': None,
                        'note': 'Arrows measure separation in this frame. They do not prove where you should have aimed: review clearing order, elevation, off-angles and what you knew before contact.',
                        'priority': 3 if not findings else 5 if finding['kind']=='placement_ready' else 20})
    return moments


def choose_moments(candidates, limit=6):
    """Prefer actionable findings; spread the shortlist across rounds and topics."""
    ranked = sorted(candidates, key=lambda m: (-m['priority'], m['round'], m['id']))
    selected, seen = [], set()
    # Preserve topic variety when both utility and reviewed combat are available.
    topics = {}
    for row in ranked:
        category = 'utility' if row['kind']=='utility' else 'combat'
        topics.setdefault(category, row)
    ranked = list(topics.values()) + [r for r in ranked if r not in topics.values()]
    for row in ranked:
        category = 'utility' if row['kind']=='utility' else 'combat'
        key = (row['round'], category)
        if key in seen:
            continue
        selected.append(row); seen.add(key)
        if len(selected) == limit:
            break
    return sorted(selected, key=lambda m: (m['round'], m['id']))


def key_moments(match, player, *, review=None, utility=None):
    from .visual import load_visual
    from .utility import utility_report
    p = select(match, player=player)[0]
    if review is None:
        review = load_visual(match, p.id)
        if review is None:
            windows = []
            for r in match.rounds:
                partial = load_visual(match, p.id, rounds=[r.number])
                if partial:
                    windows.extend(partial['windows'])
            review = {'windows': windows, 'player_id': p.id, 'match_signature': fingerprint(match)}
    candidates = visual_moments(review, match.tick_rate)
    # Add observed round impact to selection, without diagnosing why a duel was lost.
    rounds = {r.number: r for r in match.rounds}
    for moment in candidates:
        ticks = [f['tick'] for f in moment['frames']]
        if not ticks:
            continue
        events = [e for e in rounds[moment['round']].events if min(ticks) <= e.tick <= max(ticks)]
        moment['priority'] += min(5, sum(2 for e in events if e.kind=='player_death' and
            p.id in {e.actor,e.target} and e.actor_side in {2,3} and e.target_side in {2,3} and e.actor_side!=e.target_side))
    assessed_rounds = {w['round'] for w in review['windows']}
    capture_rounds = {w['round'] for w in capture_plan(match,p.id)[1]}
    # Offer source-backed capture candidates when no image assessment exists yet.
    for r in match.rounds:
        if r.number in assessed_rounds or r.number not in capture_rounds or r.live_tick is None:
            continue
        events = [e for e in r.events if r.live_tick <= e.tick <= (r.end_tick or r.observed_until)
                  and e.kind=='player_death' and p.id in {e.actor, e.target}
                  and e.actor_side in {2,3} and e.target_side in {2,3} and e.actor_side!=e.target_side]
        if not events:
            continue
        kills = sum(e.actor==p.id and e.target!=p.id for e in events)
        candidates.append({'id': f'combat-r{r.number}', 'round': r.number, 'kind': 'combat',
                           'title': 'Review this fight', 'text': f'{kills} recorded frag(s) in this round. Capture the exchange to review threats and crosshair placement.',
                           'frames': [], 'focus': 0, 'source': 'Demo events · images not captured',
                           'capture': {'kind': 'combat', 'round': r.number}, 'priority': 8+min(kills, 4),
                           'note': 'Capture opens local CS2 and reviews this round’s combat frames. Close CS2 first; image API charges apply.'})
    utility = utility if utility is not None else utility_report(match, p.id)
    utility_items = {}
    for item in utility.get('visual_comparisons', []):
        utility_items['utility:'+item['throw_id']] = item
        frames = [{'id': f"{item['throw_id']}:{i}", 'url': photo['url'], 'tick': photo['tick'],
                   'label': photo['role'], 'annotations': [], 'status': 'replay'}
                  for i,photo in enumerate(item['photos'])]
        candidates.append({'id': 'utility:'+item['throw_id'], 'round': item['round'], 'kind': 'utility',
                           'title': item.get('title') or item['label'], 'text': item['coaching'],
                           'frames': frames, 'focus': 0, 'source': 'Your first-person replay',
                           'capture': None if frames else {'kind': 'utility', 'throw_id': item['throw_id']},
                           'priority': 19 if (item.get('recommendation') or {}).get('status') == 'adjust' else 16 if item.get('alternative') else 7,
                           'alternative': item.get('alternative'), 'note': item.get('comparison_note') or
                           'Replay frames show your throw. Tutorial photographs are separate practice references.',
                           'throw_id': item['throw_id'], 'recommendation': item.get('recommendation')})
    # Held utility can be a teaching moment even when no throw exists to capture.
    from .utility_decisions import throw_recommendation
    for row in utility.get('sequences', []):
        for card in row['cards']:
            if not card.get('held_before_contact') or card.get('throw_ids'):
                continue
            mid = f"utility-held:{row['id']}:{card['family']}"
            recommendation = throw_recommendation(card, row, None)
            candidates.append({'id': mid, 'round': row['round'], 'kind': 'utility',
                               'title': f"Plan your {card['label'].lower()} before contact",
                               'text': recommendation['observation'], 'recommendation': recommendation,
                               'alternative': held_practice_reference(card),
                               'frames': [], 'focus': 0, 'source': 'Recorded pre-contact inventory',
                               'capture': None, 'priority': 15, 'note': recommendation['scope']})
            utility_items[mid] = {'family': card['family'], 'label': card['label'], 'origin': row.get('place')}
    selected = choose_moments(candidates)
    signature = fingerprint(match)
    from .utility_examples import prepare_examples
    for moment in selected:
        if moment['id'] in utility_items:
            moment['examples'] = prepare_examples(signature, p.id, match.map_name, moment, utility_items[moment['id']])
            # Recommend another grenade only from this sequence's fresh inventory.
            moment['utility_alternatives'] = []
            for row in utility.get('sequences', []):
                related = (moment['id'].startswith(f"utility-held:{row['id']}:") or
                           any(moment.get('throw_id') in c.get('throw_ids', []) for c in row['cards']))
                if not related:
                    continue
                for card in row['cards']:
                    if not card.get('held_before_contact') or card['family'] == utility_items[moment['id']]['family']:
                        continue
                    advice = throw_recommendation(card, row, None)
                    alternative = {'id': f"{moment['id']}:instead:{card['family']}", 'round': row['round'],
                                   'text': advice['alternative'], 'recommendation': advice}
                    pictures = prepare_examples(signature, p.id, match.map_name, alternative,
                        {'family': card['family'], 'label': card['label'], 'origin': row.get('place')})
                    if pictures:
                        moment['utility_alternatives'].append({'label': card['label'], 'advice': advice['alternative'],
                            'observation': advice['observation'], 'benefit': advice['benefit'],
                            'image': pictures['images'][0], 'evidence_ids': advice['evidence_ids'],
                            'practice_reference': held_practice_reference(card),
                            'scope': 'Recorded in your inventory before contact. A conditional option to test; cover, reachability and timing need replay review.'})
    return {'version': 2, 'player_id': p.id, 'player': p.name, 'match_signature': signature,
            'moments': selected, 'candidate_count': len(candidates),
            'scope': 'Up to six coaching moments, spread across rounds. This is a shortlist, not a complete visual review.'}
