import copy
import json
import re

import pytest

from cs2story.story import build_story, markdown
from cs2story.writer import rewrite_report, validate_rewrites


def test_context_tracks_map_objective_and_side_swap(match):
    report = build_story(match, team="A")
    assert report["match_context"]["game_type"] == "bomb_objective"
    assert "Palace" in report["match_context"]["observed_places"]
    assert "Ember on the Terrorist side" in report["rounds"][0]["context"]
    assert "Ember on the Counter-Terrorist side" in report["rounds"][1]["context"]
    assert "objective now centers" in report["rounds"][0]["context"]
    assert "queue and match format are unconfirmed" in report["summary"]


def test_map_prefix_does_not_establish_game_type(match):
    for r in match.rounds:
        r.events = [e for e in r.events if not e.kind.startswith("bomb_")]
    assert build_story(match)["match_context"]["game_type"] == "unknown"
    match.game_type = "custom"
    assert build_story(match)["match_context"]["game_type"] == "custom"


def test_feedback_separates_deferred_credit_and_post_round_death(match):
    report = build_story(match, team="A")
    rook = next(f for f in report["feedback"]["rounds"] if f["subject_id"] == "2" and f["subject_type"] == "player" and f["round"] == 1)
    vela = next(f for f in report["feedback"]["rounds"] if f["subject_id"] == "1" and f["subject_type"] == "player" and f["round"] == 1)
    assert rook["metrics"]["live"]["kills"] == 0
    assert rook["metrics"]["after_death"]["kills"] == 1
    assert vela["metrics"]["live"]["deaths"] == 0
    assert vela["metrics"]["post_round"]["deaths"] == 1
    team = next(f for f in report["feedback"]["overall"] if f["subject_type"] == "team")
    players = [f for f in report["feedback"]["overall"] if f["subject_type"] == "player"]
    for phase in team["metrics"]:
        for metric in team["metrics"][phase]:
            assert team["metrics"][phase][metric] == sum(f["metrics"][phase][metric] for f in players)
    assert "requires playback" in rook["review_prompt"]["label"]


def test_context_and_feedback_evidence_and_exports(match):
    report = build_story(match, player="1")
    facts = report["summary_facts"] + [f for r in report["rounds"] for f in r["context_facts"]]
    facts += [f["observation"] for f in report["feedback"]["rounds"] + report["feedback"]["overall"]]
    assert all(f["evidence_ids"] and all(i in report["evidence"] for i in f["evidence_ids"]) for f in facts)
    assert "Overall performance review" in markdown(report, include_feedback=True)
    assert "Post-round action" in markdown(report, include_feedback=True)


@pytest.mark.parametrize("label", ["After their death", "After the round is decided"])
def test_writer_preserves_event_phase_labels(label):
    with pytest.raises(ValueError, match="phase label"):
        validate_rewrites([{"id": "x", "text": label + ", Vela is credited with an elimination."}],
                          {"facts": [{"id": "x", "text": "Vela eliminates an opponent."}]})


def test_writer_rejects_sampled_position_becoming_movement():
    with pytest.raises(ValueError, match="movement"):
        validate_rewrites([{"id": "x", "text": "By 5.0 seconds, Vela is at Palace.", "evidence_ids": ["s:320:1"]}],
                          {"facts": [{"id": "x", "text": "By 5.0 seconds, Vela reaches Palace."}]})


@pytest.mark.parametrize("reject", [False, True])
def test_writer_receives_context_and_keeps_all_originals(match, monkeypatch, reject):
    monkeypatch.setenv('CS2_GENERATION_WORKERS', '1')
    report = build_story(match, player="1")
    original = copy.deepcopy(report)
    requests = []
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self):
            payload = json.loads(requests[-1].data)
            supplied = json.loads(payload["input"])
            if "match_context" in supplied: assert supplied["match_context"]["map"] == match.map_name
            assert payload["store"] is False
            if payload["text"]["format"]["name"] == "sentence_review":
                result = {row["index"]: {"supported": True, "reason": ""} for row in supplied["sentences"]}
                return json.dumps({"output": [{"content": [{"type": "output_text", "text": json.dumps(result)}]}]}).encode()
            sections = {}
            for name, section in supplied["sections"].items():
                rows = [{"text": re.sub(r"\b(?:At|By|at) \d+(?:\.\d+)? seconds,? ?", "", f["text"]), "fact_ids": [f["id"]], "phase": f["phase"] if section["kind"] == "life" else section["kind"]} for f in section["facts"] if not f.get("background") or section['kind'] == 'context' and not f['id'].startswith('brief:')]
                if section.get('scene_style') == 'player_trace':
                    rows = [{'text': 'The round context is established.', 'fact_ids': [fid], 'phase': 'live', 'paragraph': 1} for fid in section['required_fact_ids'] if fid.startswith('brief:')]
                    rows += [{'text': re.sub(r'\b(?:At|By|at) \d+(?:\.\d+)? seconds,? ?', '', f['text']), 'fact_ids':[f['id']], 'phase':f['phase'], 'paragraph':1}
                             for f in section['facts'] if f['id'] in section['required_fact_ids'] and not f.get('background')]
                if section["kind"] == "context": rows = rows[:1]
                if section['kind'] in {'opening', 'conclusion', 'team_round'}:
                    rows = [{'text': 'A supported reading passage.', 'fact_ids': section['required_fact_ids'], 'phase': section['kind']}]
                if reject: rows = rows[1:]
                sections[name] = {"sentences": rows}
            return json.dumps({"output": [{"content": [{"type": "output_text", "text": json.dumps(sections)}]}]}).encode()
    def request(req, **kwargs):
        requests.append(req)
        return Response()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen", request)
    if reject:
        from cs2story.writer import GenerationError
        with pytest.raises(GenerationError, match='no report was published') as exc:
            rewrite_report(report, 'test-model')
        assert report == original
        assert exc.value.diagnostics['unresolved'] == ['overview', 'opening', 'conclusion']
        assert len(exc.value.diagnostics['review']['rejected_groups']) == 9
        return
    result = rewrite_report(report, "test-model")
    generation = [req for req in requests if json.loads(req.data)["text"]["format"]["name"] == "narrative_passages"]
    assert len(generation) == (len(report["rounds"]) + 1) * (3 if reject else 1)
    facts = result["summary_facts"] + [f for r in result["rounds"] for f in r["context_facts"]] + [f for r in result["rounds"] for l in r["lives"] for f in l["facts"]]
    assert result["summary_facts"] == report["summary_facts"]
    assert all(a["facts"] == b["facts"] for ra, rb in zip(result["rounds"], report["rounds"]) for a, b in zip(ra["lives"], rb["lives"]))
    assert report == original
    assert result["feedback"] == report["feedback"]
    assert len(result["writer_review"]["rejected_groups"]) == (3 * (1 + sum(1 + len(r["lives"]) for r in report["rounds"])) if reject else 0)
    if reject:
        assert all(g["candidate"] and g["reason"] == "Narrative omits a required fact" for g in result["writer_review"]["rejected_groups"])
