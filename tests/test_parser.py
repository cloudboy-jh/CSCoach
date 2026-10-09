import json
from pathlib import Path

import pandas as pd
import pytest

from cs2story.parser import parse_demo
from cs2story.story import build_story


@pytest.mark.parametrize("synthesized", [False, True])
def test_parser_follows_team_swaps_and_caps_fatal_damage(match, monkeypatch, tmp_path, synthesized):
    match.rounds[0].events[0].data.update({"assistedflash": True, "attackerblind": False, "noscope": True})
    frames = {}
    for r in match.rounds:
        for kind, tick in [("round_start", r.start_tick), ("round_freeze_end", r.live_tick)]:
            frames.setdefault(kind, []).append({"tick": tick, "game_time": tick / 64,
                                                "total_rounds_played": r.number - 1, "is_warmup_period": False})
        for e in r.events:
            raw = {"tick": e.tick, "game_time": e.tick / 64, "total_rounds_played": r.number - 1,
                   "is_warmup_period": False, "weapon": e.weapon, "dmg_health": e.reported_damage,
                   "health": e.health, "headshot": e.headshot, **e.data}
            attacker_event = e.kind in {"player_death", "player_hurt", "player_blind"}
            for prefix, pid, side in [("attacker" if attacker_event else "user", e.actor, e.actor_side),
                                      ("user", e.target, e.target_side)] if attacker_event else [("user", e.actor, e.actor_side)]:
                raw[prefix + "_steamid"] = pid
                raw[prefix + "_team_num"] = side
                raw[prefix + "_name"] = next((p.name for p in match.players if p.id == pid), None)
            frames.setdefault(e.kind, []).append(raw)
    if synthesized:
        for row in frames['round_end']:
            row['winner'] = {2: 'T', 3: 'CT'}[row['winner']]
            row['reason'] = {1: 'bomb_exploded', 7: 'bomb_defused', 8: 't_killed', 9: 'ct_killed'}[row['reason']]
            row['total_rounds_played'] += 1
    class FakeParser:
        def __init__(self, path): pass
        def parse_header(self): return {"map_name": "de_mirage"}
        def list_game_events(self): return [k for k in frames if not synthesized or k not in {'round_start', 'round_end'}]
        def parse_events(self, wanted, **kw): return [(kind, pd.DataFrame(frames[kind])) for kind in wanted]
        def parse_ticks(self, wanted, **kw):
            assert {'pitch','yaw','velocity_X','looking_at_weapon','active_weapon_ammo'} <= set(wanted)
            for records in frames.values():
                for event in records:
                    assert {event['tick'],event['tick']-1,event['tick']-2} <= set(kw['ticks'])
            return pd.DataFrame([{"tick": s.tick, "steamid": s.player, "name": next(p.name for p in match.players if p.id == s.player),
                                  "team_num": s.side, "team_clan_name": "", "health": s.health,
                                  "is_alive": s.alive, "last_place_name": s.place,
                                  "active_weapon_name": s.weapon, "X": 0, "Y": 0, "Z": 0,
                                  "pitch":12.5,"yaw":-179.5,"velocity_X":3.0,"velocity_Y":4.0,"velocity_Z":0.0,
                                  "is_walking":False,"is_scoped":True,"is_airborne":False,"duck_amount":0.8,
                                  "active_weapon_ammo":7,"is_in_reload":None,"looking_at_weapon":True,"INSPECT":False}
                                 for r in match.rounds for s in r.samples])
    monkeypatch.setattr("demoparser2.DemoParser", FakeParser)
    path = tmp_path / "fake.dem"
    path.write_bytes(b"PBDEMS2\0")
    parsed = parse_demo(path)
    assert [r.number for r in parsed.rounds] == [1, 2]
    assert parsed.tick_rate == 64
    flagged = next(e for r in parsed.rounds for e in r.events if e.data.get("assistedflash") is True)
    assert flagged.data["attackerblind"] is False and flagged.data["noscope"] is True
    snapshot = parsed.rounds[0].samples[0]
    assert snapshot.velocity == (3,4,0) and snapshot.view_angles == (12.5,-179.5)
    assert snapshot.walking is False and snapshot.scoped is True and snapshot.airborne is False
    assert snapshot.ammo_clip == 7 and snapshot.reloading is None
    assert snapshot.inspecting_weapon is True and snapshot.inspect_pressed is False
    assert parsed.rounds[1].side_teams == {"2": "B", "3": "A"}
    assert next(p for p in parsed.players if p.id == "1").team == "A"
    hit = next(e for e in parsed.rounds[0].events if e.tick == 2300 and e.kind == "player_hurt")
    assert hit.reported_damage == 105 and hit.damage == 70
    assert build_story(parsed, player="1")["stats"][0]["damage"] == 200


