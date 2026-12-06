"""PT.16: plain-language band-change reasons from the top 2 weighted components."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

import pytest

from cricinsights.config import REPO_ROOT, load_pressure_config
from cricinsights.domain.pressure.pressure_index import PressureReading
from cricinsights.domain.pressure.reasons import band_change_reason, describe
from cricinsights.domain.values.overs import Overs

CONFIG = load_pressure_config(REPO_ROOT / "config")
ZERO = Fraction(0)

BASE = PressureReading(
    seq=1, innings_no=1, overs=Overs(1), pi=0, band="Low", band_changed=True,
    dots=ZERO, drought=ZERO, rate=ZERO, wickets=ZERO,
    dot_streak=0, balls_since_boundary=0, recent_wickets=0,
    current_rate=Fraction(8), required_rate=None, par_rate=Fraction(8), wicket_fell=False,
)  # fmt: skip


def test_spec_example_chase() -> None:
    # RRR 2.4 above CRR (R .4 -> .14) outweighs 9 balls without a boundary (B .5 -> .125).
    reading = replace(
        BASE, band="High", balls_since_boundary=9, drought=Fraction(1, 2),
        rate=Fraction(2, 5), par_rate=None, current_rate=Fraction(7), required_rate=Fraction(47, 5),
        dot_streak=1, dots=Fraction(1, 6),
    )  # fmt: skip
    assert (
        describe(reading, CONFIG) == "Pressure High: RRR 2.4 above CRR, 9 balls without a boundary."
    )


def test_batting_first_rate_phrase_and_dot_streak() -> None:
    reading = replace(
        BASE, band="Building", dot_streak=4, dots=Fraction(2, 3),
        rate=Fraction(1, 2), current_rate=Fraction(6),
    )  # fmt: skip
    # R .5*.35 = .175 > D 2/3*.25 = .167
    assert (
        describe(reading, CONFIG)
        == "Pressure Building: run rate 2.0 below par, 4 dot balls in a row."
    )


def test_only_two_drivers_and_wicket_wording() -> None:
    reading = replace(
        BASE, band="Extreme", dots=Fraction(1), dot_streak=6, drought=Fraction(1),
        balls_since_boundary=20, rate=Fraction(1, 10), wickets=Fraction(1), recent_wickets=3,
    )  # fmt: skip
    # D .25 and B .25 tie (D first), W .15, R .035
    assert describe(reading, CONFIG) == (
        "Pressure Extreme: 6 dot balls in a row, 20 balls without a boundary."
    )
    single = replace(
        BASE,
        band="Building",
        wickets=Fraction(1, 3),
        recent_wickets=1,
        dot_streak=1,
        dots=Fraction(1, 6),
    )
    assert (
        describe(single, CONFIG) == "Pressure Building: a wicket in the last 30 balls, a dot ball."
    )
    many = replace(BASE, wickets=Fraction(2, 3), recent_wickets=2)
    assert describe(many, CONFIG) == "Pressure Low: 2 wickets in the last 30 balls."


def test_chase_with_no_balls_left() -> None:
    reading = replace(BASE, band="High", par_rate=None, required_rate=None, rate=Fraction(1))
    assert describe(reading, CONFIG) == "Pressure High: no balls left."


def test_calm_fallback_when_nothing_drives_pressure() -> None:
    assert describe(BASE, CONFIG) == "Pressure Low: runs flowing freely."


BANDS = [b.name for b in CONFIG.bands.bands]


@pytest.mark.parametrize(("before", "after"), [(a, b) for a in BANDS for b in BANDS if a != b])
def test_every_band_transition_names_the_new_band(before: str, after: str) -> None:
    previous = replace(BASE, band=before, band_changed=True)
    current = replace(
        BASE,
        band=after,
        band_changed=previous.band != after,
        drought=Fraction(1, 3),
        balls_since_boundary=6,
    )
    reason = band_change_reason(current, CONFIG)
    assert reason == f"Pressure {after}: 6 balls without a boundary."


def test_no_reason_without_a_band_change() -> None:
    assert band_change_reason(replace(BASE, band_changed=False), CONFIG) is None
