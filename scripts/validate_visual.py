"""Render and inspect the user's pilot; never treats a successful API call as quality proof."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from cs2story.models import Match
from cs2story.visual import analyse_visual, attach_visual
from cs2story.story import build_story

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--demo',required=True)
    cli.add_argument('--match',default='output/practice-validation/match.json')
    cli.add_argument('--player',default='mustbeinsane2')
    cli.add_argument('--rounds',type=int,nargs='+')
    cli.add_argument('--coach-round',type=int,help='Also make paid coaching/reviewer calls for this round and the overall review')
    args=cli.parse_args()
    m=Match.model_validate_json(Path(args.match).read_text(encoding='utf-8'))
    with Path(args.demo).open('rb') as f:m.extraction['demo_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    folder=Path('output/visual-validation');folder.mkdir(exist_ok=True,parents=True)
    (folder/'match.json').write_text(m.model_dump_json(),encoding='utf-8')
    result=analyse_visual(m,args.demo,args.player,rounds=args.rounds,
        progress=lambda **kw: print(json.dumps(kw),flush=True))
    (folder/'review.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    report=attach_visual(build_story(m,args.player),result)
    (folder/'report.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8')
    if args.coach_round:
        from cs2story.coach import enhance_feedback
        from cs2story.story import markdown
        report['rounds']=[r for r in report['rounds'] if r['round']==args.coach_round]
        report['feedback']['rounds']=[e for e in report['feedback']['rounds'] if e['round']==args.coach_round and e['subject_type']=='player']
        report['feedback']['overall']=[e for e in report['feedback']['overall'] if e['subject_type']=='player']
        reviewed=enhance_feedback(report)
        (folder/'coaching-check.json').write_text(json.dumps(reviewed,ensure_ascii=False),encoding='utf-8')
        (folder/'coaching-check.md').write_text(markdown(reviewed,include_feedback=True),encoding='utf-8')
        print(json.dumps({'coaching':[e['text'] for e in reviewed['feedback']['rounds']+reviewed['feedback']['overall']]}),flush=True)
    print(json.dumps({'reviewed':result['reviewed_windows'],'findings':[
        {'round':w['round'],'assessed':w['assessed_preparation_frames'],'findings':w['findings'],'reasons':w['unassessable_reasons']} for w in result['windows']]}),flush=True)
