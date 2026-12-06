"""PT.33: per-zone totals and percentages."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from cricinsights.domain.fieldview.aggregates import PlacedShot, ZoneTotal, shares, zone_totals


def test_zone_totals_include_empty_zones_in_order() -> None:
    shots = [PlacedShot(3, 4, True), PlacedShot(3, 1, False), PlacedShot(1, 6, True)]
    assert zone_totals(shots, [1, 2, 3]) == (
        ZoneTotal(1, 6, 1, 1),
        ZoneTotal(2, 0, 0, 0),
        ZoneTotal(3, 5, 2, 1),
    )


def test_shares() -> None:
    assert shares([1, 1, 1]) == (33.4, 33.3, 33.3)
    assert shares([0, 0]) == (0.0, 0.0)
    assert shares([3, 1]) == (75.0, 25.0)


@given(st.lists(st.integers(min_value=0, max_value=500), min_size=1, max_size=16))
def test_shares_always_sum_to_100(values: list[int]) -> None:
    result = shares(values)
    if sum(values):
        assert round(sum(result), 6) == 100.0
        assert all(
            abs(r - v * 100 / sum(values)) <= 0.1 for r, v in zip(result, values, strict=True)
        )
    else:
        assert set(result) == {0.0}
