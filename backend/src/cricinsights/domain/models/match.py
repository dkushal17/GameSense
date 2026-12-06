"""Matches, teams, playing XIs and toss."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.models.player import Player
from cricinsights.domain.models.venue import Venue


class MatchFormat(StrEnum):
    T20 = "T20"


class MatchStatus(StrEnum):
    UPCOMING = "upcoming"
    LIVE = "live"
    COMPLETED = "completed"


class TossDecision(StrEnum):
    BAT = "bat"
    FIELD = "field"


@dataclass(frozen=True, slots=True)
class Team:
    id: str
    name: str
    short_name: str

    def __post_init__(self) -> None:
        if not self.id or not self.name.strip() or not self.short_name.strip():
            raise InvalidModelError("team needs an id, name and short name")


@dataclass(frozen=True, slots=True)
class LineupEntry:
    player: Player
    batting_order: int
    is_captain: bool = False
    is_keeper: bool = False

    def __post_init__(self) -> None:
        if self.batting_order < 1:
            raise InvalidModelError(f"batting order starts at 1: {self.batting_order}")


@dataclass(frozen=True, slots=True)
class TeamSheet:
    """A team and its playing squad for one match, in batting order."""

    team: Team
    players: tuple[LineupEntry, ...]

    def __post_init__(self) -> None:
        ids = [entry.player.id for entry in self.players]
        if len(ids) != len(set(ids)):
            raise InvalidModelError(f"duplicate player in {self.team.name} lineup")
        orders = [entry.batting_order for entry in self.players]
        if len(orders) != len(set(orders)):
            raise InvalidModelError(f"duplicate batting order in {self.team.name} lineup")
        if sum(entry.is_captain for entry in self.players) > 1:
            raise InvalidModelError(f"{self.team.name} has more than one captain")

    def batting_order(self) -> tuple[Player, ...]:
        return tuple(e.player for e in sorted(self.players, key=lambda e: e.batting_order))


@dataclass(frozen=True, slots=True)
class Toss:
    winner_team_id: str
    decision: TossDecision


@dataclass(frozen=True, slots=True)
class Match:
    id: str
    format: MatchFormat
    home: TeamSheet
    away: TeamSheet
    venue: Venue
    start_time: datetime
    status: MatchStatus
    toss: Toss | None = None
    series_name: str | None = None
    umpires: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.home.team.id == self.away.team.id:
            raise InvalidModelError("a match needs two different teams")
        if self.toss is not None and self.toss.winner_team_id not in self.team_ids:
            raise InvalidModelError("toss winner must be one of the two teams")
        if self.start_time.tzinfo is None:
            raise InvalidModelError("start_time must be timezone-aware")

    @property
    def team_ids(self) -> tuple[str, str]:
        return (self.home.team.id, self.away.team.id)

    def sheet_for(self, team_id: str) -> TeamSheet:
        for sheet in (self.home, self.away):
            if sheet.team.id == team_id:
                return sheet
        raise InvalidModelError(f"team {team_id} is not playing in match {self.id}")

    def opponent_of(self, team_id: str) -> TeamSheet:
        self.sheet_for(team_id)
        return self.away if self.home.team.id == team_id else self.home
