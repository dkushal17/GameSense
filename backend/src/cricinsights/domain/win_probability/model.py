"""Each side's chance of winning from runs, balls and wickets (prd-trd §2.8a).

Resources left: ``E = balls_left * runs_per_ball * (wickets_in_hand / 10) ** alpha``.
Chase: ``P(chasing side wins) = Phi((E - (needed - 0.5)) / sigma(balls_left))``.
Batting first: ``Phi((runs + E + 0.5 - E_full) / sqrt(sigma(balls_left)^2 + sigma_full^2))``.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.values.score import MAX_WICKETS

TIE_HALF_RUN = 0.5  # scores level is a tie: the chase needs `needed - 0.5` runs to be "ahead"
EVEN = 0.5


@dataclass(frozen=True, slots=True)
class FormatParams:
    runs_per_ball: float
    wicket_exponent: float
    spread_per_sqrt_ball: float
    spread_floor: float

    def __post_init__(self) -> None:
        values = (
            self.runs_per_ball,
            self.wicket_exponent,
            self.spread_per_sqrt_ball,
            self.spread_floor,
        )
        if any(v <= 0 for v in values):
            raise InvalidConfigError("win probability parameters must be positive")


@dataclass(frozen=True, slots=True)
class WinProbabilityConfig:
    version: str
    formats: Mapping[str, FormatParams]

    def params(self, match_format: str) -> FormatParams:
        try:
            return self.formats[match_format]
        except KeyError:
            raise InvalidConfigError(f"no win probability parameters for {match_format}") from None


def _normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def expected_runs(balls_left: int, wickets_in_hand: int, p: FormatParams) -> float:
    """Runs a side is expected to add with these resources."""
    if balls_left <= 0 or wickets_in_hand <= 0:
        return 0.0
    share = min(wickets_in_hand, MAX_WICKETS) / MAX_WICKETS
    return balls_left * p.runs_per_ball * float(share**p.wicket_exponent)


def spread(balls_left: int, p: FormatParams) -> float:
    """Uncertainty (standard deviation, runs) of what is still to come."""
    return p.spread_per_sqrt_ball * math.sqrt(max(balls_left, 0)) + p.spread_floor


def batting_side_chance(state: InningsState, p: FormatParams) -> float:
    """Probability, 0..1, that the side batting in ``state`` wins the match."""
    balls_left = max(state.max_legal_balls - state.legal_balls, 0)
    in_hand = MAX_WICKETS - state.wickets
    resources = expected_runs(balls_left, in_hand, p)
    if state.target is not None:
        needed = state.target - state.runs
        if needed <= 0:
            return 1.0
        if balls_left == 0 or in_hand == 0:
            return EVEN if needed == 1 else 0.0
        margin = resources - (needed - TIE_HALF_RUN)
        return _normal_cdf(margin / spread(balls_left, p))
    full_chase = expected_runs(state.max_legal_balls, MAX_WICKETS, p)
    projected = state.runs + resources
    sigma = math.hypot(spread(balls_left, p), spread(state.max_legal_balls, p))
    return _normal_cdf((projected + TIE_HALF_RUN - full_chase) / sigma)
