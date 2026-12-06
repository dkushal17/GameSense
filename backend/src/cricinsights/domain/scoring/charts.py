"""Chart series (B6): Manhattan bars, worm and run-rate graph, one point per over."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.values.run_rate import RunRate


@dataclass(frozen=True, slots=True)
class OverPoint:
    """State at the end of one over (``over`` is 1-based; the last one may be partial)."""

    over: int
    runs_in_over: int
    wickets_in_over: int
    cumulative_runs: int
    cumulative_wickets: int
    legal_balls: int
    current_run_rate: RunRate
    required_run_rate: RunRate | None


@dataclass(frozen=True, slots=True)
class InningsSeries:
    innings_no: int
    batting_team_id: str
    points: tuple[OverPoint, ...]


def build_series(state: InningsState) -> InningsSeries:
    """Manhattan = ``runs_in_over``/``wickets_in_over``; worm = ``cumulative_runs``;
    run-rate graph = ``current_run_rate`` and, in a chase, ``required_run_rate``."""
    points = []
    runs = wickets = legal = 0
    for over in state.overs:
        runs += over.runs
        wickets += over.wickets
        legal += over.legal_balls
        rrr = None
        if state.target is not None:
            balls_left = max(state.max_legal_balls - legal, 0)
            rrr = RunRate.required(state.target - runs, balls_left)
        points.append(
            OverPoint(
                over=over.over_no + 1,
                runs_in_over=over.runs,
                wickets_in_over=over.wickets,
                cumulative_runs=runs,
                cumulative_wickets=wickets,
                legal_balls=legal,
                current_run_rate=RunRate.of(runs, legal),
                required_run_rate=rrr,
            )
        )
    return InningsSeries(state.innings_no, state.batting_team_id, tuple(points))