@pytest.mark.integration
def test_actual_cs2_demo():
    path = Path(__file__).resolve().parent.parent / "data" / "public-test.dem"
    if not path.exists():
        pytest.skip("Run scripts/download_test_demo.py to fetch the public fixture")
    match = parse_demo(path)
    assert match.map_name == "de_mirage"
    assert match.tick_rate == 64
    assert len(match.players) == 10
    assert len(match.rounds) == 10
    assert sum(r.live_tick is not None for r in match.rounds) == 9
    assert match.complete
    report = build_story(match, player="NIGHTSOUL")
    stats = report["stats"][0]
    assert (stats["kills"], stats["deaths"], stats["assists"]) == (10, 5, 1)
    assert any(f["phase"] == "post_round" for r in report["rounds"] for l in r["lives"] for f in l["facts"])
    assert "surrender" in report["rounds"][-1]["context"]
    assert not report["rounds"][-1]["lives"]
    assert all(f["evidence_ids"] and all(i in report["evidence"] for i in f["evidence_ids"])
               for r in report["rounds"] for l in r["lives"] for f in l["facts"])


@pytest.mark.integration
def test_professional_hltv_demo():
    path = Path(__file__).resolve().parent.parent / 'data/vitality-vs-spirit-m2-nuke.dem'
    if not path.exists():
        pytest.skip('Run scripts/download_hltv_fixture.py for the pinned professional fixture')
    import hashlib
    from collections import Counter
    from cs2story.analysis import attach_context
    with path.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == '679efc6ae7d750e98124149ce5462956d7694b1c0936a655621475c7ed864136'
    match = parse_demo(path)
    assert match.complete and not match.synthetic
    assert match.map_name == 'de_nuke' and match.tick_rate == 64
    assert len(match.players) == 10
    assert [r.number for r in match.rounds] == list(range(1, 19))
    assert Counter(match.teams[r.winner] for r in match.rounds) == {'Team Vitality': 13, 'Team Spirit': 5}
    assert match.rounds[11].side_teams != match.rounds[12].side_teams
    context = json.loads((path.parent.parent / 'examples/contexts/katowice-2025-nuke.json').read_text())
    attach_context(match, context)
    report = build_story(match, player='ZywOo')
    first = report['rounds'][0]['lives'][0]
    assert match.sample_seconds == 0.25 and match.extraction['event_anchored']
    state = next(s for s in match.rounds[0].samples if s.player == first['player_id'] and s.tick == 2696)
    assert state.view_angles is not None and state.velocity is not None and state.ammo_clip is not None
    trace = [json.loads(f['text']) for f in first['trace_facts'] if f['kind'] == 'combat_exchange']
    sh1ro = [e for group in trace for e in group['events'] if e.get('target',{}).get('name') == 'sh1ro' and e['kind'] == 'player_hurt']
    assert [e['health_removed'] for e in sh1ro] == [96,4]
    assert sh1ro[-1]['target_health_after'] == 0
    assert all(ref in report['evidence'] for f in first['trace_facts'] for ref in f['evidence_ids'])
    stats = report['stats'][0]
    assert (stats['kills'], stats['deaths'], stats['assists'], stats['headshots']) == (26, 6, 1, 9)
    assert stats['damage'] / 18 == 127.0
    assert report['rounds'][-1]['lives'][0]['stats']['kills'] == 4
    assert all(i in report['evidence'] for entry in report['feedback']['rounds'] + report['feedback']['overall'] for fact in entry['analysis_facts'] for i in fact['evidence_ids'])
