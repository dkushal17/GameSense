"""Post-innings report building blocks (A4, ADR 0011): phases, turning points, top performers."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.models.ball import Ball
from cricinsights.domain.values.run_rate import RunRate


@dataclass(frozen=True, slots=True)
class ReportConfig:
    version: str
    turning_points: int
    top_batters: int
    top_bowlers: int
    top_zones: int
    high_pressure_bands: tuple[str, ...]

    def __post_init__(self) -> None:
        counts = (self.turning_points, self.top_batters, self.top_bowlers, self.top_zones)
        if min(counts) < 1:
            raise InvalidModelError("report counts must be at least 1")
        if not self.high_pressure_bands:
            raise InvalidModelError("high_pressure_bands needs at least one band")


@dataclass(frozen=True, slots=True)
class Phase:
    """Overs ``first_over``..``last_over``, 1-based and inclusive (``config/phases.yaml``)."""

    name: str
    first_over: int
    last_over: int

    def __post_init__(self) -> None:
        if not 1 <= self.first_over <= self.last_over:
            raise InvalidModelError(f"phase {self.name}: need 1 <= first_over <= last_over")

    def holds(self, ball: Ball) -> bool:
        return self.first_over <= ball.over_no + 1 <= self.last_over


@dataclass(frozen=True, slots=True)
class PhaseSummary:
    phase: Phase
    runs: int
    wickets: int
    legal_balls: int
    dots: int
    fours: int
    sixes: int

    @property
    def run_rate(self) -> RunRate:
        return RunRate.of(self.runs, self.legal_balls)

    @property
    def dot_percent(self) -> Decimal | None:
        if self.legal_balls == 0:
            return None
        share = Decimal(self.dots * 100) / Decimal(self.legal_balls)
        return share.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def phase_summaries(balls: Iterable[Ball], phases: Sequence[Phase]) -> list[PhaseSummary]:
    """One summary per phase, in phase order; a phase not reached has zero balls."""
    picked = list(balls)
    out: list[PhaseSummary] = []
    for phase in phases:
        mine = [b for b in picked if phase.holds(b)]
        legal = [b for b in mine if b.extras.is_legal_delivery]
        out.append(
            PhaseSummary(
                phase=phase,
                runs=sum(b.total_runs for b in mine),
                wickets=sum(1 for b in mine if b.wicket and b.wicket.kind.counts_as_wicket),
                legal_balls=len(legal),
                dots=sum(1 for b in legal if b.runs_bat == 0 and b.extras.total == 0),
                fours=sum(1 for b in mine if b.is_boundary and b.runs_bat == 4),
                sixes=sum(1 for b in mine if b.is_boundary and b.runs_bat == 6),
            )
        )
    return out


@dataclass(frozen=True, slots=True)
class Swing:
    """The batting side's win chance (0-100) before and after one ball."""

    seq: int
    before: float
    after: float

    @property
    def change(self) -> float:
        return self.after - self.before


def turning_points(swings: Iterable[Swing], count: int) -> list[Swing]:
    """The ``count`` balls that moved the win chance most, in the order they were bowled."""
    moved = [s for s in swings if s.change != 0]
    biggest = sorted(moved, key=lambda s: (-abs(s.change), s.seq))[:count]
    return sorted(biggest, key=lambda s: s.seq)


@dataclass(frozen=True, slots=True)
class BatterScore:
    player_id: str
    runs: int
    balls: int


@dataclass(frozen=True, slots=True)
class BowlerScore:
    player_id: str
    wickets: int
    runs: int
    legal_balls: int


def top_batters(scores: Sequence[BatterScore], count: int) -> list[BatterScore]:
    """Most runs, then fewer balls, then batting order. Batters who faced no ball are left out."""
    faced = [(i, s) for i, s in enumerate(scores) if s.balls > 0]
    return [s for _, s in sorted(faced, key=lambda p: (-p[1].runs, p[1].balls, p[0]))[:count]]


def top_bowlers(scores: Sequence[BowlerScore], count: int) -> list[BowlerScore]:
    """Most wickets, then fewer runs, then bowling order. No legal ball bowled: left out."""
    bowled = [(i, s) for i, s in enumerate(scores) if s.legal_balls > 0]
    order = sorted(bowled, key=lambda p: (-p[1].wickets, p[1].runs, p[0]))
    return [s for _, s in order[:count]]
