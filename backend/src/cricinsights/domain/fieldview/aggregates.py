"""Per-zone totals for the Field View (B7). Pure."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

PCT_DECIMALS = 1
_TENTHS = 10**PCT_DECIMALS
_WHOLE = 100 * _TENTHS


@dataclass(frozen=True, slots=True)
class PlacedShot:
    ground_zone: int
    runs: int
    is_boundary: bool


@dataclass(frozen=True, slots=True)
class ZoneTotal:
    zone: int
    runs: int
    balls: int
    boundaries: int


def zone_totals(shots: Iterable[PlacedShot], zone_ids: Sequence[int]) -> tuple[ZoneTotal, ...]:
    """One total per zone, in ``zone_ids`` order (empty zones included)."""
    runs = dict.fromkeys(zone_ids, 0)
    balls = dict.fromkeys(zone_ids, 0)
    boundaries = dict.fromkeys(zone_ids, 0)
    for shot in shots:
        runs[shot.ground_zone] += shot.runs
        balls[shot.ground_zone] += 1
        boundaries[shot.ground_zone] += int(shot.is_boundary)
    return tuple(ZoneTotal(z, runs[z], balls[z], boundaries[z]) for z in zone_ids)


def shares(values: Sequence[int]) -> tuple[float, ...]:
    """Percent of the total per value, to one decimal, summing to exactly 100.

    Largest-remainder rounding; all zeros when the total is zero.
    """
    total = sum(values)
    if total == 0:
        return tuple(0.0 for _ in values)
    exact = [v * _WHOLE / total for v in values]
    floors = [int(x) for x in exact]
    short = _WHOLE - sum(floors)
    by_remainder = sorted(range(len(values)), key=lambda i: (floors[i] - exact[i], i))
    for i in by_remainder[:short]:
        floors[i] += 1
    return tuple(f / _TENTHS for f in floors)
