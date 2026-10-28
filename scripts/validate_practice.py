"""Reproduce mechanics analysis and optionally check coaching on a local demo.

Run from the project root. --coach makes paid model requests for one selected round.
"""
import argparse
import json
from pathlib import Path

from cs2story.models import Match
from cs2story.parser import parse_demo
from cs2story.story import build_story
from cs2story.movement import movement_report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('demo')
    parser.add_argument('--player', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--coach', action='store_true')
    parser.add_argument('--round', type=int, default=3)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cached = out / 'match.json'
    match = Match.model_validate_json(cached.read_text(encoding='utf-8')) if cached.exists() else parse_demo(args.demo)
    if not cached.exists(): cached.write_text(match.model_dump_json(), encoding='utf-8')
    local = movement_report(match, args.player)
    (out/'mechanics.json').write_text(json.dumps(local, ensure_ascii=False), encoding='utf-8')
    report = build_story(match, player=args.player)
    (out/'report.json').write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8')
    entries = [e for e in report['feedback']['rounds'] + report['feedback']['overall'] if e['subject_type']=='player']
    lines = ['# Mechanics practice review', '', match.source]
    for e in entries:
        lines += ['', '## '+('Overall' if e['round'] is None else f"Round {e['round']}")]
        for drill in e['mechanics_analysis']['practice_plan']:
            lines += ['', '### '+drill['title'], drill['reason'], '', drill['steps'], '', drill['target']]
    (out/'practice.md').write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps(local['entry']['mechanics_analysis']['coverage']), flush=True)
    if args.coach:
        from cs2story.coach import enhance_feedback
        report['rounds'] = [r for r in report['rounds'] if r['round']==args.round]
        report['feedback']['rounds'] = [e for e in entries if e['round']==args.round]
        report['feedback']['overall'] = []
        reviewed = enhance_feedback(report)
        (out/'coaching-check.json').write_text(json.dumps(reviewed, ensure_ascii=False), encoding='utf-8')
        print(json.dumps([e['text'] for e in reviewed['feedback']['rounds']]), flush=True)


if __name__ == '__main__':
    main()
