"""Static facts about a match that are not ball events: teams, XIs, toss, officials, result."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.domain.models.match import Match


@dataclass(frozen=True, slots=True)
class InningsPlan:
    """Who bats in each innings, and the target when chasing."""

    innings_no: int
    batting_team_id: str
    bowling_team_id: str
    target: int | None = None


@dataclass(frozen=True, slots=True)
class ImpactSub:
    """An IPL impact player substitution, made before delivery ``seq``."""

    team_id: str
    player_in_id: str
    player_out_id: str
    seq: int
    innings_no: int
    over_no: int  # 0-based, as in the feed


@dataclass(frozen=True, slots=True)
class MatchRecord:
    match: Match
    innings: tuple[InningsPlan, ...]
    result: str | None = None
    start_time_known: bool = True
    # Where Field View placement comes from, if anywhere (e.g. "commentary", ADR 0009).
    placement_source: str | None = None
    impact_subs: tuple[ImpactSub, ...] = ()

    @property
    def names(self) -> dict[str, str]:
        """Player id -> display name, for both teams."""
        return {
            entry.player.id: entry.player.name
            for sheet in (self.match.home, self.match.away)
            for entry in sheet.players
        }

    def plan_for(self, innings_no: int) -> InningsPlan | None:
        return next((p for p in self.innings if p.innings_no == innings_no), None)
