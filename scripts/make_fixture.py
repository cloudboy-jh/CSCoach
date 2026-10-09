"""A deliberately small two-player-per-team fixture; never presented as a real match."""
from pathlib import Path

from cs2story.models import Event, Match, Player, Round, Sample

players = [Player(id="1", name="Vela", team="A"), Player(id="2", name="Rook", team="A"),
           Player(id="3", name="Cipher", team="B"), Player(id="4", name="Nova", team="B")]


def sample(pid, tick, side, place, health=100, alive=True, weapon="ak47"):
    return Sample(id=f"s:{tick}:{pid}", tick=tick, player=pid, side=side, alive=alive,
                  health=health, place=place, weapon=weapon)


def event(eid, tick, kind, actor=None, target=None, a_side=None, t_side=None, **kw):
    return Event(id=eid, tick=tick, kind=kind, actor=actor, target=target,
                 actor_side=a_side, target_side=t_side, **kw)


r1 = Round(number=1, start_tick=800, live_tick=1000, end_tick=2500, observed_until=5499,
           boundary_tick=5500, winner="A", reason="Terrorists win", side_teams={"2": "A", "3": "B"},
           samples=[sample("1", 1000, 2, "TSpawn"), sample("2", 1000, 2, "TSpawn"),
                    sample("3", 1000, 3, "CTSpawn", weapon="m4a1"), sample("4", 1000, 3, "CTSpawn", weapon="awp"),
                    sample("1", 1300, 2, "Palace"), sample("1", 2000, 2, "BombsiteA"),
                    sample("1", 2500, 2, "BombsiteA", health=70), sample("2", 2500, 2, "Middle", health=0, alive=False),
                    sample("3", 2500, 3, "BombsiteA", health=0, alive=False), sample("4", 2500, 3, "Connector", health=0, alive=False)],
           events=[event("e:r1:nova-throw", 1700, "weapon_fire", "4", a_side=3, weapon="hegrenade", place="Connector"),
                   event("e:r1:rook-throw", 1750, "weapon_fire", "2", a_side=2, weapon="molotov", place="Middle"),
                   event("e:r1:rook-damage", 1800, "player_hurt", "3", "2", 3, 2, damage=100, reported_damage=130, health=0, weapon="m4a1"),
                   event("e:r1:rook-death", 1800, "player_death", "3", "2", 3, 2, weapon="m4a1", target_place="Middle"),
                   event("e:r1:smoke", 2000, "weapon_fire", "1", a_side=2, weapon="smokegrenade", place="BombsiteA"),
                   event("e:r1:hit-cipher", 2100, "player_hurt", "1", "3", 2, 3, damage=30, reported_damage=30, health=70, weapon="ak47"),
                   event("e:r1:vela-hurt", 2150, "player_hurt", "3", "1", 3, 2, damage=30, reported_damage=30, health=70, weapon="m4a1"),
                   event("e:r1:cipher-fatal-hit", 2300, "player_hurt", "1", "3", 2, 3, damage=70, reported_damage=105, health=0, weapon="ak47"),
                   event("e:r1:cipher-death", 2300, "player_death", "1", "3", 2, 3, weapon="ak47", headshot=True, place="BombsiteA"),
                   event("e:r1:plant", 2400, "bomb_planted", "1", a_side=2, place="BombsiteA"),
                   event("e:r1:fire-hit", 2500, "player_hurt", "2", "4", 2, 3, damage=100, reported_damage=100, health=0, weapon="inferno"),
                   event("e:r1:nova-death", 2500, "player_death", "2", "4", 2, 3, weapon="inferno", target_place="Connector"),
                   event("e:r1:end", 2500, "round_end", data={"winner": 2, "reason": 9}),
                   event("e:r1:post-hit", 2600, "player_hurt", "4", "1", 3, 2, damage=70, reported_damage=90, health=0, weapon="hegrenade"),
                   event("e:r1:post-death", 2600, "player_death", "4", "1", 3, 2, weapon="hegrenade", target_place="BombsiteA")])
r2 = Round(number=2, start_tick=5500, live_tick=6000, end_tick=7920, observed_until=8299,
           boundary_tick=8300, winner="A", reason="The bomb is defused", side_teams={"2": "B", "3": "A"},
           samples=[sample("1", 6000, 3, "CTSpawn", weapon="m4a1_silencer"), sample("2", 6000, 3, "CTSpawn"),
                    sample("3", 6000, 2, "TSpawn"), sample("4", 6000, 2, "TSpawn"),
                    sample("1", 6400, 3, "Connector"), sample("1", 7300, 3, "BombsiteA"),
                    sample("1", 7920, 3, "BombsiteA"), sample("2", 7920, 3, "Middle", 0, False),
                    sample("3", 7920, 2, "Middle", 0, False), sample("4", 7920, 2, "BombsiteA", 0, False)],
           events=[event("e:r2:cipher-hit", 6800, "player_hurt", "2", "3", 3, 2, damage=100, reported_damage=100, health=0, weapon="ak47"),
                   event("e:r2:cipher-death", 6800, "player_death", "2", "3", 3, 2, weapon="ak47"),
                   event("e:r2:plant", 7200, "bomb_planted", "4", a_side=2, place="BombsiteA"),
                   event("e:r2:rook-hit", 7400, "player_hurt", "4", "2", 2, 3, damage=100, reported_damage=100, health=0, weapon="awp"),
                   event("e:r2:rook-death", 7400, "player_death", "4", "2", 2, 3, weapon="awp"),
                   event("e:r2:nova-hit", 7500, "player_hurt", "1", "4", 3, 2, damage=100, reported_damage=100, health=0, weapon="m4a1_silencer"),
                   event("e:r2:nova-death", 7500, "player_death", "1", "4", 3, 2, weapon="m4a1_silencer", assister="2"),
                   event("e:r2:defuse-start", 7600, "bomb_begindefuse", "1", a_side=3, place="BombsiteA", data={"haskit": True}),
                   event("e:r2:defused", 7920, "bomb_defused", "1", a_side=3, place="BombsiteA"),
                   event("e:r2:end", 7920, "round_end", data={"winner": 3, "reason": 7})])
match = Match(source="synthetic-match.json", map_name="de_mirage", tick_rate=64, sample_seconds=1,
              complete=True, synthetic=True, players=players, teams={"A": "Ember", "B": "Glass"}, rounds=[r1, r2],
              warnings=["Synthetic two-versus-two fixture. The immediate side swap is intentional for testing; this is not a real match."])
if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "examples" / "synthetic-match.json"
    for dest in [out, out.parent.parent / "cs2story" / "static" / "sample-match.json"]:
        dest.write_text(match.model_dump_json(indent=2), encoding="utf-8")
    print(out)
