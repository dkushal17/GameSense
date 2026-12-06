"""PT.30: field zones cover the ground once, map angles and mirror for left-handers."""

from __future__ import annotations

from dataclasses import replace

import pytest

from cricinsights.config import REPO_ROOT, load_field_zones
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.fieldview.zones import FieldZones, Zone
from cricinsights.domain.models.ball import PlacementDepth
from cricinsights.domain.models.player import BattingHand

ZONES = load_field_zones(REPO_ROOT / "config")
RIGHT, LEFT = BattingHand.RIGHT, BattingHand.LEFT


def test_sixteen_named_zones_cover_360_degrees() -> None:
    assert ZONES.version == "zones_v1"
    assert len(ZONES.zones) == 16
    assert sum(z.width for z in ZONES.zones) == 360.0
    for whole in range(360):  # every angle belongs to exactly one zone
        assert sum(z.contains(float(whole) + 0.5) for z in ZONES.zones) == 1


@pytest.mark.parametrize(
    ("angle", "name"),
    [
        (0.0, "Straight"),
        (359.0, "Straight"),
        (11.25, "Long-off"),  # a boundary belongs to the zone it opens
        (67.5, "Cover"),
        (90.0, "Point"),
        (135.0, "Third man"),
        (180.0, "Behind the keeper"),
        (202.5, "Fine leg"),
        (270.0, "Square leg"),
        (292.5, "Mid-wicket"),
        (337.5, "Long-on"),
        (720.0, "Straight"),  # wraps
    ],
)
def test_zone_at_angle(angle: float, name: str) -> None:
    assert ZONES.zone_at(angle).name == name


def test_zone_centres() -> None:
    assert ZONES.zone(1).centre == 0.0
    assert ZONES.zone(4).centre == 67.5
    assert ZONES.zone(13).centre == 270.0
    with pytest.raises(ValueError, match="unknown zone"):
        ZONES.zone(17)


def test_left_handers_are_mirrored() -> None:
    assert ZONES.ground_angle(67.5, RIGHT) == 67.5
    assert ZONES.ground_angle(67.5, None) == 67.5
    assert ZONES.ground_angle(67.5, LEFT) == 292.5
    assert ZONES.ground_angle(0.0, LEFT) == 0.0
    cover = ZONES.zone(4)
    for zone in ZONES.zones:  # the layout is symmetric: every zone mirrors onto one zone
        mirrored = ZONES.zone_at(ZONES.ground_angle(zone.centre, LEFT))
        assert mirrored.width == zone.width
    assert ZONES.zone_at(ZONES.ground_angle(cover.centre, LEFT)).name == "Mid-wicket"


def test_plot_distances_by_depth_and_boundary() -> None:
    d = ZONES.draw
    inner = ZONES.plot(4, PlacementDepth.INNER, boundary_runs=None, hand=RIGHT, seq=1)
    outer = ZONES.plot(4, PlacementDepth.OUTER, boundary_runs=None, hand=RIGHT, seq=1)
    four = ZONES.plot(4, PlacementDepth.INNER, boundary_runs=4, hand=RIGHT, seq=1)
    six = ZONES.plot(4, None, boundary_runs=6, hand=RIGHT, seq=1)
    assert inner.distance < ZONES.inner_ring < outer.distance
    assert abs(inner.distance - d.inner) <= d.spread_distance / 2
    assert (four.distance, six.distance) == (d.four, d.six)
    assert {p.ground_zone for p in (inner, outer, four, six)} == {4}


def test_plot_spreads_balls_inside_their_zone_deterministically() -> None:
    points = [
        ZONES.plot(z.id, None, boundary_runs=None, hand=hand, seq=seq)
        for z in ZONES.zones
        for hand in (RIGHT, LEFT)
        for seq in range(1, 40)
    ]
    for p, (zone, hand) in zip(
        points,
        [(z, h) for z in ZONES.zones for h in (RIGHT, LEFT) for _ in range(1, 40)],
        strict=True,
    ):
        expected = (
            zone.id if hand is RIGHT else ZONES.zone_at(ZONES.ground_angle(zone.centre, LEFT)).id
        )
        assert p.ground_zone == expected
    assert len({p.angle for p in points[:39]}) > 30  # spread, not stacked
    again = ZONES.plot(7, None, boundary_runs=None, hand=LEFT, seq=12)
    assert again == ZONES.plot(7, None, boundary_runs=None, hand=LEFT, seq=12)


def _with(**overrides: object) -> FieldZones:
    return replace(ZONES, **overrides)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "overrides",
    [
        {"zones": ZONES.zones[:-1]},  # a gap
        {"zones": (*ZONES.zones[:-1], Zone(16, "Long-on", 326.25, 350.0))},  # overlap
        {"zones": (*ZONES.zones[:-1], Zone(17, "Long-on", 326.25, 348.75))},  # id gap
        {"inner_ring": 1.2},
        {"draw": replace(ZONES.draw, outer=0.4)},
        {"draw": replace(ZONES.draw, spread_degrees=30.0)},
        {"draw": replace(ZONES.draw, spread_distance=-1.0)},
    ],
)
def test_bad_zone_config_fails_fast(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidConfigError):
        _with(**overrides)
