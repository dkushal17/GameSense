"""Field zones and shot geometry (B7, ``config/zones.yaml``).

Angles are degrees clockwise from straight down the ground, seen from behind the keeper.
Zone ids describe where the ball went *for the batter* (cover is cover for everyone);
``ground_angle`` turns that into a position on the drawn ground, mirrored for left-handers.
"""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.models.ball import PlacementDepth
from cricinsights.domain.models.player import BattingHand

FULL_TURN = 360.0
_EPSILON = 1e-9
_SPREAD_SLOTS = 997  # prime: spreads consecutive seqs evenly across a zone


@dataclass(frozen=True, slots=True)
class Zone:
    id: int
    name: str
    start: float  # degrees; ``end`` is clockwise from it (may wrap past 360)
    end: float

    @property
    def width(self) -> float:
        return (self.end - self.start) % FULL_TURN or FULL_TURN

    @property
    def centre(self) -> float:
        return (self.start + self.width / 2) % FULL_TURN

    def contains(self, angle: float) -> bool:
        return (angle - self.start) % FULL_TURN < self.width


@dataclass(frozen=True, slots=True)
class DrawDistances:
    inner: float
    outer: float
    four: float
    six: float
    spread_degrees: float
    spread_distance: float


@dataclass(frozen=True, slots=True)
class BoundaryDimensions:
    """Illustrative or sourced ground boundary dimensions (metres)."""

    straight_m: float
    behind_m: float
    off_square_m: float
    leg_square_m: float
    inner_ring_m: float
    pitch_length_m: float
    illustrative: bool = True
    note: str = ""

    def __post_init__(self) -> None:
        dims = (
            self.straight_m,
            self.behind_m,
            self.off_square_m,
            self.leg_square_m,
            self.inner_ring_m,
            self.pitch_length_m,
        )
        if any(v <= 0 for v in dims):
            raise InvalidConfigError("zones.boundary: all dimensions must be positive")


@dataclass(frozen=True, slots=True)
class ShotPoint:
    """Where a shot is drawn: ground angle and distance (1.0 = the boundary)."""

    angle: float
    distance: float
    ground_zone: int


@dataclass(frozen=True, slots=True)
class FieldZones:
    version: str
    zones: tuple[Zone, ...]
    inner_ring: float
    draw: DrawDistances
    boundary: BoundaryDimensions | None = None

    def __post_init__(self) -> None:
        ids = [z.id for z in self.zones]
        if sorted(ids) != list(range(1, len(ids) + 1)):
            raise InvalidConfigError("zones: ids must be 1..N without gaps")
        total = sum(z.width for z in self.zones)
        if abs(total - FULL_TURN) > _EPSILON:
            raise InvalidConfigError(f"zones: sectors cover {total}°, not 360°")
        ordered = sorted(self.zones, key=lambda z: z.start)
        for before, after in zip(ordered, [*ordered[1:], ordered[0]], strict=True):
            if abs((before.start + before.width) % FULL_TURN - after.start) > _EPSILON:
                raise InvalidConfigError(f"zones: {before.name} and {after.name} do not meet")
        if not 0 < self.inner_ring < 1:
            raise InvalidConfigError("zones: inner_ring must be between 0 and 1")
        d = self.draw
        if not 0 < d.inner < self.inner_ring < d.outer < d.four < d.six:
            raise InvalidConfigError("zones: need inner < inner_ring < outer < four < six")
        if d.spread_degrees < 0 or d.spread_distance < 0:
            raise InvalidConfigError("zones: spreads cannot be negative")
        if d.spread_degrees >= min(z.width for z in self.zones):
            raise InvalidConfigError("zones: spread_degrees must stay inside one zone")

    def zone(self, zone_id: int) -> Zone:
        found = next((z for z in self.zones if z.id == zone_id), None)
        if found is None:
            raise ValueError(f"unknown zone {zone_id}")
        return found

    def zone_at(self, angle: float) -> Zone:
        return next(z for z in self.zones if z.contains(angle % FULL_TURN))

    def ground_angle(self, angle: float, hand: BattingHand | None) -> float:
        """Batter-relative angle -> drawn angle (mirrored for left-handers)."""
        return (FULL_TURN - angle) % FULL_TURN if hand is BattingHand.LEFT else angle % FULL_TURN

    def plot(
        self,
        zone_id: int,
        depth: PlacementDepth | None,
        *,
        boundary_runs: int | None,
        hand: BattingHand | None,
        seq: int,
    ) -> ShotPoint:
        """Drawn point for a shot into ``zone_id``; ``boundary_runs`` is 4 or 6 for boundaries.

        The spread inside the zone comes from ``seq``, so a ball always lands in the same place.
        """
        d = self.draw
        offset = (seq * 7919 % _SPREAD_SLOTS) / (_SPREAD_SLOTS - 1) - 0.5  # -0.5 .. 0.5
        relative = self.zone(zone_id).centre + offset * d.spread_degrees
        angle = self.ground_angle(relative, hand)
        if boundary_runs == 6:
            distance = d.six
        elif boundary_runs is not None:
            distance = d.four
        else:
            base = d.outer if depth is PlacementDepth.OUTER else d.inner
            distance = base + offset * d.spread_distance
        return ShotPoint(round(angle, 2), round(distance, 3), self.zone_at(angle).id)
