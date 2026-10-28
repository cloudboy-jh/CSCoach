"""Create an explicitly synthetic browser fixture; never call a model service."""
import json
from pathlib import Path

from cs2story.models import Match, Event
from cs2story.story import build_story
from cs2story.coach import feedback_sections
from cs2story.player_summary import package_summary
from cs2story.presentation import validate_passage


def main():
    match = Match.model_validate_json(Path('examples/synthetic-match.json').read_text())
    first = match.rounds[0]
    first.events.append(Event(id='browser-throw', kind='grenade_thrown', tick=first.live_tick + 64,
                              actor='1', actor_side=2, weapon='hegrenade'))
    report = build_story(match, player='1')
    report['opening_narrative'] = []
    report['conclusion_narrative'] = []
    report['opening'] = 'This synthetic review checks the reading experience without a model request.'
    report['conclusion'] = 'Review the recorded timing and practise the next round with a clear utility plan.'
    entry = next(e for e in report['feedback']['overall'] if e['subject_type'] == 'player')
    sections, _ = feedback_sections([entry])
    section = sections['player:1']
    metric, practice = section['facts'][0]['id'], section['practice_plan'][0]['id']
    texts = [
        'Make small aim corrections a practice priority for the engagements recorded here.',
        'You contributed live damage and completed a bomb plant in this match.',
        'Practise 30 small corrections; target 24/30 first-shot head hits.',
        'Before similar objective attempts, check support and track whether you complete the plant.',
        'When teammates can cover, build on your objective contribution to give the team a post-plant position to defend.',
    ]
    rows = validate_passage(section, {'sentences': [{'text': text, 'phase': 'feedback',
        'fact_ids': [practice if i in (0, 2) else metric]} for i, text in enumerate(texts)]})
    entry['player_summary'] = package_summary(entry, section, rows, {})
    entry['narrative'] = rows
    for row in report['rounds']:
        row['team_narrative'] = []
        for life in row['lives']:
            life['narrative'] = [{'text': life['text'], 'phase': 'live', 'paragraph': 0,
                                  'fact_ids': [], 'evidence_ids': []}]
    output = Path('output/reader-validation')
    output.mkdir(parents=True, exist_ok=True)
    (output / 'report.json').write_text(json.dumps(report), encoding='utf-8')


if __name__ == '__main__':
    main()
