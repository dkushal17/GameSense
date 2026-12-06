"""Run rates (runs per six legal balls), rounded to two decimals for display."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from cricinsights.domain.errors import InvalidScoreError
from cricinsights.domain.values.overs import BALLS_PER_OVER

_TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class RunRate:
    """A run rate. ``value`` is ``None`` when no legal balls have been bowled."""

    value: Decimal | None

    @classmethod
    def of(cls, runs: int, legal_balls: int) -> RunRate:
        """Rate of ``runs`` over ``legal_balls`` (CRR, bowler economy, partnership rate)."""
        if runs < 0 or legal_balls < 0:
            raise InvalidScoreError(f"runs and balls must be >= 0: {runs}, {legal_balls}")
        if legal_balls == 0:
            return cls(None)
        rate = Decimal(runs * BALLS_PER_OVER) / Decimal(legal_balls)
        return cls(rate.quantize(_TWO_PLACES, rounding=ROUND_HALF_UP))

    @classmethod
    def required(cls, runs_needed: int, balls_left: int) -> RunRate:
        """Required run rate (RRR). ``0`` once the target is reached."""
        return cls.of(max(runs_needed, 0), balls_left)

    def __str__(self) -> str:
        return "-" if self.value is None else f"{self.value:.2f}"
