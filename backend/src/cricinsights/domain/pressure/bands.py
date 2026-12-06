"""Pressure bands: named, inclusive integer ranges that cover 0-100 without gaps."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from cricinsights.domain.errors import InvalidConfigError

PI_MIN = 0
PI_MAX = 100


@dataclass(frozen=True, slots=True)
class Band:
    name: str
    low: int
    high: int


@dataclass(frozen=True, slots=True)
class Bands:
    bands: tuple[Band, ...]

    def __post_init__(self) -> None:
        if not self.bands:
            raise InvalidConfigError("at least one pressure band is required")
        if self.bands[0].low != PI_MIN or self.bands[-1].high != PI_MAX:
            raise InvalidConfigError(f"bands must start at {PI_MIN} and end at {PI_MAX}")
        for band in self.bands:
            if band.low > band.high:
                raise InvalidConfigError(f"band {band.name} has min above max")
        for before, after in pairwise(self.bands):
            if after.low != before.high + 1:
                raise InvalidConfigError(f"bands {before.name} and {after.name} are not contiguous")
        names = [b.name for b in self.bands]
        if len(set(names)) != len(names):
            raise InvalidConfigError("band names must be unique")

    def band_for(self, pi: int) -> Band:
        """The band containing ``pi`` (clamped to 0-100)."""
        value = min(max(pi, PI_MIN), PI_MAX)
        return next(b for b in self.bands if b.low <= value <= b.high)
