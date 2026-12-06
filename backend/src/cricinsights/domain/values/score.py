"""Innings score as runs and wickets, displayed ``runs/wickets``."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.domain.errors import InvalidScoreError

# An innings ends when ten wickets have fallen (eleven batters). A law, not a tunable.
MAX_WICKETS = 10


@dataclass(frozen=True, slots=True)
class Score:
    runs: int = 0
    wickets: int = 0

    def __post_init__(self) -> None:
        if self.runs < 0:
            raise InvalidScoreError(f"runs cannot be negative: {self.runs}")
        if not 0 <= self.wickets <= MAX_WICKETS:
            raise InvalidScoreError(f"wickets must be 0-{MAX_WICKETS}: {self.wickets}")

    @property
    def all_out(self) -> bool:
        return self.wickets == MAX_WICKETS

    def __str__(self) -> str:
        return f"{self.runs}/{self.wickets}"
