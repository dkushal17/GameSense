"""Pressure Index (B8): ``PI = 100 * (wD*D + wB*B + wR*R + wW*W)`` per legal delivery.

All weights, caps, bands and par rates come from ``config/pressure_v2.yaml`` (profiles: ADR 0006).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from fractions import Fraction

from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.models.ball import Ball
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.pressure.bands import PI_MAX, Bands
from cricinsights.domain.pressure.reasons import ReasonPhrases
from cricinsights.domain.values.overs import BALLS_PER_OVER, Overs


@dataclass(frozen=True, slots=True)
class Weights:
    dots: Fraction
    drought: Fraction
    rate: Fraction
    wickets: Fraction

    def __post_init__(self) -> None:
        values = (self.dots, self.drought, self.rate, self.wickets)
        if any(v < 0 for v in values):
            raise InvalidConfigError("pressure weights cannot be negative")
        if sum(values) != 1:
            raise InvalidConfigError(f"pressure weights must sum to 1.0, got {float(sum(values))}")


@dataclass(frozen=True, slots=True)
class Caps:
    dots: int
    drought: int
    rrr_gap: Fraction
    par_gap: Fraction
    wickets_window: int
    wickets_cap: int

    def __post_init__(self) -> None:
        values = (
            self.dots,
            self.drought,
            self.rrr_gap,
            self.par_gap,
            self.wickets_window,
            self.wickets_cap,
        )
        if any(v <= 0 for v in values):
            raise InvalidConfigError("pressure caps must be positive")


@dataclass(frozen=True, slots=True)
class CompetitionProfile:
    """Competition-specific par rates and dot/drought caps (ADR 0006)."""

    name: str
    series_prefix: str
    par_run_rates: Mapping[str, Fraction]
    dots_cap: int
    drought_cap: int

    def __post_init__(self) -> None:
        if not self.series_prefix:
            raise InvalidConfigError(f"profile {self.name} needs a series_prefix")
        if self.dots_cap <= 0 or self.drought_cap <= 0:
            raise InvalidConfigError("pressure caps must be positive")


DEFAULT_PROFILE = "default"


@dataclass(frozen=True, slots=True)
class PressureConfig:
    version: str
    weights: Weights
    caps: Caps
    bands: Bands
    par_run_rates: Mapping[str, Fraction]
    phrases: ReasonPhrases
    profiles: tuple[CompetitionProfile, ...] = ()
    profile: str = DEFAULT_PROFILE

    def for_series(self, series_name: str | None) -> PressureConfig:
        """This config with the matching competition profile applied (or unchanged)."""
        profile = next(
            (p for p in self.profiles if series_name and series_name.startswith(p.series_prefix)),
            None,
        )
        if profile is None:
            return self
        return replace(
            self,
            caps=replace(self.caps, dots=profile.dots_cap, drought=profile.drought_cap),
            par_run_rates={**self.par_run_rates, **profile.par_run_rates},
            profile=profile.name,
        )

    def par_rate(self, match_format: str) -> Fraction:
        try:
            return self.par_run_rates[match_format]
        except KeyError:
            raise InvalidConfigError(f"no par run rate for format {match_format}") from None


@dataclass(frozen=True, slots=True)
class PressureReading:
    """Pressure on the batting side after one legal delivery.

    ``dots``, ``drought``, ``rate`` and ``wickets`` are the components D, B, R, W in 0..1.
    """

    seq: int
    innings_no: int
    overs: Overs
    pi: int
    band: str
    band_changed: bool
    dots: Fraction
    drought: Fraction
    rate: Fraction
    wickets: Fraction
    dot_streak: int
    balls_since_boundary: int
    recent_wickets: int
    current_rate: Fraction
    required_rate: Fraction | None  # chase only; None once no balls are left
    par_rate: Fraction | None  # batting first only
    wicket_fell: bool  # a wicket fell since the previous reading (chart marker)

    @property
    def rate_gap(self) -> Fraction:
        """How far behind: RRR - CRR in a chase, par - CRR batting first."""
        reference = self.required_rate if self.par_rate is None else self.par_rate
        return (reference or Fraction(0)) - self.current_rate


@dataclass(frozen=True, slots=True)
class PressureTracker:
    """Running counts the innings state does not keep. Start a new one per innings."""

    dot_streak: int = 0
    balls_since_boundary: int = 0
    wicket_positions: tuple[int, ...] = ()  # legal-ball number each wicket fell on
    wicket_pending: bool = False
    band: str | None = None


def _clamp(value: Fraction) -> Fraction:
    return min(max(value, Fraction(0)), Fraction(1))


def _round_half_up(value: Fraction) -> int:
    return math.floor(value + Fraction(1, 2))


def advance(
    tracker: PressureTracker,
    ball: Ball,
    state: InningsState,
    config: PressureConfig,
    par_rate: Fraction,
) -> tuple[PressureTracker, PressureReading | None]:
    """Fold one delivery in. ``state`` is the innings state *after* ``ball``.

    Returns a reading only for legal deliveries. Wides and no-balls keep the dot streak
    (their runs still count); a boundary off a no-ball ends the drought.
    """
    legal = state.legal_balls
    if ball.is_boundary:
        drought = 0
    elif ball.is_legal:
        drought = tracker.balls_since_boundary + 1
    else:
        drought = tracker.balls_since_boundary
    if ball.is_legal:
        dot_streak = tracker.dot_streak + 1 if ball.total_runs == 0 else 0
    else:
        dot_streak = tracker.dot_streak
    wicket_positions = tracker.wicket_positions
    fell = ball.wicket is not None and ball.wicket.kind.counts_as_wicket
    if fell:
        wicket_positions = (*wicket_positions, legal if ball.is_legal else legal + 1)
    tracker = replace(
        tracker,
        dot_streak=dot_streak,
        balls_since_boundary=drought,
        wicket_positions=wicket_positions,
        wicket_pending=tracker.wicket_pending or fell,
    )
    if not ball.is_legal:
        return tracker, None

    caps, weights = config.caps, config.weights
    window_start = legal - caps.wickets_window
    recent = sum(1 for p in wicket_positions if window_start < p <= legal)
    d = _clamp(Fraction(dot_streak, caps.dots))
    b = _clamp(Fraction(drought, caps.drought))
    w = _clamp(Fraction(recent, caps.wickets_cap))
    crr = Fraction(state.runs * BALLS_PER_OVER, legal)
    rrr: Fraction | None = None
    par: Fraction | None = None
    if state.target is not None:
        needed = state.target - state.runs
        balls_left = state.max_legal_balls - legal
        if needed <= 0:
            r = Fraction(0)
            rrr = Fraction(0)
        elif balls_left <= 0:
            r = Fraction(1)
        else:
            rrr = Fraction(needed * BALLS_PER_OVER, balls_left)
            r = _clamp((rrr - crr) / caps.rrr_gap)
    else:
        par = par_rate
        r = _clamp((par - crr) / caps.par_gap)

    total = weights.dots * d + weights.drought * b + weights.rate * r + weights.wickets * w
    pi = min(_round_half_up(PI_MAX * total), PI_MAX)
    band = config.bands.band_for(pi).name
    reading = PressureReading(
        seq=ball.seq,
        innings_no=state.innings_no,
        overs=Overs(legal),
        pi=pi,
        band=band,
        band_changed=band != tracker.band,
        dots=d,
        drought=b,
        rate=r,
        wickets=w,
        dot_streak=dot_streak,
        balls_since_boundary=drought,
        recent_wickets=recent,
        current_rate=crr,
        required_rate=rrr,
        par_rate=par,
        wicket_fell=tracker.wicket_pending,
    )
    return replace(tracker, wicket_pending=False, band=band), reading


def innings_pressure(
    deliveries: Iterable[tuple[Ball, InningsState]], config: PressureConfig, par_rate: Fraction
) -> tuple[PressureReading, ...]:
    """Readings for one innings from ``(ball, state after ball)`` pairs, in order."""
    tracker = PressureTracker()
    readings: list[PressureReading] = []
    for ball, state in deliveries:
        tracker, reading = advance(tracker, ball, state, config, par_rate)
        if reading is not None:
            readings.append(reading)
    return tuple(readings)
