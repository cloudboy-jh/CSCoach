from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .models import Match
from .parser import parse_demo
from .story import build_story, markdown
from .config import load_environment


def load(path: str, sample_seconds=0.25) -> Match:
    p = Path(path)
    if p.suffix.lower() == ".json":
        return Match.model_validate_json(p.read_text(encoding="utf-8"))
    return parse_demo(p, sample_seconds)


def main():
    load_environment()
    parser = argparse.ArgumentParser(description="Turn one CS2 map demo into cinematic, factual writing")
    commands = parser.add_subparsers(dest="command", required=True)
    parse = commands.add_parser("parse", help="Normalize an extracted .dem to evidence JSON")
    parse.add_argument("demo")
    parse.add_argument("--out", required=True)
    parse.add_argument("--sample-seconds", type=float, default=0.25)
    roster = commands.add_parser("roster", help="List players and stable roster IDs")
    roster.add_argument("input")
    story = commands.add_parser("narrate", help="Export a player, team, or all players' narrative")
    story.add_argument("input")
    selection = story.add_mutually_exclusive_group()
    selection.add_argument("--player", help="Steam ID or exact display name")
    selection.add_argument("--team", help="Stable roster ID A/B or exact team name")
    story.add_argument("--detail", choices=["compact", "standard", "full"], default="standard")
    story.add_argument("--out", default="output/story.md")
    story.add_argument("--json-out", default="output/story.json")
    story.add_argument("--citations", action="store_true", help="Include evidence IDs inline in prose")
    story.add_argument("--feedback", action="store_true", help="Append performance review to the text export (always retained in JSON)")
    story.add_argument("--llm-feedback", action="store_true", help="Generate sourced model analysis and conditional coaching questions")
    story.add_argument("--analyst-model", default=None)
    story.add_argument("--context", help="Verified broadcast-context JSON; map, roster and result must match the demo")
    story.add_argument("--writer", choices=["local", "openai", "anthropic"], default="openai")
    story.add_argument("--model", default=os.environ.get("OPENAI_MODEL"))
    review = commands.add_parser('review', help='Explain a whole match from both rosters in compressed caster prose')
    review.add_argument('input')
    review.add_argument('--context')
    review.add_argument('--model', default=None)
    review.add_argument('--out', default='output/match-review/review.md')
    review.add_argument('--json-out', default='output/match-review/review.json')
    serve = commands.add_parser("serve", help="Open the local browser interface")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            import uvicorn
            uvicorn.run("cs2story.server:app", host="127.0.0.1", port=args.port)
            return
        match = load(args.demo if args.command == "parse" else args.input, getattr(args, "sample_seconds", 0.25))
        if args.command == "parse":
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(match.model_dump_json(indent=2), encoding="utf-8")
            print(f"Parsed {len(match.rounds)} round results and {len(match.players)} players → {out}")
        elif args.command == "roster":
            for t, label in match.teams.items():
                print(f"Team {t}: {label}")
                for p in match.players:
                    if p.team == t:
                        print(f"  {p.id}  {p.name}")
        elif args.command == 'review':
            if args.context:
                from .analysis import attach_context
                attach_context(match, json.loads(Path(args.context).read_text(encoding='utf-8')))
            from .match_review import generate_match_review, review_markdown
            result = generate_match_review(match, args.model)
            for dest, content in [(args.out,review_markdown(result)),(args.json_out,json.dumps(result,ensure_ascii=False))]:
                out=Path(dest);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(content,encoding='utf-8')
            print(f'Wrote {args.out} and {args.json_out}')
        else:
            if args.context:
                from .analysis import attach_context
                attach_context(match, json.loads(Path(args.context).read_text(encoding='utf-8')))
            report = build_story(match, args.player, args.team, args.detail)
            if args.writer != "local":
                from .writer import rewrite_report
                report = rewrite_report(report, args.model or ('claude-sonnet-5-5' if args.writer == 'anthropic' else None))
            if args.llm_feedback:
                from .coach import enhance_feedback
                report = enhance_feedback(report, args.analyst_model)
            for dest, content in [(args.out, markdown(report, args.citations, args.feedback)), (args.json_out, json.dumps(report, ensure_ascii=False, indent=2))]:
                out = Path(dest)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(content, encoding="utf-8")
            print(f"Wrote {args.out} and {args.json_out}")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
