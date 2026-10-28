from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class Player(BaseModel):
    id: str
    name: str
    team: str


class Event(BaseModel):
    id: str
    tick: int
    kind: str
    actor: str | None = None
    target: str | None = None
    assister: str | None = None
    actor_side: int | None = None
    target_side: int | None = None
    place: str | None = None
    target_place: str | None = None
    weapon: str | None = None
    damage: int = 0
    reported_damage: int = 0
    health: int | None = None
    headshot: bool = False
    duration: float | None = None
    data: dict = Field(default_factory=dict)


class Sample(BaseModel):
    id: str
    tick: int
    player: str
    side: int
    alive: bool
    health: int | None = None
    place: str | None = None
    weapon: str | None = None
    xyz: tuple[float, float, float] | None = None
    velocity: tuple[float, float, float] | None = None
    view_angles: tuple[float, float] | None = None  # pitch, yaw; not a visibility ray
    duck_amount: float | None = None
    walking: bool | None = None
    scoped: bool | None = None
    airborne: bool | None = None
    move_type: int | None = None  # Source 2 MoveType_t; WALK=2, LADDER=9
    ammo_clip: int | None = None
    reloading: bool | None = None
    inspecting_weapon: bool | None = None
    inspect_pressed: bool | None = None
    balance: int | None = Field(default=None, ge=0)
    equipment_value: int | None = Field(default=None, ge=0)
    inventory: list[str] | None = None
    armor: int | None = Field(default=None, ge=0)
    helmet: bool | None = None
    defuse_kit: bool | None = None


class Round(BaseModel):
    number: int
    start_tick: int
    live_tick: int | None
    end_tick: int | None
    observed_until: int
    boundary_tick: int
    winner: str | None = None
    reason: str = "Recording ends before the round result"
    time_limit_seconds: int | None = Field(default=None, gt=0)
    side_teams: dict[str, str] = Field(default_factory=dict)
    events: list[Event] = Field(default_factory=list)
    samples: list[Sample] = Field(default_factory=list)
    # Dense shooting-window state, separate from the bounded narrative cadence.
    movement_samples: list[Sample] = Field(default_factory=list)


class Match(BaseModel):
    schema_version: int = 1
    source: str
    map_name: str
    game_type: str | None = None
    game_mode: str | None = None
    # Explicitly sourced broadcast context; never guessed from map names or players.
    broadcast_context: dict = Field(default_factory=dict)
    extraction: dict = Field(default_factory=dict)
    tick_rate: float = Field(gt=0)
    sample_seconds: float = Field(gt=0)
    complete: bool = False
    synthetic: bool = False
    players: list[Player]
    teams: dict[str, str]
    rounds: list[Round]
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_references(self):
        if self.schema_version != 1:
            raise ValueError("Unsupported normalized data version")
        ids = [p.id for p in self.players]
        if len(ids) != len(set(ids)):
            raise ValueError("Player IDs must be unique")
        known = set(ids)
        if len({r.number for r in self.rounds}) != len(self.rounds):
            raise ValueError('Round numbers must be unique')
        for p in self.players:
            if p.team not in self.teams:
                raise ValueError("Player references an unknown team")
        evidence_ids = set()
        for r in self.rounds:
            if not r.start_tick <= r.observed_until < r.boundary_tick:
                raise ValueError("Invalid round interval")
            if r.live_tick is not None and not r.start_tick <= r.live_tick <= r.observed_until:
                raise ValueError("Invalid live start")
            if r.end_tick is not None and not r.start_tick <= r.end_tick <= r.observed_until:
                raise ValueError("Invalid round end")
            for x in [*r.events, *r.samples, *r.movement_samples]:
                if x.id in evidence_ids:
                    raise ValueError("Evidence IDs must be unique")
                evidence_ids.add(x.id)
                if not r.start_tick <= x.tick < r.boundary_tick:
                    raise ValueError("Evidence outside its round")
            for e in r.events:
                if any(x is not None and x not in known for x in [e.actor, e.target, e.assister]):
                    raise ValueError("Event references an unknown player")
            if any(s.player not in known for s in [*r.samples, *r.movement_samples]):
                raise ValueError("Sample references an unknown player")
        if self.broadcast_context:
            from .analysis import attach_context
            attach_context(self, self.broadcast_context)
        return self
