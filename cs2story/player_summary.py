"""A concise, source-linked closing plan for one player's recorded match."""

FIELDS = (
    ('focus', 'Focus first'),
    ('strength', 'What you do well'),
    ('improve', 'How to improve'),
    ('consistency', 'Stay consistent'),
    ('build', 'Build on your strength'),
)
CONTRACT = 'player_summary_v1'


def is_player_overall(entry):
    return entry.get('subject_type') == 'player' and entry.get('round') is None


def validate_summary(rows):
    if len(rows) != len(FIELDS):
        raise ValueError('Player recap requires exactly five points: focus, strength, improvement, consistency, and building on the strength.')
    if any(len(row['text'].split()) > 35 for row in rows) or sum(len(row['text'].split()) for row in rows) > 120:
        raise ValueError('Keep the player recap short: at most 35 words per point and 120 words total.')
    if len({row['text'].strip().casefold() for row in rows}) != len(rows):
        raise ValueError('Each player recap point must serve its distinct purpose; do not duplicate points.')


def package_summary(entry, section, rows, verdicts):
    validate_summary(rows)
    cited = {fid for row in rows for fid in row['fact_ids']}
    return {'version': 1, 'subject_id': entry['subject_id'], 'subject': entry['subject'],
            'items': [{**row, 'key': key, 'label': label} for (key, label), row in zip(FIELDS, rows)],
            'facts': [f for f in section['facts'] if f['id'] in cited], 'sentence_review': verdicts}


def summary_markdown(summaries, citations=False):
    lines = []
    for summary in summaries:
        if not summary:
            continue
        lines += ['', '## ' + summary['subject'] + ' · Your next-match plan', '']
        for item in summary['items']:
            refs = ' [' + ', '.join(item['evidence_ids']) + ']' if citations else ''
            lines.append('- **' + item['label'] + ':** ' + item['text'] + refs)
    return '\n'.join(lines)
