"""Batting and bowling totals for a player over many innings (B10, ADR 0010)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.scoring.scorecard import strike_rate
from cricinsights.domain.values.overs import BALLS_PER_OVER

_TWO_PLACES = Decimal("0.01")


def _ratio(top: int, bottom: int, scale: int = 1) -> Decimal | None:
    if bottom == 0:
        return None
    return (Decimal(top * scale) / Decimal(bottom)).quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class Milestones:
    fifty: int
    hundred: int

    def __post_init__(self) -> None:
        if not 0 < self.fifty < self.hundred:
            raise InvalidModelError("milestones need 0 < fifty < hundred")


@dataclass(frozen=True, slots=True)
class BattingLine:
    """One batting innings."""

    runs: int
    balls: int
    fours: int
    sixes: int
    is_out: bool


@dataclass(frozen=True, slots=True)
class BowlingLine:
    """One bowling innings."""

    legal_balls: int
    runs: int
    wickets: int
    maidens: int


@dataclass(frozen=True, slots=True)
class BattingTotals:
    innings: int
    not_outs: int
    runs: int
    balls: int
    fours: int
    sixes: int
    highest: int
    highest_not_out: bool
    fifties: int
    hundreds: int

    @property
    def average(self) -> Decimal | None:
        """Runs per dismissal; ``None`` when never out."""
        return _ratio(self.runs, self.innings - self.not_outs)

    @property
    def strike_rate(self) -> Decimal | None:
        return strike_rate(self.runs, self.balls)


@dataclass(frozen=True, slots=True)
class BowlingTotals:
    innings: int
    legal_balls: int
    runs: int
    wickets: int
    maidens: int
    best_wickets: int
    best_runs: int

    @property
    def economy(self) -> Decimal | None:
        """Runs per over."""
        return _ratio(self.runs, self.legal_balls, BALLS_PER_OVER)

    @property
    def average(self) -> Decimal | None:
        """Runs per wicket; ``None`` without a wicket."""
        return _ratio(self.runs, self.wickets)

    @property
    def best(self) -> str | None:
        """Best innings figures, ``"3/24"``: most wickets, then fewest runs."""
        return None if self.innings == 0 else f"{self.best_wickets}/{self.best_runs}"


def batting_totals(lines: Iterable[BattingLine], milestones: Milestones) -> BattingTotals:
    rows = list(lines)
    top = max(rows, key=lambda r: (r.runs, not r.is_out), default=None)
    return BattingTotals(
        innings=len(rows),
        not_outs=sum(not r.is_out for r in rows),
        runs=sum(r.runs for r in rows),
        balls=sum(r.balls for r in rows),
        fours=sum(r.fours for r in rows),
        sixes=sum(r.sixes for r in rows),
        highest=0 if top is None else top.runs,
        highest_not_out=top is not None and not top.is_out,
        fifties=sum(milestones.fifty <= r.runs < milestones.hundred for r in rows),
        hundreds=sum(r.runs >= milestones.hundred for r in rows),
    )


def bowling_totals(lines: Iterable[BowlingLine]) -> BowlingTotals:
    rows = [r for r in lines if r.legal_balls > 0 or r.runs > 0]  # bowled at least one ball
    best = max(rows, key=lambda r: (r.wickets, -r.runs), default=None)
    return BowlingTotals(
        innings=len(rows),
        legal_balls=sum(r.legal_balls for r in rows),
        runs=sum(r.runs for r in rows),
        wickets=sum(r.wickets for r in rows),
        maidens=sum(r.maidens for r in rows),
        best_wickets=0 if best is None else best.wickets,
        best_runs=0 if best is None else best.runs,
    )
