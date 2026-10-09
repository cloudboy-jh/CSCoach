"""Provider boundaries must preserve evidence contracts and credential isolation."""
import json
import pytest

from cs2story.writer import _send, model_key, generation_sections, REQUEST_LOG


@pytest.mark.parametrize('stop', ['end_turn', 'max_tokens'])
def test_claude_transport_preserves_schema_and_rejects_truncation(monkeypatch, stop):
    schema = {'type': 'array', 'minItems': 1, 'maxItems': 16, 'items': {'type': 'string'}}
    body = {'model': 'claude-sonnet-5-5', 'instructions': 'Cite facts.', 'input': 'evidence',
            'text': {'format': {'name': 'narrative_passages', 'schema': schema}}}
    def send(request, **kwargs):
        assert request.full_url == 'https://api.anthropic.com/v1/messages'
        assert request.get_header('X-api-key') == 'claude-test-key'
        assert request.get_header('Authorization') is None
        payload = json.loads(request.data)
        assert payload['system'] == 'Cite facts.'
        assert payload['messages'] == [{'role': 'user', 'content': 'evidence'}]
        assert payload['output_config']['format']['schema'] == {
            'type': 'array', 'minItems': 1, 'items': {'type': 'string'}}
        from io import BytesIO
        return BytesIO(json.dumps({'content': [{'type': 'text', 'text': '{}'}],
            'stop_reason': stop, 'usage': {'input_tokens': 12, 'output_tokens': 2}}).encode())
    monkeypatch.setattr('urllib.request.urlopen', send)
    log = []
    token = REQUEST_LOG.set(log)
    try:
        if stop == 'end_turn': assert _send(body, 'claude-test-key') == '{}'
        else:
            with pytest.raises(ValueError, match='incomplete'): _send(body, 'claude-test-key')
    finally: REQUEST_LOG.reset(token)
    assert schema['maxItems'] == 16
    assert log[0]['provider'] == 'Anthropic'
    assert 'claude-test-key' not in json.dumps(log)


def test_model_key_requires_correct_provider(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'openai-test')
    monkeypatch.delenv('ANTHROPIC_API_KEY', raising=False)
    assert model_key('gpt-6-luna') == 'openai-test'
    with pytest.raises(ValueError, match='ANTHROPIC_API_KEY'): model_key('claude-sonnet-5-5')


def test_compact_packet_preserves_facts_and_canonical_evidence(monkeypatch):
    source = {'life': {'kind': 'life', 'facts': [{'id': 'position', 'text': 'Observed at Ramp.',
        'tick': 12, 'phase': 'live', 'evidence_ids': ['s:opening']}], 'required_fact_ids': ['position']}}
    monkeypatch.setenv('CS2_LLM_PACKET', 'compact')
    compact = generation_sections(source)
    fact = compact['life']['facts'][0]
    assert fact == {'id': 'position', 'text': 'Observed at Ramp.', 'tick': 12, 'phase': 'live', 'position_sample': True}
    assert source['life']['facts'][0]['evidence_ids'] == ['s:opening']
    assert compact['life']['required_fact_ids'] == ['position']
    monkeypatch.setenv('CS2_LLM_PACKET', 'full')
    assert generation_sections(source) == source


def test_feedback_subset_does_not_change_recording_completeness():
    from cs2story.coach import validate_feedback
    section = {'kind': 'feedback', 'recording_complete': True, 'required_fact_ids': [],
        'facts': [{'id': 'match', 'text': 'This complete recording ends with round 18.', 'evidence_ids': ['m:context']}]}
    candidate = {'sentences': [
        {'text': 'Observed: This partial recording contains round 18.', 'phase': 'feedback', 'fact_ids': ['match']},
        {'text': 'Interpretation: Review the recorded scope.', 'phase': 'feedback', 'fact_ids': ['match']},
        {'text': 'Review question: What happened in the recorded round?', 'phase': 'feedback', 'fact_ids': ['match']}]}
    with pytest.raises(ValueError, match='complete recording'): validate_feedback(section, candidate)
