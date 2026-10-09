import pytest

from cs2story.models import Event, Match
from cs2story.story import build_story, enemy, select


def test_live_survival_and_later_death_are_both_preserved(match):
    report = build_story(match, player="1", detail="full")
    life = report["rounds"][0]["lives"][0]
    assert life["status"] == "survived"
    assert life["end_tick"] == 2500
    assert "70 health remaining" in life["text"]
    assert any(f["phase"] == "post_round" and "ends Vela's life" in f["text"] for f in life["facts"])
    assert report["stats"][0]["deaths"] == 1
    assert report["stats"][0]["survived_live_rounds"] == 2


def test_after_death_utility_credit_is_not_live_action(match):
    report = build_story(match, player="Rook", detail="full")
    life = report["rounds"][0]["lives"][0]
    assert life["end_tick"] == 1800
    assert life["stats"]["kills"] == 0
    assert report["stats"][0]["kills"] == 2
    after = [f for f in life["facts"] if f["phase"] == "after_death"]
    assert after and all(f["tick"] > life["end_tick"] for f in after)
    assert "credited with eliminating Nova" in " ".join(f["text"] for f in after)


def test_team_selection_tracks_roster_across_side_swap(match):
    report = build_story(match, team="Ember")
    assert [p["player_id"] for p in report["stats"]] == ["1", "2"]
    assert "Terrorist side" in report["rounds"][0]["lives"][0]["text"]
    assert "Counter-Terrorist side" in report["rounds"][1]["lives"][0]["text"]


def test_enemy_damage_excludes_overkill_and_friendly_fire(match):
    r = match.rounds[0]
    r.events.append(Event(id="friendly-hit", tick=2200, kind="player_hurt", actor="1", target="2",
                          actor_side=2, target_side=2, damage=20, reported_damage=20, health=0))
    report = build_story(match, player="1")
    assert report["stats"][0]["damage"] == 200  # first victim 30+70, second victim 100
    assert sum(e.reported_damage for rr in match.rounds for e in rr.events if e.actor == "1" and e.kind == "player_hurt") == 255


def test_self_and_team_kills_are_not_enemy_eliminations():
    assert not enemy(Event(id="x", tick=1, kind="player_death", actor="1", target="1", actor_side=2, target_side=2))
    assert not enemy(Event(id="x", tick=1, kind="player_death", actor="1", target="2", actor_side=2, target_side=2))
    assert not enemy(Event(id="x", tick=1, kind="player_death", actor="1", target="2"))


def test_partial_recording_never_claims_survival(match):
    match.complete = False
    match.rounds[-1].end_tick = None
    match.rounds[-1].winner = None
    match.rounds[-1].reason = "Recording ends before the round result"
    report = build_story(match, player="1")
    assert report["rounds"][-1]["lives"][0]["status"] == "recording_ended"
    assert "recorded portion" in report["summary"]


def test_missing_round_end_sample_does_not_imply_survival(match):
    match.rounds[1].samples = [s for s in match.rounds[1].samples if s.tick != 7920]
    assert build_story(match, player="1")["rounds"][1]["lives"][0]["status"] == "unknown"


def test_surrender_without_live_start_has_no_player_life(match):
    match.rounds[1].live_tick = None
    match.rounds[1].reason = "Counter-Terrorists surrender"
    report = build_story(match, player="1")
    assert not report["rounds"][1]["lives"]
    assert "surrender" in report["summary"]


@pytest.mark.parametrize("detail", ["compact", "standard", "full"])
def test_every_narrative_beat_has_resolvable_evidence(match, detail):
    report = build_story(match, detail=detail)
    facts = report["summary_facts"] + [f for r in report["rounds"] for l in r["lives"] for f in l["facts"]]
    assert all(f["evidence_ids"] and all(i in report["evidence"] for i in f["evidence_ids"]) for f in facts)
    for r in report["rounds"]:
        for l in r["lives"]:
            live = [f["tick"] for f in l["facts"] if f["phase"] == "live"]
            assert live == sorted(live)
            assert all(l["start_tick"] <= t <= l["end_tick"] for t in live)


def test_smoke_location_is_not_the_throwers_current_location(match):
    match.rounds[0].events.append(Event(id="smoke-bloom", tick=2050, kind="smokegrenade_detonate", actor="1",
                                       actor_side=2, place="Palace", data={"x": 123, "y": 456, "z": 7}))
    report = build_story(match, player="1", detail="full")
    bloom = next(f for f in report["rounds"][0]["lives"][0]["facts"] if "smoke-bloom" in f["evidence_ids"])
    assert "Palace" not in bloom["text"]


def test_names_are_disambiguated_by_id(match):
    match.players[1].name = "Vela"
    with pytest.raises(ValueError, match="multiple players"):
        select(match, player="Vela")
    assert select(match, player="1")[0].id == "1"


def test_reference_validation_rejects_corrupt_normalized_data(match):
    data = match.model_dump()
    data["rounds"][0]["events"][0]["actor"] = "unknown-player"
    with pytest.raises(ValueError, match="unknown player"):
        Match.model_validate(data)
