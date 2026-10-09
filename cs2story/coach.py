"""Natural performance review from reader dossiers and evidence; fail without replacement."""
import copy
import json
import os
import re

from .config import load_environment
from .narrative import schema_for, validate_section, passage_text
from .writer import _send, _review, role_model, model_key, model_provider, generation_sections, REQUEST_LOG, GenerationError, run_groups
from .insights import analyst_facts
from .knowledge import tactical_reference
from .presentation import COACHING, dossier, briefing_fact, validate_passage


def feedback_sections(entries, background=()):
    sections = {}
    destinations = {}
    for entry in entries:
        key = entry['subject_type'] + ':' + entry['subject_id']
        metric = {'id': 'metrics:' + key, **entry['observation']}
        sections[key] = {'kind': 'feedback', 'subject': entry['subject'],
                         'facts': [metric, *analyst_facts(entry), *background], 'required_fact_ids': [],
                         'insight_candidates': entry.get('insight_candidates', [])}
        destinations[key] = entry
    return sections, destinations


def validate_feedback(section, candidate):
    sentences = validate_passage(section, candidate) if section.get("contract_version") == 2 else validate_section(section, candidate)
    if section.get('recording_complete') and any(re.search(r'\b(?:partial|incomplete)\s+(?:recording|demo)\b', s['text'], re.I) for s in sentences):
        raise ValueError('Feedback contradicts the verified complete recording')
    if section.get("contract_version") == 2:
        return sentences
    labels = set()
    for sentence in sentences:
        label = sentence['text'].split(':', 1)[0]
        if label not in {'Observed', 'Interpretation', 'Review question'}:
            raise ValueError('Feedback needs explicit observation, interpretation and review-question labels')
        labels.add(label)
    if labels != {'Observed', 'Interpretation', 'Review question'}:
        raise ValueError('Feedback must separate observations, interpretation and a playback question')
    return sentences


def enhance_feedback(report, model=None):
    load_environment()
    output = copy.deepcopy(report)
    model = model or role_model('analyst')
    key = model_key(model)
    review = output['feedback']['model_review'] = {'accepted_sections': 0, 'rejections': [], 'fallback_sections': []}
    requests = []
    token = REQUEST_LOG.set(requests)
    try:
        groups = [[e for e in output['feedback']['rounds'] if e['round'] == scene['round']] for scene in output['rounds']]
        groups.append(output['feedback']['overall'])
        context = output['match_context']
        background = [{'id': 'feedback:match', 'text': 'Recorded map: ' + output['map'] + '. ' +
            (f"This complete recording ends with round {context['recorded_rounds'][-1]}. " if context.get('complete') else 'The recording is partial. ') +
            context.get('broadcast', {}).get('description', 'This recording covers one map; the series and event are unknown.'),
            'evidence_ids': ['m:context', *(['m:broadcast'] if context.get('broadcast') else [])]}]
        existing = output.setdefault('presentation_facts', [])
        for entries in groups:
            if entries:
                fact = briefing_fact(output, entries[0]['round'])
                if not any(f['id'] == fact['id'] for f in existing): existing.append(fact)
        def process_group(entries):
            review = {'accepted_sections': 0, 'rejections': [], 'fallback_sections': []}
            if not entries: return {'accepted_sections': 0, 'rejections': []}
            ready = [e for e in entries if e.get('narrative') and e.get('sentence_review')
                     and all(v.get('supported') is True for v in e['sentence_review'].values())]
            review['accepted_sections'] = len(ready)
            entries = [e for e in entries if e not in ready]
            if not entries: return review
            extra = [f for f in output['summary_facts'] if f['id'].startswith('arc:') or 'recorded round results' in f['text']] if entries[0]['round'] is None else []
            pending, destinations = feedback_sections(entries, [*background, *extra])
            reference = tactical_reference(context)
            output['knowledge_context'] = reference
            for section in pending.values():
                section['recording_complete'] = context.get('complete', False)
                section['tactical_reference'] = reference
                section['contract_version'] = 2
                section['reader_dossier'] = dossier(output, entries[0]['round'])
                fact = briefing_fact(output, entries[0]['round'])
                section['facts'].append(fact)
            repair = None
            correction_history = {}
            for attempt in range(3):
                if not pending: break
                payload = {'match_context': output['match_context'], 'sections': generation_sections(pending), 'revision': repair}
                try:
                    candidate = _send({'model': model, 'instructions': COACHING, 'store': False,
                        'input': json.dumps(payload, ensure_ascii=False), 'text': {'format': {
                            'type': 'json_schema', 'name': 'performance_feedback', 'strict': True,
                            'schema': schema_for(pending)}}}, key)
                    parsed = json.loads(candidate)
                except ValueError as exc:
                    parsed = None
                    candidate = str(exc)
                failures = {}
                for name, section in pending.items():
                    try:
                        if not isinstance(parsed, dict) or set(parsed) != set(pending):
                            raise ValueError('Feedback changed the requested subjects')
                        sentences = validate_feedback(section, parsed[name])
                        verdicts = _review(model, key, section, sentences)
                        destinations[name]['narrative'] = sentences
                        destinations[name]['text'] = passage_text(sentences)
                        destinations[name]['sentence_review'] = verdicts
                        review['accepted_sections'] += 1
                    except (ValueError, TypeError, AttributeError) as exc:
                        failures[name] = str(exc)
                        review['rejections'].append({'subject': name, 'round': destinations[name]['round'],
                            'attempt': attempt + 1, 'reason': str(exc), 'candidate': candidate})
                pending = {name: pending[name] for name in failures}
                for name, reason in failures.items():
                    history = correction_history.setdefault(name, [])
                    if reason not in history: history.append(reason)
                repair = {'problems': failures, 'previous_candidate': candidate,
                          'prior_problems': {name: correction_history[name] for name in pending},
                          'instruction': 'Correct the current problems while preserving earlier corrections. '
                                         'Keep factual claims supported and tactical review questions conditional.'}
            if pending:
                raise GenerationError('Performance analysis did not pass review; no report was published.',
                    {'stage': 'analyst', 'unresolved': list(pending), 'review': review, 'requests': requests})
            return review
        try:
            results = run_groups(groups, process_group, requests)
        except GenerationError as exc:
            output['model_requests'] = output.get('model_requests', []) + requests
            raise GenerationError(str(exc).split(' Diagnostics:')[0],
                {**exc.diagnostics, 'partial_report': output}) from None
        for result in results:
            review['accepted_sections'] += result['accepted_sections']
            review['rejections'].extend(result['rejections'])
        output['feedback']['writer'] = model_provider(model) + ' ' + model
        output['feedback']['method'] += ' Model analysis connects contributions to outcomes and gives conditional, specific review priorities; evidence and reviewer decisions are retained separately.'
        output['model_requests'] = output.get('model_requests', []) + requests
        return output
    finally:
        REQUEST_LOG.reset(token)
