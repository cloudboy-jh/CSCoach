"""Checkpointed local reviews. Completed stages are never rerun on retry."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
import logging
from threading import Lock, Event
from time import time

from .review_store import ReviewStore
from .review_coaching import coaching, progress_metrics
from .match_stats import summarize
from .story import select

VERSION = 'guided_review_v1'
LABELS = {'coaching': 'Find your practice focus', 'moments': 'Prepare key moments', 'summary': 'Write your personal recap'}


def recorded_coaching(match, player, model):
    return {**coaching(match, player), 'metrics': progress_metrics(match, player)}


def recorded_moments(match, player, model):
    from .moments import key_moments
    return key_moments(match, player)


def personal_summary(match, player, model):
    from .story import build_story
    from .coach import enhance_feedback
    from .visual import load_visual, attach_visual
    report = build_story(match, player=player)
    visual = load_visual(match, player)
    if visual:
        attach_visual(report, visual)
    reviewed = enhance_feedback(report, model, overall_only=True)
    summary = next(e['player_summary'] for e in reviewed['feedback']['overall']
                   if e['subject_type'] == 'player' and e['subject_id'] == player)
    refs = {ref for item in summary['items'] for ref in item['evidence_ids']}
    return {'summary': summary, 'evidence': {ref: reviewed['evidence'][ref] for ref in refs}}


class ReviewService:
    def __init__(self, path, load_match, metadata, runners=None):
        self.store = ReviewStore(path)
        self.store.recover()
        self.load_match, self.metadata = load_match, metadata
        self.runners = runners or {'coaching': recorded_coaching, 'moments': recorded_moments, 'summary': personal_summary}
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='review')
        self.lock, self.stopping = Lock(), Event()
        self.active = set()

    def close(self):
        self.stopping.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def start(self, match_id, player, written=False, model=None):
        match = self.load_match(match_id)
        if match is None:
            raise LookupError('This match is unavailable. Import its demo again.')
        p = select(match, player=player)[0]
        # Include samples and parser output, not just filename or event IDs.
        signature = hashlib.sha256(match.model_dump_json(exclude={'source'}).encode()).hexdigest()
        key = hashlib.sha256(json.dumps([VERSION, signature, p.id, model], sort_keys=True).encode()).hexdigest()
        initial = {'version': VERSION, 'signature': signature, 'status': 'queued', 'model': model,
                   'match': self.metadata(match_id, match), 'player': p.name, 'game_mode': match.game_mode,
                   'synthetic': match.synthetic, 'complete_recording': match.complete,
                   'stages': {name: {'status': 'pending' if name != 'summary' or written else 'not_requested',
                                    'label': label, 'attempts': 0} for name, label in LABELS.items()},
                   'results': {'overview': summarize(match)}}
        with self.lock:
            review, created = self.store.create(key, match_id, p.id, match.map_name, initial)
            if not created and self.load_match(review['match_id']) is None:
                review['match_id'] = match_id
                review['match'] = self.metadata(match_id, match)
                review.pop('message', None)
                self.store.save(review)
            if written and review['stages']['summary']['status'] == 'not_requested':
                review['stages']['summary']['status'] = 'pending'
                self.store.save(review)
            if created or (written and review['stages']['summary']['status'] == 'pending'):
                self._schedule(review)
        return self.get(review['id'])

    def _schedule(self, review):
        if review['id'] in self.active:
            return
        if self.stopping.is_set():
            raise ValueError('The server is restarting. Try again in a moment.')
        if len(self.active) >= 8:
            review['status'] = 'interrupted'
            self.store.save(review)
            raise ValueError('Eight reviews are already queued. Your recorded overview is saved; retry when one finishes.')
        review['status'] = 'queued'
        self.store.save(review)
        self.active.add(review['id'])
        self.pool.submit(self._run, review['id'])

    def retry(self, rid, stage=None):
        with self.lock:
            review = self.store.get(rid)
            if not review:
                raise LookupError('Review not found.')
            if rid in self.active:
                return self.get(rid)
            if stage and stage not in LABELS:
                raise ValueError('Choose an existing review step.')
            for name, item in review['stages'].items():
                if (stage is None or stage == name) and item['status'] in {'failed', 'interrupted', 'pending'}:
                    item.update(status='pending', message='Waiting to continue.')
            self._schedule(review)
        return self.get(rid)

    def _run(self, rid):
        try:
            review = self.store.get(rid)
            match = self.load_match(review['match_id'])
            if match is None:
                with self.lock:
                    review['status'] = 'interrupted'
                    review['message'] = 'Original match data is unavailable. Import this demo again to restore it.'
                    self.store.save(review)
                    self.active.discard(rid)
                return
            while True:
                with self.lock:
                    review = self.store.get(rid)
                    pending = next((n for n in LABELS if review['stages'][n]['status'] == 'pending'), None)
                    if self.stopping.is_set() or pending is None:
                        review['status'] = ('interrupted' if self.stopping.is_set() else
                            'partial' if any(s['status'] == 'failed' for s in review['stages'].values()) else 'complete')
                        self.store.save(review)
                        self.active.discard(rid)
                        return
                    name = pending
                    stage = review['stages'][name]
                    started = time()
                    review['status'] = 'running'
                    stage.update(status='running', attempts=stage['attempts']+1, started=started, message=stage['label'])
                    self.store.save(review)
                try:
                    result = self.runners[name](match, review['player_id'], review['model'])
                    with self.lock:
                        review = self.store.get(rid)
                        review['results'][name] = result
                        review['stages'][name].update(status='complete', seconds=round(time()-started, 2), message='Ready')
                        self.store.save(review)
                except Exception:
                    logging.getLogger(__name__).exception('Review %s stage %s failed', rid, name)
                    with self.lock:
                        review = self.store.get(rid)
                        review['stages'][name].update(status='failed', seconds=round(time()-started, 2),
                            message='This step could not finish. Your other results are saved. Retry this step to continue.')
                        self.store.save(review)
        except Exception:
            logging.getLogger(__name__).exception('Review %s could not checkpoint', rid)
            with self.lock:
                self.active.discard(rid)

    def get(self, rid):
        review = self.store.get(rid)
        if not review:
            raise LookupError('Review not found.')
        review['feedback'] = self.store.feedback(rid)
        review['goal'] = self.store.goal(review['player_id'])
        if review['goal']:
            flagged = self.store.feedback(review['goal']['review_id'])
            review['goal']['disputed'] = any(f['card_id'] == review['goal']['card_id'] for f in flagged)
        review['comparison'] = self.compare(review)
        return review

    def compare(self, current):
        prior = next((r for r in self.store.history(current['player_id'], compact=True) if r['created'] < current['created']
                      and r['signature'] != current['signature'] and r['map'] == current['map']
                      and r['synthetic'] == current['synthetic'] and r['game_mode'] == current['game_mode']
                      and r['complete_recording'] and current['complete_recording']
                      and 'coaching' in r['results']), None)
        if not prior or 'coaching' not in current['results']:
            return {'available': False, 'message': 'Comparison needs two different complete matches for this player on the same map and mode.'}
        old, new = prior['results']['coaching']['metrics'], current['results']['coaching']['metrics']
        return {'available': True, 'previous_review': prior['id'], 'previous_created': prior['created'],
                'previous': old, 'current': new,
                'message': 'Compare recorded opportunities and coverage. These counts do not establish improvement or explain a win/loss.'}

    def flag(self, rid, card_id, reason, note):
        with self.lock:
            review = self.get(rid)
            cards = review['results'].get('coaching', {}).get('cards', [])
            if not any(c['id'] == card_id for c in cards):
                raise ValueError('Choose advice from this review.')
            if reason not in {'missing_context', 'wrong_observation', 'not_useful', 'resolved'}:
                raise ValueError('Choose a feedback reason.')
            self.store.flag(rid, card_id, reason, note)
            return self.get(rid)

    def set_goal(self, rid, card_id):
        with self.lock:
            review = self.get(rid)
            card = next((c for c in review['results'].get('coaching', {}).get('cards', []) if c['id'] == card_id), None)
            if not card:
                raise ValueError('Choose a practice focus from this review.')
            if any(f['card_id'] == card_id for f in review['feedback']):
                raise ValueError('This advice was flagged. Choose another focus while it is disputed.')
            old = self.store.goal(review['player_id'])
            if old and old['review_id'] == rid and old['card_id'] == card_id:
                return old
            goal = {'review_id': rid, 'card_id': card_id, 'title': card['drill']['title'],
                    'drill': deepcopy(card['drill']), 'kind': card['kind'], 'map': review['map'],
                    'started': time(), 'sessions': []}
            self.store.save_goal(review['player_id'], goal)
            return goal

    def log_practice(self, player, request_id, note, goal_review_id, goal_card_id):
        with self.lock:
            goal = self.store.goal(player)
            if not goal:
                raise ValueError('Choose a practice focus first.')
            if goal['review_id'] != goal_review_id or goal['card_id'] != goal_card_id:
                raise ValueError('Your practice focus changed. Refresh the review before logging a session.')
            if any(f['card_id'] == goal_card_id for f in self.store.feedback(goal_review_id)):
                raise ValueError('This practice focus was flagged. Choose another supported exercise.')
            if not any(s['id'] == request_id for s in goal['sessions']):
                goal['sessions'].append({'id': request_id, 'at': time(), 'note': note})
                goal['sessions'] = goal['sessions'][-100:]
                self.store.save_goal(player, goal)
            return goal
