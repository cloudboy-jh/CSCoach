"""Local review checkpoints, history and player feedback. Single-server storage."""
from contextlib import contextmanager
import json
import sqlite3
from time import time
import uuid


class ReviewStore:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS reviews (
                    id TEXT PRIMARY KEY, cache_key TEXT UNIQUE NOT NULL,
                    match_id TEXT NOT NULL, player TEXT NOT NULL, map TEXT NOT NULL,
                    created REAL NOT NULL, updated REAL NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS feedback (
                    review_id TEXT NOT NULL, card_id TEXT NOT NULL, reason TEXT NOT NULL,
                    note TEXT NOT NULL, created REAL NOT NULL,
                    PRIMARY KEY(review_id,card_id));
                CREATE TABLE IF NOT EXISTS goals (
                    player TEXT PRIMARY KEY, review_id TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS reviews_player_created ON reviews(player,created);
            ''')

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, rid):
        with self.connection() as db:
            row = db.execute('SELECT payload FROM reviews WHERE id=?', (rid,)).fetchone()
            return json.loads(row[0]) if row else None

    def create(self, key, match_id, player, map_name, initial):
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT payload FROM reviews WHERE cache_key=?', (key,)).fetchone()
            if row:
                return json.loads(row[0]), False
            stamp = time()
            review = {'id': uuid.uuid4().hex, 'match_id': match_id, 'player_id': player,
                      'map': map_name, 'created': stamp, 'updated': stamp, **initial}
            db.execute('INSERT INTO reviews VALUES (?,?,?,?,?,?,?,?)',
                       (review['id'], key, match_id, player, map_name, stamp, stamp, json.dumps(review)))
            return review, True

    def save(self, review):
        review['updated'] = time()
        with self.connection() as db:
            db.execute('UPDATE reviews SET updated=?,payload=?,match_id=? WHERE id=?',
                       (review['updated'], json.dumps(review), review['match_id'], review['id']))

    def history(self, player=None, limit=100, compact=False):
        with self.connection() as db:
            projection = "json_remove(payload,'$.results.moments','$.results.summary','$.results.coaching.cards','$.match')" if compact else 'payload'
            rows = db.execute('SELECT ' + projection + ' FROM reviews ' + ('WHERE player=? ' if player else '') +
                              'ORDER BY created DESC LIMIT ?', ((player, limit) if player else (limit,)))
            return [json.loads(r[0]) for r in rows]

    def recover(self):
        with self.connection() as db:
            interrupted = [json.loads(row[0]) for row in db.execute(
                "SELECT payload FROM reviews WHERE json_extract(payload,'$.status') IN ('queued','running')")]
        for review in interrupted:
            if review['status'] in {'queued', 'running'}:
                review['status'] = 'interrupted'
                for stage in review['stages'].values():
                    if stage['status'] == 'running':
                        stage.update(status='interrupted', message='The server stopped. Retry to continue from saved results.')
                self.save(review)

    def feedback(self, rid):
        with self.connection() as db:
            return [dict(r) for r in db.execute('SELECT card_id,reason,note,created FROM feedback WHERE review_id=? AND reason != \'resolved\'', (rid,))]

    def flag(self, rid, card_id, reason, note):
        with self.connection() as db:
            db.execute('INSERT OR REPLACE INTO feedback VALUES (?,?,?,?,?)', (rid, card_id, reason, note, time()))

    def goal(self, player):
        with self.connection() as db:
            row = db.execute('SELECT payload FROM goals WHERE player=?', (player,)).fetchone()
            return json.loads(row[0]) if row else None

    def save_goal(self, player, goal):
        with self.connection() as db:
            db.execute('INSERT OR REPLACE INTO goals VALUES (?,?,?)', (player, goal['review_id'], json.dumps(goal)))
