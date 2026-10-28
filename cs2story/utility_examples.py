"""Pre-rendered practice diagrams, bound to a player's recorded utility context.

The diagrams deliberately use schematic geometry, never invented replay views.
"""
import hashlib
import json
from html import escape
from pathlib import Path
import tempfile
import textwrap

STORE = Path(__file__).resolve().parent.parent / 'output' / 'utility-examples'
VERSION = 1

LESSONS = {
    'smoke': ('Wait for coverage, then cross', 'Cross before the smoke covers the angle',
              'Let the smoke bloom; check gaps before moving.', 'An early crossing can leave the defender an angle.'),
    'flash': ('Call the pop, turn, then peek', 'Expose your team to the burst',
              'Coordinate the burst and have the rifle ready.', 'Looking into the pop can disrupt the entry or trade.'),
    'he': ('Clear teammates from the blast', 'Throw into a teammate’s path',
           'Check team spacing and test the landing first.', 'A teammate in the blast area risks friendly damage.'),
    'fire': ('Deny space with your team clear', 'Block your own team’s route',
             'Place the fire where it denies opposing space.', 'Fire across the entry route can delay your own team.'),
}


def _text(value, x, y, *, size=18, color='#c5d1d9', width=53):
    lines = textwrap.wrap(str(value), width=width) or ['']
    return ''.join(f'<text x="{x}" y="{y+i*(size+7)}" font-size="{size}" fill="{color}">{escape(line)}</text>'
                   for i, line in enumerate(lines))


def _diagram(context, good):
    family = context['family']
    title_good, title_bad, good_caption, bad_caption = LESSONS[family]
    accent = '#71e0b3' if good else '#ffa594'
    title, caption = (title_good, good_caption) if good else (title_bad, bad_caption)
    shapes = []
    def line(x1, y1, x2, y2, color, dashed=False):
        dash = 'stroke-dasharray="9 8"' if dashed else ''
        shapes.append(f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{color}" stroke-width="4" '
                      f'fill="none" {dash}/>')
    def person(x, y, label, color):
        shapes.append(f'<circle cx="{x}" cy="{y}" r="15" fill="{color}"/>')
        shapes.append(_text(label, x-30, y+38, size=14, color=color))
    # The arena is a teaching sketch, with no map-coordinate claims.
    shapes.append('<rect x="30" y="162" width="580" height="238" rx="18" fill="#172831"/>')
    shapes.append('<path d="M270 180 L270 245 M270 335 L270 380" stroke="#61717a" stroke-width="22"/>')
    person(105, 295, 'YOU', '#96caff')
    person(535, 220, 'OPPONENT', '#ffb89a')
    if family == 'smoke':
        line(535, 220, 340, 355, '#ffb89a', True)
        shapes.append(f'<ellipse cx="415" cy="285" rx="{70 if good else 28}" ry="{63 if good else 24}" '
                      'fill="#acbcc3" fill-opacity=".8"/>')
        line(125, 320, 340, 355, accent, True)
        shapes.append(_text('BLOOM → CROSS' if good else 'CROSSING TOO EARLY', 290, 385, size=14, color=accent))
    elif family == 'flash':
        person(310, 325, 'TEAM', '#96caff')
        line(320, 310, 265 if good else 420, 270 if good else 250, accent)
        shapes.append('<path d="M425 192 L435 225 L470 235 L435 245 L425 278 L415 245 L382 235 L415 225 Z" fill="#ffdf86"/>')
        line(450, 235, 515, 225, '#ffdf86', True)
        if not good:
            line(410, 255, 325, 315, '#ffdf86', True)
        shapes.append(_text('TURN → POP → PEEK' if good else 'TEAM FACES THE POP', 290, 385, size=14, color=accent))
    else:
        cx, cy = (465, 255) if good else (330, 320)
        person(305, 335, 'TEAM', '#96caff')
        shapes.append(f'<circle cx="{cx}" cy="{cy}" r="65" fill="{"#ffb75e" if family == "fire" else "#e7c36b"}" fill-opacity=".42" stroke="#ffbd6e" stroke-dasharray="7 5"/>')
        line(125, 285, cx-30, cy, accent, True)
        shapes.append(_text('TEAM CLEAR OF EFFECT' if good else 'TEAM IN EFFECT AREA', 290, 385, size=14, color=accent))
    footer = f"{context['map']} · Round {context['round']} · {context['label']}"
    place = context.get('place') or 'Recorded contact area unavailable'
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="540" viewBox="0 0 640 540" '
            'role="img" aria-labelledby="title desc">'
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(footer + ". " + caption)} '
            'Practice illustration; positions and effects are schematic.</desc>'
            '<rect width="640" height="540" rx="18" fill="#101c24"/><g font-family="Segoe UI, Arial, sans-serif">'
            + _text('GOOD EXAMPLE' if good else 'BAD EXAMPLE', 30, 35, size=14, color=accent)
            + _text(title, 30, 70, size=24, color='#f3f7f9', width=42)
            + _text(footer, 30, 123, size=15, width=66)
            + _text(place, 30, 147, size=14, width=72)
            + ''.join(shapes)
            + _text(caption, 30, 436, size=18, width=56)
            + _text('PRACTICE ILLUSTRATION · SCHEMATIC POSITIONS', 30, 515, size=13, color='#8fa4b1')
            + '</g></svg>')


def prepare_examples(signature, player, map_name, moment, item):
    """Write both images before returning URLs; identical requests reuse the files."""
    family = item.get('family')
    if family not in LESSONS:
        return None
    recommendation = moment.get('recommendation') or {}
    context = {'version': VERSION, 'match_signature': signature, 'player_id': player,
               'moment_id': moment['id'], 'round': moment['round'], 'map': map_name,
               'family': family, 'label': item['label'], 'place': item.get('origin'),
               'recommendation': recommendation}
    key = hashlib.sha256(json.dumps(context, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    folder = STORE / key
    folder.mkdir(parents=True, exist_ok=True)
    images = []
    for role in ('good', 'bad'):
        path = folder / f'{role}.svg'
        if not path.is_file():
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=folder, suffix='.tmp', delete=False) as tmp:
                tmp.write(_diagram(context, role == 'good'))
            Path(tmp.name).replace(path)
        images.append({'role': role, 'url': f'/api/utility/examples/{key}/{role}.svg',
                       'alt': f"Round {moment['round']} {item['label']}: " + LESSONS[family][0 if role == 'good' else 1]})
    return {'status': 'ready', 'kind': 'practice_illustration', 'images': images,
            'observation': recommendation.get('observation') or moment['text'],
            'application': recommendation.get('alternative') or moment['text'],
            'evidence_ids': recommendation.get('evidence_ids', []),
            'scope': 'Practice examples for this match’s utility context. Positions and effects are schematic; these pictures do not grade your actual throw.'}
