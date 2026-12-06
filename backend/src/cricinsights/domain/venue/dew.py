"""Explainable dew-risk heuristic in pure stdlib Python (PA.11, A0).

Heuristic thresholds and point weights are illustrative and unvalidated — not a
scientific condensation forecast or exact dew probability.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from cricinsights.domain.errors import InvalidConfigError


@dataclass(frozen=True, slots=True)
class DewBand:
    name: str
    min_score: int
    max_score: int


@dataclass(frozen=True, slots=True)
class DewTacticalNote:
    area: str
    guidance: str


@dataclass(frozen=True, slots=True)
class MatchTacticalContext:
    """Current match state at replay time used to contextualize dew-risk notes."""

    innings_no: int | None
    batting_team_name: str
    bowling_team_name: str
    runs: int
    wickets: int
    overs_text: str
    over_number: int
    target: int | None
    runs_needed: int | None
    balls_remaining: int | None
    toss_summary: str | None
    on_field_dew_confirmed: bool
    match_finished: bool = False


@dataclass(frozen=True, slots=True)
class DewRiskConfig:
    """Versioned thresholds, point weights, and explanatory copy from ``config/conditions.yaml``."""

    spread_low_c: Decimal
    spread_mid_c: Decimal
    wind_below_kmh: Decimal
    spread_low_points: int
    spread_mid_points: int
    wind_calm_points: int
    nighttime_points: int
    bands: tuple[DewBand, ...]
    limitations: tuple[str, ...]
    tactical_implications: dict[str, tuple[DewTacticalNote, ...]]

    def __post_init__(self) -> None:
        if self.spread_low_c <= 0 or self.spread_mid_c <= self.spread_low_c:
            raise InvalidConfigError(
                "dew_risk thresholds must satisfy 0 < spread_low_c < spread_mid_c"
            )
        if self.wind_below_kmh < 0:
            raise InvalidConfigError("dew_risk wind_below_kmh must be non-negative")
        max_pts = self.spread_low_points + self.wind_calm_points + self.nighttime_points
        if self.spread_low_points < self.spread_mid_points or self.spread_mid_points < 0:
            raise InvalidConfigError(
                "dew_risk points must be non-negative with spread_low >= spread_mid"
            )
        if self.wind_calm_points < 0 or self.nighttime_points < 0:
            raise InvalidConfigError("dew_risk wind and nighttime points must be non-negative")
        if not self.bands or self.bands[0].min_score != 0 or self.bands[-1].max_score != max_pts:
            raise InvalidConfigError(f"dew_risk bands must cover 0..{max_pts}")
        for idx in range(len(self.bands) - 1):
            if self.bands[idx].max_score + 1 != self.bands[idx + 1].min_score:
                raise InvalidConfigError("dew_risk bands must be contiguous")

    @property
    def max_score(self) -> int:
        return self.spread_low_points + self.wind_calm_points + self.nighttime_points

    def classify(self, score: int) -> str:
        for band in self.bands:
            if band.min_score <= score <= band.max_score:
                return band.name
        raise ValueError(f"score {score} outside configured dew bands")


@dataclass(frozen=True, slots=True)
class WeatherInput:
    """Meteorological reading passed into the pure dew-risk estimator."""

    timestamp: datetime
    temperature_c: float | None
    dew_point_c: float | None
    wind_speed_kmh: float | None
    is_day: bool | None
    relative_humidity_pct: float | None = None
    cloud_cover_pct: float | None = None
    precipitation_mm: float | None = None


@dataclass(frozen=True, slots=True)
class DewContributingFactor:
    key: str
    label: str
    points: int
    max_points: int
    triggered: bool
    detail: str


@dataclass(frozen=True, slots=True)
class DewRiskAssessment:
    status: str  # "ok" | "missing" | "invalid"
    category: str  # "Low" | "Moderate" | "High" | "Unavailable"
    score: int | None
    max_score: int
    dew_point_depression_c: float | None
    contributing_factors: tuple[DewContributingFactor, ...]
    observation_timestamp: datetime
    data_source: str
    relative_humidity_pct: float | None
    cloud_cover_pct: float | None
    wind_speed_kmh: float | None
    temperature_c: float | None
    dew_point_c: float | None
    precipitation_mm: float | None
    is_day: bool | None
    anomalies: tuple[str, ...]
    limitations: tuple[str, ...]
    tactical_implications: tuple[DewTacticalNote, ...]


def _is_finite_float(value: float | None) -> bool:
    return value is not None and not isinstance(value, bool) and math.isfinite(value)


def _validate_inputs(reading: WeatherInput) -> tuple[str | None, str | None]:
    """Return ``(status, reason)`` if inputs are missing or invalid, else ``(None, None)``."""
    required = {
        "temperature_c": reading.temperature_c,
        "dew_point_c": reading.dew_point_c,
        "wind_speed_kmh": reading.wind_speed_kmh,
    }
    for name, val in required.items():
        if val is None:
            return "missing", f"Missing required input '{name}'."
        if isinstance(val, bool) or not math.isfinite(val):
            return "invalid", f"Non-finite input '{name}'."
    if reading.is_day is None or not isinstance(reading.is_day, bool):
        return "missing", "Missing daylight indicator 'is_day'."

    assert reading.wind_speed_kmh is not None
    if reading.wind_speed_kmh < 0:
        return "invalid", "Wind speed cannot be negative."

    for pct_name, pct_val in (
        ("relative_humidity_pct", reading.relative_humidity_pct),
        ("cloud_cover_pct", reading.cloud_cover_pct),
    ):
        if pct_val is not None:
            if isinstance(pct_val, bool) or not math.isfinite(pct_val):
                return "invalid", f"Non-finite contextual value '{pct_name}'."
            if not 0.0 <= pct_val <= 100.0:
                return "invalid", f"'{pct_name}' must be between 0 and 100%."

    precip = reading.precipitation_mm
    if precip is not None:
        if isinstance(precip, bool) or not math.isfinite(precip):
            return "invalid", "Non-finite precipitation value."
        if precip < 0:
            return "invalid", "Precipitation cannot be negative."

    return None, None


def _contextual_suffix(
    area: str,
    category: str,
    ctx: MatchTacticalContext,
) -> str:
    """Append deterministic match-context framing without assuming dew caused outcomes."""
    key = area.lower()
    unconfirmed = (
        ""
        if ctx.on_field_dew_confirmed
        else " On-field moisture remains unconfirmed, so treat this as atmospheric potential "
        "rather than proof of delivery-level effects."
    )
    if ctx.innings_no is None:
        if "captaincy" in key or "chasing" in key:
            toss_note = f" ({ctx.toss_summary})." if ctx.toss_summary else "."
            return (
                f" Pre-match risk is {category}{toss_note}"
                " Re-evaluate each hour as actual evening cooling unfolds."
            )
        return (
            f" Opening-hour historical baseline is {category} for "
            f"{ctx.bowling_team_name} vs {ctx.batting_team_name}."
        )

    phase = (
        "powerplay"
        if ctx.over_number < 6
        else ("death overs" if ctx.over_number >= 15 else "middle overs")
    )
    score_state = f"{ctx.batting_team_name} {ctx.runs}/{ctx.wickets} ({ctx.overs_text} ov, {phase})"
    if ctx.innings_no == 2 and ctx.target is not None:
        need = (
            "target achieved"
            if ctx.match_finished or (ctx.runs_needed is not None and ctx.runs_needed <= 0)
            else f"need {ctx.runs_needed} from {ctx.balls_remaining} balls"
        )
        score_state = f"{score_state}, target {ctx.target} ({need})"

    if "spin" in key or "pace" in key or "bowling" in key:
        return (
            f" Current state for {ctx.bowling_team_name}: {score_state} under {category} dew risk."
            f"{unconfirmed}"
        )
    if "chasing" in key or "captaincy" in key:
        second_innings_note = (
            " Second-innings timing does not by itself mean dew was present."
            if ctx.innings_no == 2 and category == "Low"
            else ""
        )
        return f" Match context: {score_state} (risk {category}).{second_innings_note}{unconfirmed}"
    if "fielding" in key or "outfield" in key:
        return f" Applies to {ctx.bowling_team_name} fielding during {score_state}.{unconfirmed}"
    return f" Match state: {score_state}."


def contextualize_tactical_notes(
    notes: Sequence[DewTacticalNote],
    category: str,
    context: MatchTacticalContext | None,
) -> tuple[DewTacticalNote, ...]:
    """Connect static tactical notes with deterministic live match context."""
    if context is None:
        return tuple(notes)
    return tuple(
        DewTacticalNote(
            area=n.area,
            guidance=f"{n.guidance}{_contextual_suffix(n.area, category, context)}",
        )
        for n in notes
    )


def estimate_dew_risk(
    reading: WeatherInput,
    config: DewRiskConfig,
    *,
    data_source: str,
    extra_implications: Sequence[DewTacticalNote] = (),
    match_context: MatchTacticalContext | None = None,
) -> DewRiskAssessment:
    """Compute an explainable, deterministic dew-risk assessment from historical weather values."""
    bad_status, bad_reason = _validate_inputs(reading)
    if bad_status is not None:
        limitations = (*config.limitations, f"Assessment unavailable: {bad_reason}")
        unavailable_notes = (
            *config.tactical_implications.get("Unavailable", ()),
            *extra_implications,
        )
        return DewRiskAssessment(
            status=bad_status,
            category="Unavailable",
            score=None,
            max_score=config.max_score,
            dew_point_depression_c=None,
            contributing_factors=(
                DewContributingFactor(
                    key="data",
                    label="Input validation",
                    points=0,
                    max_points=config.max_score,
                    triggered=False,
                    detail=bad_reason or "Unavailable weather data.",
                ),
            ),
            observation_timestamp=reading.timestamp,
            data_source=data_source,
            relative_humidity_pct=reading.relative_humidity_pct
            if _is_finite_float(reading.relative_humidity_pct)
            else None,
            cloud_cover_pct=reading.cloud_cover_pct
            if _is_finite_float(reading.cloud_cover_pct)
            else None,
            wind_speed_kmh=reading.wind_speed_kmh
            if _is_finite_float(reading.wind_speed_kmh)
            else None,
            temperature_c=reading.temperature_c
            if _is_finite_float(reading.temperature_c)
            else None,
            dew_point_c=reading.dew_point_c if _is_finite_float(reading.dew_point_c) else None,
            precipitation_mm=reading.precipitation_mm
            if _is_finite_float(reading.precipitation_mm)
            else None,
            is_day=reading.is_day if isinstance(reading.is_day, bool) else None,
            anomalies=(bad_status,),
            limitations=limitations,
            tactical_implications=unavailable_notes,
        )

    assert reading.temperature_c is not None
    assert reading.dew_point_c is not None
    assert reading.wind_speed_kmh is not None
    assert reading.is_day is not None

    temp_dec = Decimal(str(reading.temperature_c))
    dew_dec = Decimal(str(reading.dew_point_c))
    wind_dec = Decimal(str(reading.wind_speed_kmh))
    spread_dec = temp_dec - dew_dec
    spread_c = round(float(spread_dec), 2)

    anomalies: list[str] = []
    limitation_notes = list(config.limitations)
    if spread_dec < 0:
        anomalies.append("temperature_below_dew_point")
        limitation_notes.append(
            "Reported air temperature is below the reported dew point (negative depression); "
            "scored in the saturation (<= 2.0°C) tier with caution."
        )

    if spread_dec <= config.spread_low_c:
        spread_points = config.spread_low_points
        spread_detail = f"Spread {spread_c:.1f}°C <= {config.spread_low_c}°C saturation threshold"
    elif spread_dec <= config.spread_mid_c:
        spread_points = config.spread_mid_points
        spread_detail = (
            f"Spread {spread_c:.1f}°C within {config.spread_low_c}-{config.spread_mid_c}°C band"
        )
    else:
        spread_points = 0
        spread_detail = (
            f"Spread {spread_c:.1f}°C > {config.spread_mid_c}°C (large gap from dew point)"
        )

    wind_calm = wind_dec < config.wind_below_kmh
    wind_points = config.wind_calm_points if wind_calm else 0
    wind_detail = (
        f"Wind {reading.wind_speed_kmh:.1f} km/h < {config.wind_below_kmh} km/h "
        "(calm air favours settling)"
        if wind_calm
        else f"Wind {reading.wind_speed_kmh:.1f} km/h >= {config.wind_below_kmh} km/h "
        "(mixing reduces settling)"
    )

    nighttime = not reading.is_day
    night_points = config.nighttime_points if nighttime else 0
    night_detail = (
        "Nighttime radiative cooling conditions (is_day = 0)"
        if nighttime
        else "Daytime solar warming active (is_day = 1)"
    )

    factors = (
        DewContributingFactor(
            key="dew_point_depression",
            label="Temperature-dew point spread",
            points=spread_points,
            max_points=config.spread_low_points,
            triggered=spread_points > 0,
            detail=spread_detail,
        ),
        DewContributingFactor(
            key="wind_speed",
            label="Surface wind speed",
            points=wind_points,
            max_points=config.wind_calm_points,
            triggered=wind_points > 0,
            detail=wind_detail,
        ),
        DewContributingFactor(
            key="daylight",
            label="Nighttime cooling",
            points=night_points,
            max_points=config.nighttime_points,
            triggered=night_points > 0,
            detail=night_detail,
        ),
    )

    score = spread_points + wind_points + night_points
    category = config.classify(score)
    implications = contextualize_tactical_notes(
        (*config.tactical_implications.get(category, ()), *extra_implications),
        category,
        match_context,
    )

    return DewRiskAssessment(
        status="ok",
        category=category,
        score=score,
        max_score=config.max_score,
        dew_point_depression_c=spread_c,
        contributing_factors=factors,
        observation_timestamp=reading.timestamp,
        data_source=data_source,
        relative_humidity_pct=reading.relative_humidity_pct,
        cloud_cover_pct=reading.cloud_cover_pct,
        wind_speed_kmh=reading.wind_speed_kmh,
        temperature_c=reading.temperature_c,
        dew_point_c=reading.dew_point_c,
        precipitation_mm=reading.precipitation_mm,
        is_day=reading.is_day,
        anomalies=tuple(anomalies),
        limitations=tuple(limitation_notes),
        tactical_implications=implications,
    )
