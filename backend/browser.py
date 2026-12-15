"""Bounded browser event projection. Never import client-defined formulas."""

from collections import Counter, defaultdict
from typing import Annotated, Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from .replay import summarize

ID = Annotated[str, Field(pattern=r"^[0-9]{1,20}$")]
Tick = Annotated[int, Field(ge=0, le=10_000_000)]
Team = Annotated[int, Field(ge=0, le=3)]
Name = Annotated[str, Field(max_length=128)]


class Snapshot(NamedTuple):
    tick: Tick
    steamid: ID
    name: Name
    team_num: Team
    current_equip_value: Annotated[int, Field(ge=0, le=100000)] | None


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    event_name: Literal[
        "begin_new_match",
        "round_start",
        "round_freeze_end",
        "round_end",
        "cs_win_panel_match",
        "player_death",
        "player_hurt",
        "player_blind",
        "weapon_fire",
    ]
    tick: Tick
    is_warmup_period: bool
    winner: Literal[0, 1, 2, 3, "T", "CT", "Draw"] | None = None
    attacker_steamid: ID | None = None
    user_steamid: ID | None = None
    assister_steamid: ID | None = None
    attacker_team_num: Team | None = None
    user_team_num: Team | None = None
    weapon: str = Field("", max_length=40)
    assistedflash: bool = False
    headshot: bool = False
    health: int = Field(0, ge=0, le=1000)
    dmg_health: int = Field(0, ge=0, le=100000)
    blind_duration: float = Field(0, ge=0, le=60)


class Projection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-f0-9]{64}$")
    map: str = Field(min_length=1, max_length=100)
    snapshots: list[Snapshot] = Field(min_length=1, max_length=5000)
    events: list[Event] = Field(min_length=1, max_length=18000)

    def report(self):
        names = {
            row.steamid: row.name for row in self.snapshots if row.team_num in (2, 3)
        }
        counts = Counter(e.event_name for e in self.events)
        if (
            len(names) > 16
            or counts["player_death"] > 800
            or any(
                counts[k] > 160
                for k in ("round_start", "round_freeze_end", "round_end")
            )
        ):
            raise ValueError("Unsupported match")
        frames = defaultdict(list)
        for e in self.events:
            required = {
                "player_hurt": {"health", "dmg_health"},
                "player_death": {"headshot", "weapon"},
                "player_blind": {"blind_duration"},
                "weapon_fire": {"weapon"},
                "round_end": {"winner"},
            }.get(e.event_name, set())
            if not required <= e.model_fields_set:
                raise ValueError("Incomplete event")
            frames[e.event_name].append(e.model_dump())
        index = {(s.tick, s.steamid): s for s in self.snapshots}

        def snapshots(ticks):
            return [index[t, u] for t in ticks for u in names if (t, u) in index]

        return summarize(self.id, self.map, names, frames, snapshots)
