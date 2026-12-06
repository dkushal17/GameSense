"""Overs expressed as legal balls, displayed in cricket ``O.B`` notation."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.domain.errors import InvalidOversError

# Law 17: an over consists of six legal balls. A law of the game, not a tunable.
BALLS_PER_OVER = 6


@dataclass(frozen=True, slots=True, order=True)
class Overs:
    """A count of legal balls. ``Overs(87)`` is displayed as ``14.3``."""

    legal_balls: int

    def __post_init__(self) -> None:
        if self.legal_balls < 0:
            raise InvalidOversError(f"legal balls cannot be negative: {self.legal_balls}")

    @classmethod
    def from_notation(cls, notation: str) -> Overs:
        """Parse ``"14.3"`` (14 completed overs and 3 balls) or ``"20"``."""
        text = notation.strip()
        whole, sep, part = text.partition(".")
        if not whole.isdigit() or (sep and not part.isdigit()):
            raise InvalidOversError(f"invalid overs notation: {notation!r}")
        balls = int(part) if sep else 0
        if balls >= BALLS_PER_OVER:
            raise InvalidOversError(f"ball part must be 0-5: {notation!r}")
        return cls(int(whole) * BALLS_PER_OVER + balls)

    @property
    def completed_overs(self) -> int:
        return self.legal_balls // BALLS_PER_OVER

    @property
    def balls_in_over(self) -> int:
        return self.legal_balls % BALLS_PER_OVER

    def __str__(self) -> str:
        return f"{self.completed_overs}.{self.balls_in_over}"
