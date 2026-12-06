"""Innings state: everything a scorecard, partnership list or chart is derived from."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.models.ball import WicketKind
from cricinsights.domain.values.overs import Overs
from cricinsights.domain.values.run_rate import RunRate
from cricinsights.domain.values.score import MAX_WICKETS, Score


@dataclass(frozen=True, slots=True)
class Dismissal:
    kind: WicketKind
    bowler_id: str | None = None
    fielder_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BatterInnings:
    player_id: str
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    dismissal: Dismissal | None = None

    @property
    def is_out(self) -> bool:
        return self.dismissal is not None and self.dismissal.kind.counts_as_wicket


@dataclass(frozen=True, slots=True)
class BowlerFigures:
    """``wides`` and ``noballs`` count deliveries; their runs are in ``runs``."""

    player_id: str
    legal_balls: int = 0
    runs: int = 0
    wickets: int = 0
    maidens: int = 0
    dots: int = 0
    wides: int = 0
    noballs: int = 0

    @property
    def overs(self) -> Overs:
        return Overs(self.legal_balls)

    @property
    def economy(self) -> RunRate:
        return RunRate.of(self.runs, self.legal_balls)


@dataclass(frozen=True, slots=True)
class ExtrasTotals:
    """Extras runs conceded in the innings, by type."""

    byes: int = 0
    legbyes: int = 0
    wides: int = 0
    noballs: int = 0
    penalty: int = 0

    @property
    def total(self) -> int:
        return self.byes + self.legbyes + self.wides + self.noballs + self.penalty


@dataclass(frozen=True, slots=True)
class FallOfWicket:
    wicket_number: int
    runs: int
    player_out_id: str
    overs: Overs
    seq: int


@dataclass(frozen=True, slots=True)
class Partnership:
    """Runs added by one pair. ``wicket_number`` is the wicket it was for (1st, 2nd, ...)."""

    wicket_number: int
    batter_a_id: str
    batter_b_id: str
    batter_a_runs: int = 0
    batter_a_balls: int = 0
    batter_b_runs: int = 0
    batter_b_balls: int = 0
    runs: int = 0
    extras: int = 0
    is_unbroken: bool = True

    @property
    def balls(self) -> int:
        return self.batter_a_balls + self.batter_b_balls


@dataclass(frozen=True, slots=True)
class OverSummary:
    """One over (0-based ``over_no``). ``bowler_runs`` decides maidens."""

    over_no: int
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    bowler_runs: int = 0
    bowler_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class InningsState:
    innings_no: int
    batting_team_id: str
    bowling_team_id: str
    max_legal_balls: int
    target: int | None = None
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    extras: ExtrasTotals = ExtrasTotals()
    batters: tuple[BatterInnings, ...] = ()
    bowlers: tuple[BowlerFigures, ...] = ()
    fall_of_wickets: tuple[FallOfWicket, ...] = ()
    partnerships: tuple[Partnership, ...] = ()
    overs: tuple[OverSummary, ...] = ()
    striker_id: str | None = None
    non_striker_id: str | None = None
    bowler_id: str | None = None
    this_over: tuple[str, ...] = ()
    last_seq: int = 0

    def __post_init__(self) -> None:
        if self.innings_no < 1:
            raise InvalidModelError("innings numbers start at 1")
        if self.batting_team_id == self.bowling_team_id:
            raise InvalidModelError("batting and bowling teams must differ")
        if self.max_legal_balls < 1:
            raise InvalidModelError("an innings must allow at least one ball")
        if self.target is not None and self.target < 1:
            raise InvalidModelError("a target must be at least 1 run")
        if self.runs < 0 or self.legal_balls < 0 or not 0 <= self.wickets <= MAX_WICKETS:
            raise InvalidModelError("runs, balls and wickets out of range")
        if len({b.player_id for b in self.batters}) != len(self.batters):
            raise InvalidModelError("a batter appears twice in the batting list")
        if len({b.player_id for b in self.bowlers}) != len(self.bowlers):
            raise InvalidModelError("a bowler appears twice in the bowling list")
        if self.striker_id is not None and self.striker_id == self.non_striker_id:
            raise InvalidModelError("striker and non-striker must differ")

    # --- display values ----------------------------------------------------

    @property
    def score(self) -> Score:
        return Score(self.runs, self.wickets)

    @property
    def overs_bowled(self) -> Overs:
        return Overs(self.legal_balls)

    @property
    def current_run_rate(self) -> RunRate:
        return RunRate.of(self.runs, self.legal_balls)

    @property
    def runs_needed(self) -> int | None:
        return None if self.target is None else max(self.target - self.runs, 0)

    @property
    def balls_left(self) -> int:
        return max(self.max_legal_balls - self.legal_balls, 0)

    @property
    def required_run_rate(self) -> RunRate | None:
        needed = self.runs_needed
        return None if needed is None else RunRate.required(needed, self.balls_left)

    @property
    def is_complete(self) -> bool:
        target_reached = self.target is not None and self.runs >= self.target
        return self.wickets == MAX_WICKETS or self.balls_left == 0 or target_reached

    @property
    def current_partnership(self) -> Partnership | None:
        if self.partnerships and self.partnerships[-1].is_unbroken:
            return self.partnerships[-1]
        return None

    # --- lookups -----------------------------------------------------------

    def batter(self, player_id: str) -> BatterInnings | None:
        return next((b for b in self.batters if b.player_id == player_id), None)

    def bowler(self, player_id: str) -> BowlerFigures | None:
        return next((b for b in self.bowlers if b.player_id == player_id), None)
