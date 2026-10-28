"""Model-written stories from reader dossiers, with transactional generation and review."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import ssl
import time
from contextvars import ContextVar
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.request

import certifi

from .config import load_environment
from .presentation import WRITING, AUDIT, writer_groups, validate_passage

from .narrative import INSTRUCTIONS, schema_for, validate_section, passage_text, REVIEW_INSTRUCTIONS, review_schema

REQUEST_LOG = ContextVar('request_log', default=None)


class GenerationError(ValueError):
    def __init__(self, message, diagnostics):
        from pathlib import Path
        import uuid
        path = Path(__file__).resolve().parent.parent / 'output/generation-failures' / (uuid.uuid4().hex + '.json')
        self.message = message
        self.diagnostics = diagnostics
        self.diagnostics_path = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2), encoding='utf-8')
        except (OSError, UnicodeError) as exc:
            # Reporting a failed generation must not replace its original cause.
            super().__init__(message + f' Diagnostics could not be saved ({type(exc).__name__}).')
        else:
            self.diagnostics_path = str(path)
            super().__init__(message + ' Diagnostics: ' + str(path))


def run_groups(groups, work, log):
    workers = max(1, min(4, int(os.environ.get('CS2_GENERATION_WORKERS', '3'))))
    def run(group):
        token = REQUEST_LOG.set(log)
        try:
            return work(group)
        finally:
            REQUEST_LOG.reset(token)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(run, groups))


def model_provider(model):
    return 'Anthropic' if model.startswith('claude-') else 'OpenAI'


def model_key(model, fallback=None):
    name = 'ANTHROPIC_API_KEY' if model_provider(model) == 'Anthropic' else 'OPENAI_API_KEY'
    key = os.environ.get(name) or fallback
    if not key: raise ValueError(name + ' is required for ' + model)
    return key


def _anthropic_schema(schema):
    # Claude does not support maxItems; validate the original bound locally.
    if isinstance(schema, dict):
        return {k: _anthropic_schema(v) for k, v in schema.items() if k != 'maxItems'}
    if isinstance(schema, list): return [_anthropic_schema(v) for v in schema]
    return schema


def role_model(role, fallback=None):
    return os.environ.get('OPENAI_' + role.upper() + '_MODEL') or fallback or os.environ.get('OPENAI_MODEL') or 'gpt-6.1-sol'


def generation_sections(sections):
    """Send fact semantics and IDs; resolve verbose source IDs after generation."""
    if os.environ.get('CS2_LLM_PACKET', 'compact') == 'full': return copy.deepcopy(sections)
    output = copy.deepcopy(sections)
    for section in output.values():
        for fact in section['facts']:
            refs = fact.pop('evidence_ids', [])
            if any(ref.startswith('s:') for ref in refs): fact['position_sample'] = True
    return output


def validate_rewrites(original: list[dict], result: dict) -> dict[str, str]:
    rows = result.get("facts")
    if not isinstance(rows, list):
        raise ValueError("Writer did not return a facts array")
    expected = {f["id"]: f for f in original}
    rewrites = {}
    for item in rows:
        if not isinstance(item, dict):
            raise ValueError("Malformed writer fact")
        fid, text = item.get("id"), item.get("text")
        if fid not in expected or fid in rewrites:
            raise ValueError("Writer changed, duplicated, or invented a fact ID")
        if not isinstance(text, str) or not text.strip() or len(text) > 1200:
            raise ValueError("Writer returned empty or excessive prose")
        old_numbers = set(re.findall(r"\d+(?:\.\d+)?", expected[fid]["text"]))
        new_numbers = set(re.findall(r"\d+(?:\.\d+)?", text))
        if new_numbers != old_numbers:
            raise ValueError("Writer changed the explicit numbers in a fact")
        for label in ("After their death", "After the round is decided"):
            if label in expected[fid]["text"] and label not in text:
                raise ValueError("Writer removed an explicit event-phase label")
        if "observed" in expected[fid]["text"].lower() and "observed" not in text.lower():
            raise ValueError("Writer removed an observation qualifier")
        refs = expected[fid].get("evidence_ids", [])
        if refs and all(ref.startswith("s:") for ref in refs):
            if re.search(r"\b(arriv\w*|reach\w*|moves?|moved|moving|travel\w*|enters?|entered|entering|leaves?|left|leaving|rotat\w*|spawns|spawned|spawning|respawn\w*)\b", text, re.I):
                raise ValueError("Writer inferred movement or spawning from position samples")
        rewrites[fid] = text.strip()
    if set(rewrites) != set(expected):
        raise ValueError("Writer omitted facts")
    return rewrites


def _request(model, key, sections, context, repair=None, *, instructions=None):
    sections = generation_sections(sections)
    body = {"model": model, "instructions": instructions or (WRITING if any(s.get("contract_version") == 2 for s in sections.values()) else INSTRUCTIONS), "store": False,
            "input": json.dumps({"match_context": context, "sections": sections}, ensure_ascii=False),
            "text": {"format": {"type": "json_schema", "name": "narrative_passages", "strict": True,
                                "schema": schema_for(sections)}}}
    if repair: body["input"] = json.dumps({"match_context": context, "sections": sections, "revision": repair}, ensure_ascii=False)
    return _send(body, key)


def _send(body, key):
    body = copy.deepcopy(body)
    stage = body.get('text', {}).get('format', {}).get('name')
    role = 'vision' if stage == 'visual_detection' else 'review' if stage in {'sentence_review', 'article_review'} else 'analyst' if stage == 'performance_feedback' else 'writer'
    if str(body['model']).startswith(('gpt-5', 'gpt-6')):
        body['reasoning'] = {'effort': os.environ.get('OPENAI_' + role.upper() + '_EFFORT', 'medium')}
    body['max_output_tokens'] = int(os.environ.get('CS2_' + role.upper() + '_MAX_OUTPUT_TOKENS', '10000'))
    if body['max_output_tokens'] < 1: raise ValueError('Output token budget must be positive')
    started = time.monotonic()
    anthropic = model_provider(body['model']) == 'Anthropic'
    if anthropic:
        payload = {'model': body['model'], 'max_tokens': body['max_output_tokens'],
                   'system': body['instructions'], 'messages': [{'role': 'user', 'content': body['input']}],
                   'output_config': {'format': {'type': 'json_schema',
                       'schema': _anthropic_schema(body['text']['format']['schema'])}}}
        effort = os.environ.get('ANTHROPIC_' + role.upper() + '_EFFORT')
        if effort: payload['output_config']['effort'] = effort
        request = urllib.request.Request('https://api.anthropic.com/v1/messages', data=json.dumps(payload).encode(),
            headers={'x-api-key': key, 'anthropic-version': '2023-06-01', 'Content-Type': 'application/json'})
    else:
        request = urllib.request.Request("https://api.openai.com/v1/responses", data=json.dumps(body).encode(),
                                         headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        tls = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or certifi.where())
        with urllib.request.urlopen(request, timeout=int(os.environ.get("CS2_MODEL_TIMEOUT_SECONDS", "180")), context=tls) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        raise ValueError(f"Model request failed with HTTP {exc.code}; no generated report was published") from None
    except (urllib.error.URLError, TimeoutError):
        raise ValueError("Model request could not be completed; no generated report was published") from None
    parts = ([part['text'] for part in data.get('content', []) if part.get('type') == 'text'] if anthropic else
             [part["text"] for item in data.get("output", []) for part in item.get("content", []) if part.get("type") == "output_text"])
    log = REQUEST_LOG.get()
    if log is not None:
        log.append({'role': role, 'stage': stage, 'model': body['model'], 'reasoning': body.get('reasoning'),
                    'seconds': round(time.monotonic() - started, 2), 'usage': data.get('usage', {}),
                    'max_output_tokens': body['max_output_tokens'], 'packet_mode': os.environ.get('CS2_LLM_PACKET', 'compact'),
                    'input_bytes': len((body['input'] if isinstance(body['input'], str) else json.dumps(body['input'])).encode()), 'returned_model': data.get('model'),
                    'instruction_sha256': hashlib.sha256(body['instructions'].encode()).hexdigest(),
                    'effort': (os.environ.get('ANTHROPIC_' + role.upper() + '_EFFORT', 'provider_default') if anthropic else body.get('reasoning', {}).get('effort')),
                    'provider': model_provider(body['model']), 'status': data.get('stop_reason') if anthropic else data.get('status')})
    if os.environ.get('OPENAI_TRACE_REQUESTS') == '1':
        print(json.dumps({'model': body['model'], 'role': role,
                          'seconds': round(time.monotonic() - started, 2),
                          'usage': data.get('usage', {})}), flush=True)
    if data.get('status') == 'incomplete' or (anthropic and data.get('stop_reason') != 'end_turn'):
        raise ValueError('Model response was incomplete; increase output budget or reduce the evidence packet')
    if not parts: raise ValueError("Model returned no narrative text")
    return "".join(parts)


def _review(model, key, section, sentences):
    facts = {f["id"]: f for f in section["facts"]}
    rows = [{"index": str(i), "text": sentence["text"], "phase": sentence["phase"], "paragraph": sentence.get("paragraph"),
             "cited_facts": [{**{k: v for k, v in facts[fid].items() if k != 'evidence_ids'}, "position_sample": any(ref.startswith("s:") for ref in facts[fid]["evidence_ids"])} for fid in sentence["fact_ids"]]}
            for i, sentence in enumerate(sentences)]
    instructions = AUDIT if section.get("contract_version") == 2 else REVIEW_INSTRUCTIONS
    if section['kind'] == 'feedback' and section.get('contract_version') == 2:
        instructions += '\nFeedback entries are displayed as short standalone bullet points, not a prose paragraph. Do not require paragraph transitions, an introduction or a narrative recap. Check each bullet against its citations and the full subject/round or match context. Preserve conditional review questions and reject invented tactical diagnoses.'
        instructions += '\nPractice prescriptions contain suggested exercises and editorial goals, not observed match results. Accept direct practice instructions grounded in those facts without requiring playback first. Reject invented visible-threat, crosshair-height or aim-fault diagnoses from horizontal bearing geometry. When a practice plan is provided, require an actionable exercise with repetitions and a success target, not only a request to inspect playback.'
    if section['kind'] == 'feedback' and section.get('contract_version') != 2:
        instructions += '\nFor performance feedback, accept explicitly labelled Interpretation only when it follows directly from cited results. Review question is a conditional suggestion to inspect playback, not an assertion that a tactical mistake occurred. Reject invented positions, intent, available support, economy or counterfactual outcomes.'
        instructions += '\nThe tactical_reference supplies conditional review criteria, never evidence of an observed action. Accept an explicitly conditional playback question using applicable criteria, but reject claims that missing visibility, aim, support, map control or communication were observed. Respect uncovered map/mode coverage and principle exceptions.'
    if section.get('scene_style') == 'player_summary':
        instructions += '\nThese five closing points are, in order: one top focus, an evidenced strength, an actionable improvement for that focus, a routine to repeat the strength, and a conditional way to extend that same strength into team impact. Require all five functions and reject generic or disconnected advice. The consistency and extension points must refer to the strength in point 2. Check the selected subject and the full recorded match, not just highlights. Do not infer a stable skill or recurring flaw from isolated outcomes. If evidence is insufficient, accept an explicit limitation with conditional baseline practice instead of invented praise or a fault. Suggested tracking targets are future practice goals, not observed statistics or guarantees.'
    if section['kind'] == 'match_review':
        # Whole-article paragraphs often share supporting rounds. Send each fact
        # once in section_facts instead of repeating the complete round per paragraph.
        for row, sentence in zip(rows, sentences):
            row['cited_facts'] = [{'id': fid} for fid in sentence['fact_ids']]
        instructions += '\nFor this whole-match article, cited_facts contains ID references. Resolve each ID against section_facts, which contains the complete evidence semantics once. Audit every clause of every paragraph against that referenced material.'
        instructions += '\nThis is whole-match causal explanation in caster voice. Check the named winner/loser and both rosters, round-supported objective mechanisms, side changes and series scope. Tactical reference criteria are conditional background, never proof of map control, rotations, coordination, aim or economy management. Kill totals alone do not prove superiority. Do not certify luck or its absence from smoke/headshot flags or narrow survival; accept calibrated discussion of an observed volatile beat. Reject invented causal certainty, unsupported counts or tactical diagnoses, and a round-by-round/kill-feed catalogue in place of an explanation.'
    if section.get('scene_style') == 'match_closing':
        instructions += '\nThese are nine closing bullets following a reviewed article: three win reasons, three loss reasons, three improvement priorities. Audit their evidence and consistency. Lists need no introduction or paragraph transitions. Improvements are priorities, not guarantees or proof of unseen tactical defects. Reject unsupported remedies.'
    elif section['kind'] == 'match_review':
        instructions += '\nAlso read the entire assembled review in paragraph order as a CS2 player who has not seen this match. Each block displays as a bullet. Assess its explanation and relationships, not prose transitions. Reject disconnected fact montages, unexplained jumps between examples, repeated conclusions, a late roster/stat dump, or clipped fragments that make the explanation hard to follow. Prefer concise standalone points; retain the explanation and meaningful qualifications when shortening. Standard CS2 terms and callouts need no glossary. A chronological transition is acceptable when the reader understands how it develops the central explanation. For a coherence failure, identify the affected sentence index and give an actionable whole-passage revision reason. Do not require a forced chance disclaimer or a fixed quota of round examples.'
    reviewer = role_model('review')
    review_key = model_key(reviewer, key if model_provider(reviewer) == model_provider(model) else None)
    if section.get('scene_style') == 'match_review':
        instructions += '\nFor this stage, supported means factually supported. A separate mandatory reader review checks organization, repetition, readability, and explanatory depth. Do not mark a supported claim false solely for those editorial concerns. Continue to reject unsupported causal claims, ambiguous numeric scope, incorrect counts, or invented actions; every factual requirement above still applies.'
    candidate = _send({"model": reviewer, "instructions": instructions, "store": False,
        "input": json.dumps({"section_kind": section["kind"], "scene_style": section.get("scene_style"), "sentences": rows, "movement_method": section.get('movement_method'), "tactical_reference": section.get('tactical_reference'), "reader_dossier": section.get("reader_dossier"), "section_facts": generation_sections({"section": section})["section"]["facts"] if section.get("contract_version") == 2 else None}, ensure_ascii=False),
        "text": {"format": {"type": "json_schema", "name": "sentence_review", "strict": True,
                             "schema": review_schema(sentences)}}}, review_key)
    try:
        result = json.loads(candidate)
        if not isinstance(result, dict) or set(result) != {str(i) for i in range(len(sentences))}:
            raise ValueError("Semantic review did not cover every sentence")
        problems = []
        for i in range(len(sentences)):
            row = result[str(i)]
            if not isinstance(row, dict) or not isinstance(row.get("supported"), bool) or not isinstance(row.get("reason"), str):
                raise ValueError("Malformed semantic review")
            if not row["supported"]: problems.append(f"Sentence {i}: {row['reason']}")
        if problems: raise ValueError("Semantic review: " + "; ".join(problems))
    except (TypeError, KeyError, json.JSONDecodeError):
        raise ValueError("Malformed semantic review") from None
    return result


def _rewrite_report(report: dict, model: str | None = None, section_kinds=None, round_numbers=None) -> dict:
    """Synthesize prose without rewriting or removing any canonical facts."""
    load_environment()
    model = model or role_model('writer')
    key = model_key(model)
    output = copy.deepcopy(report)
    review = output["writer_review"] = {"rejected_groups": [], "accepted_groups": 0, "sentence_reviews": []}
    request_log = REQUEST_LOG.get()
    groups = writer_groups(output)
    if section_kinds is not None:
        groups = [({name: section for name, section in sections.items() if section['kind'] in section_kinds},
                   {name: target for name, target in destinations.items() if sections[name]['kind'] in section_kinds})
                  for sections, destinations in groups]
        groups = [group for group in groups if group[0]]
    if round_numbers is not None:
        groups = [group for group in groups if any(section.get('reader_dossier', {}).get('current_round', {}).get('round') in round_numbers for section in group[0].values() if section.get('reader_dossier', {}).get('current_round'))]
    def process_group(group):
        sections, destinations = group
        review = {"rejected_groups": [], "accepted_groups": 0, "sentence_reviews": []}
        pending = sections.copy()
        repair = None
        correction_history = {}
        for attempt in range(3):
            if not pending: break
            candidate = _request(model, key, pending, output["match_context"], repair)
            try: parsed = json.loads(candidate)
            except ValueError: parsed = None
            failures = {}
            for name, section in pending.items():
                try:
                    if not isinstance(parsed, dict) or set(parsed) != set(pending):
                        raise ValueError("Narrative changes the requested sections")
                    sentences = validate_passage(section, parsed[name])
                    verdicts = _review(model, key, section, sentences)
                except (ValueError, TypeError, AttributeError) as exc:
                    failures[name] = str(exc)
                    review["rejected_groups"].append({"section": name, "attempt": attempt + 1,
                        "fact_ids": [f["id"] for f in section["facts"]], "reason": str(exc), "candidate": candidate})
                    continue
                target, text_key, narrative_key = destinations[name]
                if section.get('scene_style'): target['scene_style'] = section['scene_style']
                target[narrative_key] = sentences
                target[text_key] = passage_text(sentences)
                review["accepted_groups"] += 1
                review["sentence_reviews"].append({"section": name, "fact_ids": [f["id"] for f in section["facts"]], "verdicts": verdicts})
            pending = {name: pending[name] for name in failures}
            for name, reason in failures.items():
                history = correction_history.setdefault(name, [])
                if reason not in history:
                    history.append(reason)
            repair = {"previous_candidate": candidate, "problems": failures,
                      "correction_history": {name: correction_history[name].copy() for name in pending},
                      "instruction": "Revise only the failed sections using supported facts. Resolve the latest problems and every earlier correction in correction_history; do not reintroduce removed filler or unsupported claims. Preserve supported content and citations while applying the requested edits. Word targets are not minimums: a short factual opening is complete when its available setup is stated. Never add metadata disclaimers or generic framing to fill space. Correct citation coverage and avoid unsupported inferences."}
        if pending:
            raise GenerationError('Narrative generation did not pass review; no report was published.',
                                  {'stage': 'writer', 'unresolved': list(pending), 'review': review, 'requests': request_log, 'sections': sections, 'match_context': output['match_context']})
        return review
    for result in run_groups(groups, process_group, request_log):
        review["accepted_groups"] += result["accepted_groups"]
        review["rejected_groups"].extend(result["rejected_groups"])
        review["sentence_reviews"].extend(result["sentence_reviews"])
    if section_kinds:
        prior = report.get('writer_review', {})
        review['accepted_groups'] += prior.get('accepted_groups', 0)
        review['rejected_groups'] = prior.get('rejected_groups', []) + review['rejected_groups']
        review['sentence_reviews'] = prior.get('sentence_reviews', []) + review['sentence_reviews']
    review["fallback_sections"] = []  # Historical manifest compatibility; never substituted.
    output["presentation_version"] = 2
    output["writer"] = f"{model_provider(model)} {model}; narrative synthesis; semantic review required"
    output['model_requests'] = request_log
    output["warnings"] = [*output["warnings"], "Model-written passages cite the unchanged fact timeline. Structural checks and an independent model review do not establish semantic accuracy; review the prose against its evidence."]
    return output


def rewrite_report(report: dict, model: str | None = None, *, section_kinds=None, round_numbers=None) -> dict:
    log = list(report.get('model_requests') or []) if section_kinds else []
    token = REQUEST_LOG.set(log)
    try:
        return _rewrite_report(report, model, section_kinds, round_numbers)
    finally:
        REQUEST_LOG.reset(token)
