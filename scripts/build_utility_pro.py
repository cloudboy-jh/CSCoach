"""Build/extend the bundled pro corpus from a hash-verified demo and normalized extraction."""
import argparse
import hashlib
import json
from pathlib import Path

from cs2story.models import Match
from cs2story.analysis import attach_context
from cs2story.utility_pro import extract_pro_examples


def build(match, context, demo_hash, source_id, title, played_on):
    if match.synthetic or not match.complete:
        raise ValueError('Professional corpus requires a complete, nonsynthetic recording')
    if not demo_hash or demo_hash != context.get('demo_sha256') or demo_hash != match.extraction.get('demo_sha256'):
        raise ValueError('Demo, extraction and source context hashes must agree')
    if 'grenade_thrown' not in match.extraction.get('available_events', []):
        raise ValueError('Native throw-event coverage is required')
    attach_context(match, context)
    source = {'id': source_id, 'title': title, 'played_on': played_on, 'checked_on': '2026-10-15',
              'map': match.map_name, 'rounds': len(match.rounds), 'demo_sha256': demo_hash,
              'demo_name': Path(match.source).name, 'source_url': context['source_url'],
              'demo_url': context['demo_source'], 'parser': match.extraction.get('parser'),
              'blind_events_available': 'player_blind' in match.extraction['available_events']}
    return source, extract_pro_examples(match, source_id)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('match', 'context', 'demo', 'id', 'title', 'played-on', 'out'):
        p.add_argument('--'+arg, required=True)
    a = p.parse_args()
    match = Match.model_validate_json(Path(a.match).read_text(encoding='utf-8'))
    with Path(a.demo).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    source, examples = build(match, json.loads(Path(a.context).read_text(encoding='utf-8')), digest, a.id, a.title, a.played_on)
    out = Path(a.out)
    db = json.loads(out.read_text(encoding='utf-8')) if out.exists() else {'version': 1, 'sources': [], 'examples': []}
    db['scope'] = ('A historical, limited professional-demo corpus, not a current-meta frequency or success benchmark. '
                   'Exact destinations, pop-flash execution, safe routes and tactical intent are not established. '
                   'No professional evidence is invented for uncovered maps. Source dates and extraction coverage accompany every example.')
    db['sources'] = [s for s in db['sources'] if s['id'] != a.id] + [source]
    db['examples'] = [e for e in db['examples'] if e['source_id'] != a.id] + examples
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(db, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f"Stored {len(examples)} verified releases; {len(db['sources'])} source match(es).")


if __name__ == '__main__':
    main()
