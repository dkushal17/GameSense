"""Plain-language reason shown when the Pressure Index changes band."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import TYPE_CHECKING

from cricinsights.domain.errors import InvalidConfigError

if TYPE_CHECKING:  # pressure_index imports ReasonPhrases from here at runtime
    from cricinsights.domain.pressure.pressure_index import PressureConfig, PressureReading


@dataclass(frozen=True, slots=True)
class ReasonPhrases:
    """Templates from ``config/pressure_v2.yaml`` (``reasons``)."""

    headline: str
    separator: str
    max_drivers: int
    calm: str
    dots: str
    dot: str
    drought: str
    chase_gap: str
    par_gap: str
    out_of_balls: str
    wickets: str
    wicket: str

    def __post_init__(self) -> None:
        if self.max_drivers < 1:
            raise InvalidConfigError("reasons.max_drivers must be at least 1")


def _gap(value: Fraction) -> str:
    return f"{float(value):.1f}"


def _phrase(component: str, reading: PressureReading, config: PressureConfig) -> str:
    p = config.phrases
    if component == "dots":
        n = reading.dot_streak
        return p.dot if n == 1 else p.dots.format(count=n)
    if component == "drought":
        return p.drought.format(count=reading.balls_since_boundary)
    if component == "wickets":
        window = config.caps.wickets_window
        n = reading.recent_wickets
        return (
            p.wicket.format(window=window) if n == 1 else p.wickets.format(count=n, window=window)
        )
    if reading.par_rate is not None:
        return p.par_gap.format(gap=_gap(reading.rate_gap))
    if reading.required_rate is None:
        return p.out_of_balls
    return p.chase_gap.format(gap=_gap(reading.rate_gap))


def describe(reading: PressureReading, config: PressureConfig) -> str:
    """``"Pressure High: 9 balls without a boundary, RRR 2.4 above CRR."``

    Names the top weighted components (ties keep the D, B, R, W order).
    """
    w = config.weights
    contributions = [
        ("dots", w.dots * reading.dots),
        ("drought", w.drought * reading.drought),
        ("rate", w.rate * reading.rate),
        ("wickets", w.wickets * reading.wickets),
    ]
    drivers = sorted((c for c in contributions if c[1] > 0), key=lambda c: -c[1])
    top = drivers[: config.phrases.max_drivers]
    text = (
        config.phrases.separator.join(_phrase(name, reading, config) for name, _ in top)
        if top
        else config.phrases.calm
    )
    return config.phrases.headline.format(band=reading.band, drivers=text)


def band_change_reason(reading: PressureReading, config: PressureConfig) -> str | None:
    """The reason line, only on readings where the band changed."""
    return describe(reading, config) if reading.band_changed else None
