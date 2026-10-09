import copy
import json

import pytest

from cs2story.narrative import passage_text, validate_section
from cs2story.story import build_story, markdown
from cs2story.writer import _review


@pytest.fixture
def section():
    return {"kind": "life", "required_fact_ids": ["kill", "survival", "later"], "facts": [
        {"id": "kill", "text": "Vela eliminates Cipher with AK-47.", "tick": 20, "phase": "live", "evidence_ids": ["e:kill"]},
        {"id": "survival", "text": "Vela survives with 70 health.", "tick": 25, "phase": "live", "evidence_ids": ["s:end", "r:1"]},
        {"id": "later", "text": "After the round is decided, Nova kills Vela with HE grenade.", "tick": 30, "phase": "post_round", "evidence_ids": ["e:later"]}]}


def candidate():
    return {"sentences": [
        {"text": "Vela brings down Cipher with the AK-47 and survives the round with 70 health.", "phase": "live", "fact_ids": ["kill", "survival"]},
        {"text": "After the round is decided, Nova's HE grenade ends Vela's life.", "phase": "post_round", "fact_ids": ["later"]}]}


def test_synthesis_combines_facts_without_changing_timeline(section):
    original = copy.deepcopy(section)
    rows = validate_section(section, candidate())
    assert rows[0]["evidence_ids"] == ["e:kill", "s:end", "r:1"]
    assert "\n\nAfter the round is decided," in passage_text(rows)
    assert section == original


def test_duplicate_background_framing_is_omitted_from_life(section):
    section["facts"].append({"id": "result", "text": "Ember wins.", "background": True,
                             "phase": "context", "tick": 25, "evidence_ids": ["r:1"]})
    result = candidate()
    result["sentences"].insert(0, {"text": "Ember wins.", "phase": "live", "fact_ids": ["result"]})
    rows = validate_section(section, result)
    assert len(rows) == 2


@pytest.mark.parametrize("failure", ["unknown", "coverage", "numbers", "phase", "label", "order"])
def test_passage_validation_rejects_unsupported_structure(section, failure):
    result = candidate()
    if failure == "unknown": result["sentences"][0]["fact_ids"] += ["invented"]
    if failure == "coverage": result["sentences"] = result["sentences"][:1]
    if failure == "numbers": result["sentences"][0]["text"] = "Vela survives with 100 health."
    if failure == "phase": result["sentences"][0]["fact_ids"] += ["later"]
    if failure == "label": result["sentences"][1]["text"] = "Nova kills Vela with a grenade."
    if failure == "order": result["sentences"].reverse()
    with pytest.raises(ValueError): validate_section(section, result)


def test_semantic_review_rejects_unsupported_tactical_meaning(section, monkeypatch):
    def review(body, key):
        supplied = json.loads(body["input"])
        assert [f["id"] for f in supplied["sentences"][0]["cited_facts"]] == ["kill", "survival"]
        assert supplied["sentences"][0]["cited_facts"][1]["position_sample"] is True
        return json.dumps({"0": {"supported": False, "reason": "The kill does not establish site clearance."},
                           "1": {"supported": True, "reason": ""}})
    monkeypatch.setattr("cs2story.writer._send", review)
    sentences = validate_section(section, candidate())
    sentences[0]["text"] = "Vela's kill clears the site."
    with pytest.raises(ValueError, match="site clearance"):
        _review("test-model", "test-key", section, sentences)


def test_story_export_prefers_synthesis_and_keeps_feedback_optional(match):
    report = build_story(match, player="Vela")
    life = report["rounds"][0]["lives"][0]
    fact = life["facts"][0]
    life["narrative"] = [{"text": "A readable scene.", "phase": "live", "fact_ids": [fact["id"]], "evidence_ids": fact["evidence_ids"]}]
    output = markdown(report)
    assert "A readable scene." in output and "Performance review" not in output
    assert "Overall performance review" in markdown(report, include_feedback=True)


def test_repeated_citations_allow_anaphora_without_reversing_new_events(section):
    section['facts'].insert(1, {'id': 'kill2', 'text': 'Vela eliminates Nova with AK-47.',
                              'tick': 22, 'phase': 'live', 'evidence_ids': ['e:kill2']})
    result = candidate()
    result['sentences'] = [
        {'text': 'Vela eliminates Cipher with AK-47.', 'phase': 'live', 'fact_ids': ['kill']},
        {'text': 'Vela then eliminates Nova with AK-47.', 'phase': 'live', 'fact_ids': ['kill', 'kill2']},
        {'text': 'Vela survives with 70 health.', 'phase': 'live', 'fact_ids': ['survival']},
        result['sentences'][1]]
    assert len(validate_section(section, result)) == 4
    section['facts'].append({'id': 'late_reference', 'text': 'Vela eliminates Rook with AK-47.',
                             'tick': 21, 'phase': 'live', 'evidence_ids': ['e:kill3']})
    result['sentences'].insert(2, {'text': 'Vela eliminates Rook.', 'phase': 'live',
                                 'fact_ids': ['late_reference']})
    with pytest.raises(ValueError, match='chronology'): validate_section(section, result)


def test_numeric_formatting_is_not_a_new_quantity():
    from cs2story.narrative import _numbers
    assert _numbers('2,286 damage') == _numbers('2286 damage')
    assert not _numbers('M4A1-S and AK47')
