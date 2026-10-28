"""Versioned coaching references, deliberately separate from observed demo facts."""
import json
import copy
from functools import lru_cache
from importlib.resources import files


@lru_cache(maxsize=1)
def _catalog():
    return json.loads(files('cs2story').joinpath('knowledge/reference.json').read_text(encoding='utf-8'))


def tactical_reference(context):
    catalog = _catalog()
    mode = context.get('game_mode', 'unknown')
    objective = context.get('game_type', 'unknown')
    map_name = context.get('map', 'unknown')
    rules = []
    for rule in catalog['principles']:
        scope = rule['scope']
        if scope.get('objectives') and objective not in scope['objectives']:
            continue
        if scope.get('modes') and mode not in scope['modes']:
            continue
        if scope.get('maps') and map_name not in scope['maps']:
            continue
        rules.append(copy.deepcopy(rule))
    source_ids = {sid for rule in rules for sid in rule['sources']}
    map_covered = any(rule['scope'].get('maps') for rule in rules)
    mode_covered = any(rule['scope'].get('modes') for rule in rules)
    return {'version': catalog['version'], 'reviewed_on': catalog['reviewed_on'],
            'purpose': 'Review criteria and hypotheses, not evidence of player actions or tactical grades.',
            'coverage': {'map': map_name, 'game_mode': mode, 'objective': objective,
                         'map_strategy': 'partial' if map_covered else 'uncovered',
                         'mode_strategy': 'partial' if mode_covered else 'uncovered',
                         'missing': ['map revision verification', 'visibility and occlusion',
                                     'teammate support opportunities', 'rank-matched benchmarks',
                                     'communication and intent']},
            'principles': rules,
            'sources': [copy.deepcopy(s) for s in catalog['sources'] if s['id'] in source_ids]}


def coverage_catalog():
    """Return a fresh copy: callers cannot modify the shared reference cache."""
    return json.loads(json.dumps(_catalog()['coverage_plan']))
