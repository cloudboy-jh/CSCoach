"""Paid, reproducible model comparison on a normalized real demo; no editorial edits."""
import argparse
import hashlib
import copy
import json
import os
import time
from pathlib import Path

from cs2story.cli import load
from cs2story.analysis import attach_context
from cs2story.story import build_story, markdown
from cs2story.writer import rewrite_report
from cs2story.coach import enhance_feedback

# Standard text-token rates checked in official model pages, 2026-10-01.
RATES = {'gpt-5.4': (2.5, 15), 'gpt-6.1-sol': (2, 10), 'gpt-6-luna': (.1, .5), 'claude-sonnet-5-5': (2, 10)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input')
    p.add_argument('--context')
    p.add_argument('--player', required=True)
    p.add_argument('--models', nargs='+', default=['gpt-5.4', 'gpt-6-luna', 'gpt-6.1-sol'])
    p.add_argument('--rounds', nargs='+', type=int, default=[1, 13, 18])
    p.add_argument('--out', default='output/model-evaluation')
    p.add_argument('--full', action='store_true')
    p.add_argument('--feedback-only', action='store_true', help='Evaluate analyst and reviewer using the local factual narrative')
    p.add_argument('--writer-checkpoint', help='Reuse a generated writer checkpoint and run fresh analysis; no replacement narrative')
    p.add_argument('--analyst-model')
    p.add_argument('--review-model')
    p.add_argument('--packet', help='Reuse an exact frozen packet from an earlier comparison')
    p.add_argument('--packet-mode', choices=['compact', 'full'])
    p.add_argument('--writer-effort')
    p.add_argument('--analyst-effort')
    p.add_argument('--review-effort')
    p.add_argument('--max-output-tokens', type=int)
    args = p.parse_args()
    if args.packet_mode: os.environ['CS2_LLM_PACKET'] = args.packet_mode
    for role in ['writer', 'analyst', 'review']:
        effort = getattr(args, role + '_effort')
        if effort:
            for provider in ['OPENAI', 'ANTHROPIC']: os.environ[provider + '_' + role.upper() + '_EFFORT'] = effort
        if args.max_output_tokens is not None:
            os.environ['CS2_' + role.upper() + '_MAX_OUTPUT_TOKENS'] = str(args.max_output_tokens)
    match = load(args.input)
    if args.context: attach_context(match, json.loads(Path(args.context).read_text()))
    report = build_story(match, player=args.player, detail='compact')
    if not args.full:
        report['rounds'] = [r for r in report['rounds'] if r['round'] in args.rounds]
        report['feedback']['rounds'] = [r for r in report['feedback']['rounds'] if r['round'] in args.rounds]
    if args.packet: report = json.loads(Path(args.packet).read_text())
    dest = Path(args.out)
    dest.mkdir(parents=True, exist_ok=True)
    packet = json.dumps(report, ensure_ascii=False, sort_keys=True).encode()
    (dest / 'packet.json').write_bytes(packet)
    manifest = {'packet_sha256': hashlib.sha256(packet).hexdigest(), 'packet_mode': os.environ.get('CS2_LLM_PACKET', 'compact'),
                'source': match.source, 'map': match.map_name, 'complete': match.complete,
                'player': args.player, 'tested_rounds': [r['round'] for r in report['rounds']],
                'scope': 'Complete map overview/overall feedback; selected round scenes and feedback unless --full',
                'feedback_only': args.feedback_only,
                'results': []}
    for model in args.models:
        # The same generator and reviewer for each candidate avoids a changing judge.
        # This is an advisory check, not an independent ground-truth evaluation.
        for role, candidate in [('WRITER', model), ('ANALYST', args.analyst_model or model), ('REVIEW', args.review_model or model)]: os.environ['OPENAI_' + role + '_MODEL'] = candidate
        os.environ['OPENAI_TRACE_REQUESTS'] = '1'
        started = time.monotonic()
        try:
            result = json.loads(Path(args.writer_checkpoint).read_text()) if args.writer_checkpoint else copy.deepcopy(report) if args.feedback_only else rewrite_report(copy.deepcopy(report), model)
            if args.writer_checkpoint and (result.get('presentation_version') != 2
                    or not result.get('opening_narrative') or not result.get('conclusion_narrative')
                    or not all(s.get('team_narrative') for s in result['rounds']) or result['map'] != report['map']
                    or result['stats'] != report['stats'] or result['evidence'] != report['evidence']):
                raise ValueError('Writer checkpoint does not match this selection and canonical evidence')
            (dest / (model + '-writer-checkpoint.json')).write_text(json.dumps(result, ensure_ascii=False))
            result = enhance_feedback(result, args.analyst_model or model)
            requests = result.get('model_requests', [])
            inp = sum(r['usage'].get('input_tokens', 0) for r in requests)
            out = sum(r['usage'].get('output_tokens', 0) for r in requests)
            rates = RATES.get(model)
            row = {'model': model, 'seconds': round(time.monotonic()-started, 2),
                'analyst_model': args.analyst_model or model, 'review_model': args.review_model or model,
                'writer_accepted': result.get('writer_review', {}).get('accepted_groups', 0),
                'writer_fallback': result.get('writer_review', {}).get('fallback_sections', []),
                'feedback_accepted': result['feedback']['model_review']['accepted_sections'],
                'feedback_fallback': result['feedback']['model_review']['fallback_sections'],
                'requests': len(requests), 'input_tokens': inp, 'output_tokens': out,
                'uncached_text_cost_estimate_usd': round(sum((r['usage'].get('input_tokens', 0)*RATES[r['model']][0] + r['usage'].get('output_tokens', 0)*RATES[r['model']][1])/1e6 for r in requests), 4) if all(r['model'] in RATES for r in requests) else None}
            (dest / (model + '.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2))
            (dest / (model + '.md')).write_text(markdown(result, citations=False, include_feedback=True))
        except ValueError as exc:
            row = {'model': model, 'error': str(exc), 'seconds': round(time.monotonic()-started, 2)}
        manifest['results'].append(row)
        (dest / 'results.json').write_text(json.dumps(manifest, indent=2))
        print(json.dumps(row), flush=True)


if __name__ == '__main__': main()
