"""Deterministic retrospective contextual factor scoring (A1 Micro-task 4).

Pure Python stdlib only. Reconstructs the pre-decision match situation strictly
from observations at or before ``decision.seq`` (never using future outcomes),
scores 11 documented tactical factors, and enforces ``n >= min_historical_sample``
(default ``30``) on every historical statistical claim. Directly observed facts
(boundary distances, score/wickets, RRR, remaining quota, conditions) do not
require historical samples.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from cricinsights.domain.decisions.detector import (
    DecisionConfig,
    DecisionKind,
    DeliveryDecisionInput,
    DetectedDecision,
    MatchDecisionMetadata,
)
from cricinsights.domain.decisions.historical import (
    HistoricalBatterStat,
    HistoricalBowlerStat,
    HistoricalFeatureTables,
)
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.fieldview.zones import BoundaryDimensions

BALLS_PER_OVER = 6
DEFAULT_MAX_LEGAL_BALLS = 120


class FactorStance(StrEnum):
    SUPPORTS = "supports_decision"
    OPPOSES = "opposes_decision"
    NEUTRAL = "neutral_context"
    INSUFFICIENT = "insufficient_evidence"


ALL_FACTOR_KEYS: tuple[str, ...] = (
    "available_fielding_gaps",
    "boundary_dimensions",
    "delivery_type",
    "batter_matchup_and_profile",
    "bowler_effectiveness",
    "match_pressure",
    "previous_deliveries",
    "score_and_wickets",
    "required_run_rate",
    "remaining_bowling_quota",
    "pitch_weather_dew",
)

_ATTACKING_BATTER_KINDS = frozenset(
    {
        DecisionKind.TARGETING_SHORTER_BOUNDARY,
        DecisionKind.ATTACKING_BOWLING_TYPE,
    }
)
_CONSERVATIVE_BATTER_KINDS = frozenset(
    {
        DecisionKind.STRIKE_ROTATION,
        DecisionKind.DEFENSIVE_BATTING,
        DecisionKind.DECLINING_RUN,
    }
)


@dataclass(frozen=True, slots=True)
class DecisionScoringConfig:
    """Tunable thresholds loaded from ``config/decision_explainer.yaml``."""

    max_overs_per_bowler_t20: int = 4
    batter_high_sr: float = 135.0
    batter_low_sr: float = 110.0
    batter_high_boundary_pct: float = 18.0
    batter_high_dot_pct: float = 42.0
    batter_vulnerable_bpd: float = 18.0
    batter_min_dismissals_vuln: int = 2
    bowler_strong_econ_pp_mid: float = 7.5
    bowler_expensive_econ_pp_mid: float = 9.2
    bowler_strong_econ_death: float = 9.2
    bowler_expensive_econ_death: float = 11.2
    bowler_strong_sr: float = 18.0
    pressure_high_pi: int = 60
    pressure_low_pi: int = 35
    dot_streak_pressure: int = 3
    drought_balls_pressure: int = 10
    wickets_collapsed: int = 3
    wickets_in_hand_max_fallen: int = 2
    rrr_steep_gap: float = 1.5
    rrr_comfortable_gap: float = -1.0
    powerplay_max_outer_fielders: int = 2
    shorter_boundary_max_m: float = 72.0

    def __post_init__(self) -> None:
        if self.max_overs_per_bowler_t20 < 1:
            raise InvalidConfigError(
                "decision_explainer.scoring: max_overs_per_bowler must be >= 1"
            )
        if self.batter_high_sr <= self.batter_low_sr:
            raise InvalidConfigError("decision_explainer.scoring: batter_high_sr <= batter_low_sr")


@dataclass(frozen=True, slots=True)
class PitchDewContext:
    """Observed venue pitch and weather/dew conditions for the match."""

    pitch_summary: str | None = None
    expected_pace: str | None = None
    expected_spin: str | None = None
    dew_category: str | None = None  # "Low" | "Moderate" | "High" | "Unavailable"
    dew_score: int | None = None
    dew_max_score: int | None = None
    humidity_pct: float | None = None
    weather_note: str | None = None


@dataclass(frozen=True, slots=True)
class PreDecisionSituation:
    """Match state reconstructed immediately BEFORE a decision (zero future leakage)."""

    seq: int
    innings_no: int
    over_no: int
    legal_balls_bowled: int
    max_legal_balls: int
    runs: int
    wickets: int
    target: int | None
    phase: Literal["powerplay", "middle", "death"]
    current_run_rate: float
    required_run_rate: float | None
    balls_remaining: int
    striker_id: str | None
    striker_name: str | None
    bowler_id: str | None
    bowler_name: str | None
    bowler_type: Literal["pace", "spin", "unknown"]
    bowler_style: str | None
    bowler_balls_bowled_before: int
    max_balls_per_bowler: int
    pressure_pi: int | None
    pressure_band: str | None
    dot_streak: int
    balls_since_boundary: int
    recent_wickets: int
    recent_boundaries: int
    previous_delivery_runs: int | None
    previous_delivery_zone: str | None
    previous_bowler_id: str | None
    previous_bowler_type: Literal["pace", "spin", "unknown"] | None
    decision_zone: str | None
    decision_zone_depth: Literal["inner", "outer"] | None
    field_cue_text: str | None
    delivery_line_cue: str | None
    delivery_length_cue: str | None
    delivery_variation_cue: str | None
    delivery_angle_cue: str | None
    shot_cue: str | None
    boundary: BoundaryDimensions | None
    pitch_dew: PitchDewContext | None

    @property
    def bowler_remaining_balls(self) -> int:
        return max(0, self.max_balls_per_bowler - self.bowler_balls_bowled_before)

    @property
    def rate_gap(self) -> float | None:
        if self.required_run_rate is None:
            return None
        return round(self.required_run_rate - self.current_run_rate, 2)


@dataclass(frozen=True, slots=True)
class ScoredFactor:
    """One deterministic contextual factor classification with provenance."""

    factor_key: str
    label: str
    stance: FactorStance
    is_historical: bool
    sample_size: int | None
    sample_unit: str | None
    min_sample_required: int | None
    data_source: str
    summary: str


@dataclass(frozen=True, slots=True)
class DecisionFactorAssessment:
    """Complete deterministic factor breakdown for one detected decision."""

    decision_id: str
    seq: int
    kind: DecisionKind
    situation: PreDecisionSituation
    factors: tuple[ScoredFactor, ...]
    counts: dict[FactorStance, int]


def _phase_from_over(over_no: int) -> Literal["powerplay", "middle", "death"]:
    one_based = over_no + 1
    if one_based <= 6:
        return "powerplay"
    if one_based <= 15:
        return "middle"
    return "death"


def _is_attacking_decision(decision: DetectedDecision) -> bool:
    if decision.kind in _ATTACKING_BATTER_KINDS:
        return True
    if decision.kind in _CONSERVATIVE_BATTER_KINDS:
        return False
    return decision.extracted_tags.get("aggressive") == "true"


def _observed_factor(
    key: str,
    label: str,
    stance: FactorStance,
    data_source: str,
    summary: str,
) -> ScoredFactor:
    return ScoredFactor(
        factor_key=key,
        label=label,
        stance=stance,
        is_historical=False,
        sample_size=None,
        sample_unit=None,
        min_sample_required=None,
        data_source=data_source,
        summary=summary,
    )


def _historical_factor(
    *,
    key: str,
    label: str,
    stance: FactorStance,
    sample_size: int,
    sample_unit: str,
    min_sample_required: int,
    data_source: str,
    summary: str,
) -> ScoredFactor:
    return ScoredFactor(
        factor_key=key,
        label=label,
        stance=stance,
        is_historical=True,
        sample_size=sample_size,
        sample_unit=sample_unit,
        min_sample_required=min_sample_required,
        data_source=data_source,
        summary=summary,
    )


def _score_fielding_gaps(
    decision: DetectedDecision,
    sit: PreDecisionSituation,
    cfg: DecisionScoringConfig,
) -> ScoredFactor:
    label = "Available fielding gaps"
    if decision.kind == DecisionKind.TOSS_DECISION:
        return _observed_factor(
            "available_fielding_gaps",
            label,
            FactorStance.NEUTRAL,
            "match_rules",
            "Pre-match toss precedes fielding setups.",
        )
    if sit.field_cue_text:
        return _observed_factor(
            "available_fielding_gaps",
            label,
            FactorStance.SUPPORTS,
            "verified_commentary_cue",
            f"Explicit commentary field mention ({sit.field_cue_text}) informs target zone.",
        )
    if sit.phase == "powerplay":
        stance = (
            FactorStance.SUPPORTS
            if decision.role == "batter" and _is_attacking_decision(decision)
            else FactorStance.NEUTRAL
        )
        return _observed_factor(
            "available_fielding_gaps",
            label,
            stance,
            "t20_playing_conditions",
            (
                f"Powerplay restriction allows at most {cfg.powerplay_max_outer_fielders} "
                "fielders outside the 30-yard circle, keeping outfield gaps open."
            ),
        )
    return _observed_factor(
        "available_fielding_gaps",
        label,
        FactorStance.INSUFFICIENT,
        "feed_and_commentary",
        (
            "Per-ball fielder coordinates are unavailable outside powerplay rules and "
            "explicit commentary mentions; exact fielding gaps cannot be verified."
        ),
    )


def _zone_distance_m(
    zone_name: str, boundary: BoundaryDimensions, dec_cfg: DecisionConfig
) -> tuple[str, float]:
    if zone_name in dec_cfg.square_off_zones:
        return "square off", float(boundary.off_square_m)
    if zone_name in dec_cfg.square_leg_zones:
        return "square leg", float(boundary.leg_square_m)
    if zone_name in dec_cfg.behind_zones:
        return "behind wicket", float(boundary.behind_m)
    return "straight", float(boundary.straight_m)


def _score_boundary_dimensions(
    decision: DetectedDecision,
    sit: PreDecisionSituation,
    dec_cfg: DecisionConfig,
    cfg: DecisionScoringConfig,
) -> ScoredFactor:
    label = "Shorter and longer boundaries"
    b = sit.boundary
    if b is None:
        return _observed_factor(
            "boundary_dimensions",
            label,
            FactorStance.INSUFFICIENT,
            "ground_config",
            "Boundary dimensions unavailable for this ground.",
        )

    approx = " (illustrative ground dimensions)" if b.illustrative else ""
    dims_text = (
        f"Straight {b.straight_m}m vs square {b.off_square_m}/{b.leg_square_m}m "
        f"and behind {b.behind_m}m{approx}."
    )

    if decision.role == "batter" and sit.decision_zone:
        axis, dist = _zone_distance_m(sit.decision_zone, b, dec_cfg)
        if _is_attacking_decision(decision):
            stance = (
                FactorStance.SUPPORTS
                if dist <= cfg.shorter_boundary_max_m
                else FactorStance.OPPOSES
            )
            relation = "shorter pocket" if dist <= cfg.shorter_boundary_max_m else "longer straight"
            return _observed_factor(
                "boundary_dimensions",
                label,
                stance,
                "ground_config",
                (
                    f"Targeted zone {sit.decision_zone} ({axis}, {dist:g}m) "
                    f"attacks {relation}; {dims_text}"
                ),
            )
        return _observed_factor(
            "boundary_dimensions",
            label,
            FactorStance.NEUTRAL,
            "ground_config",
            f"Shot zone {sit.decision_zone} ({axis}, {dist:g}m) on {dims_text}",
        )

    if decision.kind in (DecisionKind.BOUNCER_USAGE, DecisionKind.FIELD_PLACEMENT_MENTION):
        return _observed_factor(
            "boundary_dimensions",
            label,
            FactorStance.NEUTRAL,
            "ground_config",
            (
                f"Shorter square boundaries ({b.leg_square_m}m/{b.off_square_m}m) "
                f"require leg/off protection; {dims_text}"
            ),
        )

    return _observed_factor(
        "boundary_dimensions",
        label,
        FactorStance.NEUTRAL,
        "ground_config",
        dims_text,
    )


def _score_delivery_type(decision: DetectedDecision, sit: PreDecisionSituation) -> ScoredFactor:
    label = "Delivery type"
    if decision.kind == DecisionKind.TOSS_DECISION:
        return _observed_factor(
            "delivery_type",
            label,
            FactorStance.NEUTRAL,
            "live_match_state",
            "Pre-match toss precedes any deliveries.",
        )
    parts: list[str] = [f"{sit.bowler_name or 'Bowler'} ({sit.bowler_style or sit.bowler_type})"]
    cues = [
        c
        for c in (
            sit.delivery_variation_cue,
            sit.delivery_length_cue,
            sit.delivery_line_cue,
            sit.delivery_angle_cue,
        )
        if c
    ]
    if cues:
        parts.append("cues: " + ", ".join(cues))

    stance = FactorStance.NEUTRAL
    if sit.phase == "death" and decision.kind in (
        DecisionKind.SLOWER_DELIVERY,
        DecisionKind.YORKER_USAGE,
    ):
        stance = FactorStance.SUPPORTS
    elif decision.kind == DecisionKind.ATTACKING_BOWLING_TYPE and sit.bowler_type in (
        "pace",
        "spin",
    ):
        stance = FactorStance.NEUTRAL

    return _observed_factor(
        "delivery_type",
        label,
        stance,
        "delivery_and_commentary",
        "; ".join(parts) + ".",
    )


def _stance_from_batter_stat(
    stat: HistoricalBatterStat,
    decision: DetectedDecision,
    cfg: DecisionScoringConfig,
) -> FactorStance:
    sr = stat.strike_rate or 0.0
    bnd = stat.boundary_pct or 0.0
    bpd = stat.balls_per_dismissal
    vulnerable = (
        stat.dismissals >= cfg.batter_min_dismissals_vuln
        and bpd is not None
        and bpd <= cfg.batter_vulnerable_bpd
    )

    if decision.role == "batter":
        if _is_attacking_decision(decision):
            if sr >= cfg.batter_high_sr or bnd >= cfg.batter_high_boundary_pct:
                return FactorStance.OPPOSES if vulnerable else FactorStance.SUPPORTS
            if sr <= cfg.batter_low_sr or vulnerable:
                return FactorStance.OPPOSES
            return FactorStance.NEUTRAL
        # Conservative / rotation / defense
        if vulnerable or sr <= cfg.batter_low_sr:
            return FactorStance.SUPPORTS
        if sr >= cfg.batter_high_sr and not vulnerable:
            return FactorStance.NEUTRAL
        return FactorStance.NEUTRAL

    if decision.role in ("captain", "bowler"):
        if vulnerable or sr <= cfg.batter_low_sr:
            return FactorStance.SUPPORTS
        if sr >= cfg.batter_high_sr and not vulnerable:
            return FactorStance.OPPOSES
    return FactorStance.NEUTRAL


def _score_batter_profile(
    decision: DetectedDecision,
    sit: PreDecisionSituation,
    historical: HistoricalFeatureTables | None,
    dec_cfg: DecisionConfig,
    cfg: DecisionScoringConfig,
) -> ScoredFactor:
    label = "Batter strengths and weaknesses"
    min_n = dec_cfg.min_historical_sample
    src = historical.data_source if historical else "cricsheet_ipl_json"

    if decision.kind == DecisionKind.TOSS_DECISION:
        return _observed_factor(
            "batter_matchup_and_profile",
            label,
            FactorStance.NEUTRAL,
            "live_match_state",
            "Pre-match toss precedes batter crease matchups.",
        )

    if historical is None or not sit.striker_id:
        return _historical_factor(
            key="batter_matchup_and_profile",
            label=label,
            stance=FactorStance.INSUFFICIENT,
            sample_size=0,
            sample_unit="balls_faced",
            min_sample_required=min_n,
            data_source=src,
            summary="No historical batting feature tables available for matchup evaluation.",
        )

    matchup = (
        historical.batter_vs_bowler.get((sit.striker_id, sit.bowler_id)) if sit.bowler_id else None
    )
    if matchup is not None and matchup.stat.sample_size >= min_n:
        st = matchup.stat
        stance = _stance_from_batter_stat(st, decision, cfg)
        return _historical_factor(
            key="batter_matchup_and_profile",
            label=label,
            stance=stance,
            sample_size=st.sample_size,
            sample_unit=st.sample_unit,
            min_sample_required=min_n,
            data_source=st.data_source,
            summary=(
                f"{matchup.batter_name} vs {matchup.bowler_name}: "
                f"SR {st.strike_rate}, {st.dismissals} dismissals, "
                f"boundary {st.boundary_pct}% (n={st.sample_size} balls faced)."
            ),
        )

    by_type = historical.batter_vs_type.get((sit.striker_id, sit.bowler_type))
    if by_type is not None and sit.bowler_type != "unknown" and by_type.sample_size >= min_n:
        stance = _stance_from_batter_stat(by_type, decision, cfg)
        sub_n = matchup.stat.sample_size if matchup else 0
        return _historical_factor(
            key="batter_matchup_and_profile",
            label=label,
            stance=stance,
            sample_size=by_type.sample_size,
            sample_unit=by_type.sample_unit,
            min_sample_required=min_n,
            data_source=by_type.data_source,
            summary=(
                f"H2H matchup n={sub_n} (<{min_n}); vs {sit.bowler_type}: "
                f"SR {by_type.strike_rate}, dot {by_type.dot_pct}%, "
                f"boundary {by_type.boundary_pct}% (n={by_type.sample_size} balls faced)."
            ),
        )

    phase_stat = historical.batter_phases.get((sit.striker_id, sit.phase))
    if phase_stat is not None and phase_stat.sample_size >= min_n:
        stance = _stance_from_batter_stat(phase_stat, decision, cfg)
        return _historical_factor(
            key="batter_matchup_and_profile",
            label=label,
            stance=stance,
            sample_size=phase_stat.sample_size,
            sample_unit=phase_stat.sample_unit,
            min_sample_required=min_n,
            data_source=phase_stat.data_source,
            summary=(
                f"Matchup/type sample <{min_n}; {sit.striker_name or sit.striker_id} in "
                f"{sit.phase}: SR {phase_stat.strike_rate}, boundary {phase_stat.boundary_pct}% "
                f"(n={phase_stat.sample_size} balls faced)."
            ),
        )

    best_n = max(
        matchup.stat.sample_size if matchup else 0,
        by_type.sample_size if by_type else 0,
        phase_stat.sample_size if phase_stat else 0,
    )
    return _historical_factor(
        key="batter_matchup_and_profile",
        label=label,
        stance=FactorStance.INSUFFICIENT,
        sample_size=best_n,
        sample_unit="balls_faced",
        min_sample_required=min_n,
        data_source=src,
        summary=(
            f"Historical batter sample size (max n={best_n} balls faced) is below "
            f"minimum n>={min_n} threshold; statistical inference withheld."
        ),
    )


def _stance_from_bowler_stat(
    stat: HistoricalBowlerStat,
    phase: str,
    decision: DetectedDecision,
    cfg: DecisionScoringConfig,
) -> FactorStance:
    econ = stat.economy
    if econ is None:
        return FactorStance.NEUTRAL
    strong_e = cfg.bowler_strong_econ_death if phase == "death" else cfg.bowler_strong_econ_pp_mid
    exp_e = (
        cfg.bowler_expensive_econ_death if phase == "death" else cfg.bowler_expensive_econ_pp_mid
    )
    sr = stat.bowling_strike_rate

    strong = econ <= strong_e or (sr is not None and sr <= cfg.bowler_strong_sr and econ < exp_e)
    expensive = econ >= exp_e

    if decision.role in ("captain", "bowler"):
        if strong:
            return FactorStance.SUPPORTS
        if expensive:
            return FactorStance.OPPOSES
        return FactorStance.NEUTRAL

    # Batter perspective
    if _is_attacking_decision(decision):
        if strong:
            return FactorStance.OPPOSES
        if expensive:
            return FactorStance.SUPPORTS
    elif strong:
        return FactorStance.SUPPORTS
    return FactorStance.NEUTRAL


def _score_bowler_effectiveness(
    decision: DetectedDecision,
    sit: PreDecisionSituation,
    historical: HistoricalFeatureTables | None,
    dec_cfg: DecisionConfig,
    cfg: DecisionScoringConfig,
) -> ScoredFactor:
    label = "Bowler historical effectiveness"
    min_n = dec_cfg.min_historical_sample
    src = historical.data_source if historical else "cricsheet_ipl_json"

    if decision.kind == DecisionKind.TOSS_DECISION:
        return _observed_factor(
            "bowler_effectiveness",
            label,
            FactorStance.NEUTRAL,
            "live_match_state",
            "Pre-match toss precedes individual bowler deployment.",
        )

    if historical is None or not sit.bowler_id:
        return _historical_factor(
            key="bowler_effectiveness",
            label=label,
            stance=FactorStance.INSUFFICIENT,
            sample_size=0,
            sample_unit="legal_balls",
            min_sample_required=min_n,
            data_source=src,
            summary="No historical bowler feature tables available.",
        )

    phase_stat = historical.bowler_phases.get((sit.bowler_id, sit.phase))
    if phase_stat is not None and phase_stat.sample_size >= min_n:
        stance = _stance_from_bowler_stat(phase_stat, sit.phase, decision, cfg)
        return _historical_factor(
            key="bowler_effectiveness",
            label=label,
            stance=stance,
            sample_size=phase_stat.sample_size,
            sample_unit=phase_stat.sample_unit,
            min_sample_required=min_n,
            data_source=phase_stat.data_source,
            summary=(
                f"{sit.bowler_name or sit.bowler_id} in {sit.phase}: "
                f"econ {phase_stat.economy}, SR {phase_stat.bowling_strike_rate}, "
                f"dot {phase_stat.dot_pct}% (n={phase_stat.sample_size} legal balls)."
            ),
        )

    overall_stat = historical.bowler_overall.get(sit.bowler_id)
    if overall_stat is not None and overall_stat.sample_size >= min_n:
        stance = _stance_from_bowler_stat(overall_stat, "overall", decision, cfg)
        phase_n = phase_stat.sample_size if phase_stat else 0
        return _historical_factor(
            key="bowler_effectiveness",
            label=label,
            stance=stance,
            sample_size=overall_stat.sample_size,
            sample_unit=overall_stat.sample_unit,
            min_sample_required=min_n,
            data_source=overall_stat.data_source,
            summary=(
                f"{sit.phase} sample n={phase_n} (<{min_n}); overall IPL: "
                f"econ {overall_stat.economy}, SR {overall_stat.bowling_strike_rate}, "
                f"dot {overall_stat.dot_pct}% (n={overall_stat.sample_size} legal balls)."
            ),
        )

    best_n = max(
        phase_stat.sample_size if phase_stat else 0,
        overall_stat.sample_size if overall_stat else 0,
    )
    return _historical_factor(
        key="bowler_effectiveness",
        label=label,
        stance=FactorStance.INSUFFICIENT,
        sample_size=best_n,
        sample_unit="legal_balls",
        min_sample_required=min_n,
        data_source=src,
        summary=(
            f"Historical bowler sample (max n={best_n} legal balls) is below "
            f"minimum n>={min_n} threshold; statistical inference withheld."
        ),
    )


def _score_match_pressure(
    decision: DetectedDecision, sit: PreDecisionSituation, cfg: DecisionScoringConfig
) -> ScoredFactor:
    label = "Current match pressure"
    if sit.pressure_pi is None:
        stance = (
            FactorStance.NEUTRAL
            if decision.kind == DecisionKind.TOSS_DECISION
            else FactorStance.INSUFFICIENT
        )
        msg = (
            "Pre-match toss precedes Pressure Index."
            if decision.kind == DecisionKind.TOSS_DECISION
            else "Pre-decision Pressure Index unavailable (opening delivery or missing telemetry)."
        )
        return _observed_factor("match_pressure", label, stance, "pressure_index", msg)

    high = sit.pressure_pi >= cfg.pressure_high_pi
    low = sit.pressure_pi <= cfg.pressure_low_pi
    band_txt = f"PI {sit.pressure_pi}/100 ({sit.pressure_band or 'tracked'}) immediately prior."

    if decision.role == "batter":
        if _is_attacking_decision(decision):
            stance = FactorStance.SUPPORTS if high else FactorStance.NEUTRAL
        elif decision.kind == DecisionKind.DEFENSIVE_BATTING:
            stance = FactorStance.OPPOSES if high else FactorStance.NEUTRAL
        else:  # strike rotation / declining run
            stance = FactorStance.SUPPORTS if high else FactorStance.NEUTRAL
    elif high:
        stance = FactorStance.SUPPORTS
    elif low:
        stance = (
            FactorStance.SUPPORTS
            if decision.kind == DecisionKind.BOWLING_CHANGE
            else FactorStance.NEUTRAL
        )
    else:
        stance = FactorStance.NEUTRAL

    return _observed_factor("match_pressure", label, stance, "pressure_index", band_txt)


def _score_previous_deliveries(
    decision: DetectedDecision, sit: PreDecisionSituation, cfg: DecisionScoringConfig
) -> ScoredFactor:
    label = "Previous deliveries"
    if sit.legal_balls_bowled == 0 or sit.previous_delivery_runs is None:
        return _observed_factor(
            "previous_deliveries",
            label,
            FactorStance.NEUTRAL,
            "live_ball_stream",
            "No prior deliveries in this innings before decision.",
        )

    detail = (
        f"Prior dot streak {sit.dot_streak}, balls since boundary {sit.balls_since_boundary}, "
        f"last ball {sit.previous_delivery_runs} runs"
        + (f" ({sit.previous_delivery_zone})" if sit.previous_delivery_zone else "")
        + "."
    )

    dot_buildup = (
        sit.dot_streak >= cfg.dot_streak_pressure
        or sit.balls_since_boundary >= cfg.drought_balls_pressure
    )
    just_hit_boundary = sit.balls_since_boundary == 0 and (sit.previous_delivery_runs or 0) >= 4

    stance = FactorStance.NEUTRAL
    if decision.role == "batter":
        if _is_attacking_decision(decision):
            stance = FactorStance.SUPPORTS if dot_buildup else FactorStance.NEUTRAL
        elif decision.kind == DecisionKind.DEFENSIVE_BATTING and dot_buildup:
            stance = FactorStance.OPPOSES
    elif decision.role == "bowler":
        if just_hit_boundary and decision.kind in (
            DecisionKind.YORKER_USAGE,
            DecisionKind.SLOWER_DELIVERY,
            DecisionKind.LINE_LENGTH_CHANGE,
            DecisionKind.APPROACH_CHANGE,
        ):
            stance = FactorStance.SUPPORTS
    elif decision.kind == DecisionKind.BOWLING_CHANGE and (
        just_hit_boundary or sit.recent_boundaries >= 2
    ):
        stance = FactorStance.SUPPORTS

    return _observed_factor("previous_deliveries", label, stance, "live_ball_stream", detail)


def _score_score_and_wickets(
    decision: DetectedDecision, sit: PreDecisionSituation, cfg: DecisionScoringConfig
) -> ScoredFactor:
    label = "Score and wickets"
    if decision.kind == DecisionKind.TOSS_DECISION:
        return _observed_factor(
            "score_and_wickets",
            label,
            FactorStance.NEUTRAL,
            "live_innings_state",
            "Pre-match toss precedes scoring.",
        )

    summary = (
        f"Pre-decision {sit.runs}/{sit.wickets} after {sit.legal_balls_bowled // 6}."
        f"{sit.legal_balls_bowled % 6} overs ({sit.phase}, CRR {sit.current_run_rate:.2f})."
    )
    collapsed = sit.wickets >= cfg.wickets_collapsed and sit.phase != "death"
    plenty_in_hand = sit.wickets <= cfg.wickets_in_hand_max_fallen

    stance = FactorStance.NEUTRAL
    if decision.role == "batter":
        if _is_attacking_decision(decision):
            if plenty_in_hand or sit.phase == "death":
                stance = FactorStance.SUPPORTS
            elif collapsed:
                stance = FactorStance.OPPOSES
        elif decision.kind in (DecisionKind.DEFENSIVE_BATTING, DecisionKind.STRIKE_ROTATION):
            stance = FactorStance.SUPPORTS if collapsed else FactorStance.NEUTRAL
    elif collapsed and decision.role in ("captain", "bowler"):
        stance = FactorStance.SUPPORTS

    return _observed_factor("score_and_wickets", label, stance, "live_innings_state", summary)


def _score_required_run_rate(
    decision: DetectedDecision, sit: PreDecisionSituation, cfg: DecisionScoringConfig
) -> ScoredFactor:
    label = "Required run rate"
    if sit.innings_no == 1 or sit.required_run_rate is None or sit.target is None:
        return _observed_factor(
            "required_run_rate",
            label,
            FactorStance.NEUTRAL,
            "live_innings_state",
            "First innings (no target chase required run rate).",
        )

    gap = sit.rate_gap or 0.0
    text = (
        f"Chase target {sit.target}: RRR {sit.required_run_rate:.2f} vs CRR "
        f"{sit.current_run_rate:.2f} (gap {gap:+.2f}, {sit.balls_remaining} balls left)."
    )
    steep = gap >= cfg.rrr_steep_gap
    comfortable = gap <= cfg.rrr_comfortable_gap

    stance = FactorStance.NEUTRAL
    if decision.role == "batter":
        if _is_attacking_decision(decision):
            if steep:
                stance = FactorStance.SUPPORTS
            elif comfortable:
                stance = FactorStance.OPPOSES
        elif (
            decision.kind in (DecisionKind.DEFENSIVE_BATTING, DecisionKind.DECLINING_RUN) and steep
        ):
            stance = FactorStance.OPPOSES
        elif comfortable:
            stance = FactorStance.SUPPORTS
    elif decision.role in ("captain", "bowler") and steep:
        stance = FactorStance.SUPPORTS

    return _observed_factor("required_run_rate", label, stance, "live_innings_state", text)


def _score_remaining_quota(decision: DetectedDecision, sit: PreDecisionSituation) -> ScoredFactor:
    label = "Remaining bowling quota"
    if decision.kind == DecisionKind.TOSS_DECISION or not sit.bowler_id:
        return _observed_factor(
            "remaining_bowling_quota",
            label,
            FactorStance.NEUTRAL,
            "live_innings_state",
            "Pre-match toss precedes bowling quota usage.",
        )

    rem = sit.bowler_remaining_balls
    rem_overs_txt = f"{rem // 6}.{rem % 6}"
    bowled_overs_txt = f"{sit.bowler_balls_bowled_before // 6}.{sit.bowler_balls_bowled_before % 6}"
    text = (
        f"{sit.bowler_name or sit.bowler_id} had bowled {bowled_overs_txt} overs; "
        f"{rem_overs_txt} overs remaining before this ball ({sit.phase})."
    )
    stance = FactorStance.NEUTRAL
    if decision.kind in (DecisionKind.BOWLING_CHANGE, DecisionKind.SPIN_VS_PACE_SELECTION):
        if sit.phase == "death" and rem >= 6:
            stance = FactorStance.SUPPORTS
        elif sit.phase == "middle" and rem <= 6 and sit.legal_balls_bowled < 84:
            stance = FactorStance.OPPOSES  # Trade-off: finishing quota early before death overs
        elif rem >= 6:
            stance = FactorStance.SUPPORTS

    return _observed_factor("remaining_bowling_quota", label, stance, "live_innings_state", text)


def _score_pitch_weather_dew(
    decision: DetectedDecision,
    sit: PreDecisionSituation,
    historical: HistoricalFeatureTables | None,
    dec_cfg: DecisionConfig,
) -> ScoredFactor:
    label = "Pitch, weather and dew conditions"
    pw = sit.pitch_dew
    venue = historical.venue if historical else None

    notes: list[str] = []
    if pw and pw.pitch_summary:
        notes.append(f"Pitch: {pw.pitch_summary}")
    if pw and pw.dew_category and pw.dew_category != "Unavailable":
        dew_detail = f"Dew: {pw.dew_category}"
        if pw.dew_score is not None and pw.dew_max_score is not None:
            dew_detail += f" ({pw.dew_score}/{pw.dew_max_score})"
        notes.append(dew_detail)
    elif pw and pw.dew_category == "Unavailable":
        notes.append("Dew: unavailable (no weather telemetry)")

    if venue is not None and venue.matches_sample_size >= dec_cfg.min_historical_sample:
        notes.append(
            f"Venue history (n={venue.matches_sample_size} matches): "
            f"{venue.batting_first_wins} bat-1st wins vs {venue.chasing_wins} chase wins, "
            f"pace econ {venue.pace_economy} vs spin econ {venue.spin_economy}"
        )

    if not notes:
        return _observed_factor(
            "pitch_weather_dew",
            label,
            FactorStance.INSUFFICIENT,
            "venue_and_weather",
            "Pitch, weather, and dew telemetry unavailable for this decision.",
        )

    stance = FactorStance.NEUTRAL
    dew_high_or_mod = pw is not None and pw.dew_category in ("Moderate", "High")
    if decision.kind == DecisionKind.TOSS_DECISION:
        decision_str = decision.extracted_tags.get("toss_decision", "").lower()
        if dew_high_or_mod and decision_str == "field":
            stance = FactorStance.SUPPORTS
        elif dew_high_or_mod and decision_str == "bat":
            stance = FactorStance.OPPOSES
    elif sit.innings_no == 2 and dew_high_or_mod:
        if decision.kind == DecisionKind.SPIN_VS_PACE_SELECTION and sit.bowler_type == "spin":
            stance = FactorStance.OPPOSES
        elif decision.role == "batter" and _is_attacking_decision(decision):
            stance = FactorStance.SUPPORTS
    elif (
        decision.kind == DecisionKind.SLOWER_DELIVERY
        and pw is not None
        and pw.expected_pace
        and "slower" in pw.expected_pace.lower()
    ):
        stance = FactorStance.SUPPORTS

    return _observed_factor(
        "pitch_weather_dew",
        label,
        stance,
        "venue_and_weather",
        "; ".join(notes) + ".",
    )


def score_decision_factors(
    decision: DetectedDecision,
    situation: PreDecisionSituation,
    *,
    decision_cfg: DecisionConfig,
    scoring_cfg: DecisionScoringConfig | None = None,
    historical: HistoricalFeatureTables | None = None,
) -> DecisionFactorAssessment:
    """Deterministically score all 11 contextual factors for one detected decision."""
    cfg = scoring_cfg or DecisionScoringConfig()
    factors = (
        _score_fielding_gaps(decision, situation, cfg),
        _score_boundary_dimensions(decision, situation, decision_cfg, cfg),
        _score_delivery_type(decision, situation),
        _score_batter_profile(decision, situation, historical, decision_cfg, cfg),
        _score_bowler_effectiveness(decision, situation, historical, decision_cfg, cfg),
        _score_match_pressure(decision, situation, cfg),
        _score_previous_deliveries(decision, situation, cfg),
        _score_score_and_wickets(decision, situation, cfg),
        _score_required_run_rate(decision, situation, cfg),
        _score_remaining_quota(decision, situation),
        _score_pitch_weather_dew(decision, situation, historical, decision_cfg),
    )
    counts = {stance: 0 for stance in FactorStance}
    for factor in factors:
        counts[factor.stance] += 1
    return DecisionFactorAssessment(
        decision_id=decision.decision_id,
        seq=decision.seq,
        kind=decision.kind,
        situation=situation,
        factors=factors,
        counts=counts,
    )


@dataclass(slots=True)
class _InningsTracker:
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    dot_streak: int = 0
    balls_since_boundary: int = 0
    recent_wickets_window: list[int] = None  # type: ignore[assignment]
    recent_boundaries_window: list[int] = None  # type: ignore[assignment]
    bowler_balls: dict[str, int] = None  # type: ignore[assignment]
    previous_delivery_runs: int | None = None
    previous_delivery_zone: str | None = None
    previous_bowler_id: str | None = None
    previous_bowler_type: Literal["pace", "spin", "unknown"] | None = None

    def __post_init__(self) -> None:
        if self.recent_wickets_window is None:
            self.recent_wickets_window = []
        if self.recent_boundaries_window is None:
            self.recent_boundaries_window = []
        if self.bowler_balls is None:
            self.bowler_balls = {}


def reconstruct_pre_decision_situations(
    deliveries: Sequence[DeliveryDecisionInput],
    meta: MatchDecisionMetadata,
    *,
    scoring_cfg: DecisionScoringConfig | None = None,
    pitch_dew: PitchDewContext | None = None,
    targets_by_innings: Mapping[int, int] | None = None,
    runs_override_by_seq: Mapping[int, tuple[int, int, int]] | None = None,
    pressure_before_seq: Mapping[int, tuple[int, str]] | None = None,
    max_legal_balls: int = DEFAULT_MAX_LEGAL_BALLS,
) -> tuple[PreDecisionSituation, dict[int, PreDecisionSituation]]:
    """Build toss + pre-ball ``PreDecisionSituation`` snapshots keyed by delivery ``seq``.

    Strictly reconstructs state BEFORE each delivery ``d.seq`` so replay and scoring
    never depend on ``d``'s outcome (runs scored / wicket fell) or any later ball.
    """
    cfg = scoring_cfg or DecisionScoringConfig()
    max_balls_per_bowler = cfg.max_overs_per_bowler_t20 * BALLS_PER_OVER

    toss_sit = PreDecisionSituation(
        seq=0,
        innings_no=1,
        over_no=0,
        legal_balls_bowled=0,
        max_legal_balls=max_legal_balls,
        runs=0,
        wickets=0,
        target=None,
        phase="powerplay",
        current_run_rate=0.0,
        required_run_rate=None,
        balls_remaining=max_legal_balls,
        striker_id=None,
        striker_name=None,
        bowler_id=None,
        bowler_name=None,
        bowler_type="unknown",
        bowler_style=None,
        bowler_balls_bowled_before=0,
        max_balls_per_bowler=max_balls_per_bowler,
        pressure_pi=None,
        pressure_band=None,
        dot_streak=0,
        balls_since_boundary=0,
        recent_wickets=0,
        recent_boundaries=0,
        previous_delivery_runs=None,
        previous_delivery_zone=None,
        previous_bowler_id=None,
        previous_bowler_type=None,
        decision_zone=None,
        decision_zone_depth=None,
        field_cue_text=None,
        delivery_line_cue=None,
        delivery_length_cue=None,
        delivery_variation_cue=None,
        delivery_angle_cue=None,
        shot_cue=None,
        boundary=meta.boundary,
        pitch_dew=pitch_dew,
    )

    by_seq: dict[int, PreDecisionSituation] = {}
    trackers: dict[int, _InningsTracker] = {}

    for d in sorted(deliveries, key=lambda item: item.seq):
        tr = trackers.setdefault(d.innings_no, _InningsTracker())
        target = targets_by_innings.get(d.innings_no) if targets_by_innings else None
        if target is None and d.innings_no == 2 and 1 in trackers:
            target = trackers[1].runs + 1

        if runs_override_by_seq and d.seq in runs_override_by_seq:
            runs, wickets, legal_balls = runs_override_by_seq[d.seq]
        else:
            runs, wickets, legal_balls = tr.runs, tr.wickets, tr.legal_balls

        balls_remaining = max(0, max_legal_balls - legal_balls)
        crr = round((runs * 6.0) / legal_balls, 2) if legal_balls > 0 else 0.0
        rrr: float | None = None
        if target is not None and balls_remaining > 0:
            rrr = round(((target - runs) * 6.0) / balls_remaining, 2)

        pi_pair = pressure_before_seq.get(d.seq) if pressure_before_seq else None
        pi_val = pi_pair[0] if pi_pair else None
        pi_band = pi_pair[1] if pi_pair else None

        by_seq[d.seq] = PreDecisionSituation(
            seq=d.seq,
            innings_no=d.innings_no,
            over_no=d.over_no,
            legal_balls_bowled=legal_balls,
            max_legal_balls=max_legal_balls,
            runs=runs,
            wickets=wickets,
            target=target,
            phase=_phase_from_over(d.over_no),
            current_run_rate=crr,
            required_run_rate=rrr,
            balls_remaining=balls_remaining,
            striker_id=d.striker_id,
            striker_name=d.striker_name,
            bowler_id=d.bowler_id,
            bowler_name=d.bowler_name,
            bowler_type=d.bowler_type,
            bowler_style=d.bowler_style,
            bowler_balls_bowled_before=tr.bowler_balls.get(d.bowler_id, 0),
            max_balls_per_bowler=max_balls_per_bowler,
            pressure_pi=pi_val,
            pressure_band=pi_band,
            dot_streak=tr.dot_streak,
            balls_since_boundary=tr.balls_since_boundary,
            recent_wickets=sum(tr.recent_wickets_window[-6:]),
            recent_boundaries=sum(tr.recent_boundaries_window[-6:]),
            previous_delivery_runs=tr.previous_delivery_runs,
            previous_delivery_zone=tr.previous_delivery_zone,
            previous_bowler_id=tr.previous_bowler_id,
            previous_bowler_type=tr.previous_bowler_type,
            decision_zone=d.zone_name,
            decision_zone_depth=d.zone_depth,
            field_cue_text=None,
            delivery_line_cue=None,
            delivery_length_cue=None,
            delivery_variation_cue=None,
            delivery_angle_cue=None,
            shot_cue=None,
            boundary=meta.boundary,
            pitch_dew=pitch_dew,
        )

        # Advance tracker AFTER snapshotting pre-decision state.
        # Note: DeliveryDecisionInput omits byes/legbyes; pass ``runs_override_by_seq`` for
        # official InningsState totals.
        tr.runs += d.runs_bat + (1 if d.is_wide else 0)
        if d.is_wicket:
            tr.wickets += 1
        if d.legal_ball:
            tr.legal_balls += 1
            tr.bowler_balls[d.bowler_id] = tr.bowler_balls.get(d.bowler_id, 0) + 1
            tr.dot_streak = tr.dot_streak + 1 if d.runs_bat == 0 else 0
            tr.balls_since_boundary = 0 if d.is_boundary else tr.balls_since_boundary + 1
        tr.recent_wickets_window.append(1 if d.is_wicket else 0)
        tr.recent_boundaries_window.append(1 if d.is_boundary else 0)
        tr.previous_delivery_runs = d.runs_bat
        tr.previous_delivery_zone = d.zone_name
        tr.previous_bowler_id = d.bowler_id
        tr.previous_bowler_type = d.bowler_type

    return toss_sit, by_seq


def situation_with_decision_cues(
    base: PreDecisionSituation, decision: DetectedDecision
) -> PreDecisionSituation:
    """Attach non-outcome ``decision.extracted_tags`` cues to a pre-decision snapshot."""
    tags = decision.extracted_tags
    return PreDecisionSituation(
        seq=base.seq,
        innings_no=base.innings_no,
        over_no=base.over_no,
        legal_balls_bowled=base.legal_balls_bowled,
        max_legal_balls=base.max_legal_balls,
        runs=base.runs,
        wickets=base.wickets,
        target=base.target,
        phase=base.phase,
        current_run_rate=base.current_run_rate,
        required_run_rate=base.required_run_rate,
        balls_remaining=base.balls_remaining,
        striker_id=base.striker_id,
        striker_name=base.striker_name,
        bowler_id=base.bowler_id,
        bowler_name=base.bowler_name,
        bowler_type=base.bowler_type,
        bowler_style=base.bowler_style,
        bowler_balls_bowled_before=base.bowler_balls_bowled_before,
        max_balls_per_bowler=base.max_balls_per_bowler,
        pressure_pi=base.pressure_pi,
        pressure_band=base.pressure_band,
        dot_streak=base.dot_streak,
        balls_since_boundary=base.balls_since_boundary,
        recent_wickets=base.recent_wickets,
        recent_boundaries=base.recent_boundaries,
        previous_delivery_runs=base.previous_delivery_runs,
        previous_delivery_zone=base.previous_delivery_zone,
        previous_bowler_id=base.previous_bowler_id,
        previous_bowler_type=base.previous_bowler_type,
        decision_zone=tags.get("zone", base.decision_zone),
        decision_zone_depth=base.decision_zone_depth,
        field_cue_text=tags.get("field_cue", base.field_cue_text),
        delivery_line_cue=tags.get("line", base.delivery_line_cue),
        delivery_length_cue=tags.get("length", base.delivery_length_cue),
        delivery_variation_cue=tags.get("variation", base.delivery_variation_cue),
        delivery_angle_cue=tags.get("angle", base.delivery_angle_cue),
        shot_cue=tags.get("shot", base.shot_cue),
        boundary=base.boundary,
        pitch_dew=base.pitch_dew,
    )


def score_match_decisions(
    decisions: Sequence[DetectedDecision],
    deliveries: Sequence[DeliveryDecisionInput],
    meta: MatchDecisionMetadata,
    *,
    decision_cfg: DecisionConfig,
    scoring_cfg: DecisionScoringConfig | None = None,
    historical: HistoricalFeatureTables | None = None,
    pitch_dew: PitchDewContext | None = None,
    targets_by_innings: Mapping[int, int] | None = None,
    runs_override_by_seq: Mapping[int, tuple[int, int, int]] | None = None,
    pressure_before_seq: Mapping[int, tuple[int, str]] | None = None,
    max_legal_balls: int = DEFAULT_MAX_LEGAL_BALLS,
) -> tuple[DecisionFactorAssessment, ...]:
    """Score every detected decision strictly from prior match state and historical tables."""
    toss_sit, by_seq = reconstruct_pre_decision_situations(
        deliveries,
        meta,
        scoring_cfg=scoring_cfg,
        pitch_dew=pitch_dew,
        targets_by_innings=targets_by_innings,
        runs_override_by_seq=runs_override_by_seq,
        pressure_before_seq=pressure_before_seq,
        max_legal_balls=max_legal_balls,
    )
    results: list[DecisionFactorAssessment] = []
    for dec in decisions:
        base = toss_sit if dec.seq == 0 else by_seq[dec.seq]
        sit = situation_with_decision_cues(base, dec)
        results.append(
            score_decision_factors(
                dec,
                sit,
                decision_cfg=decision_cfg,
                scoring_cfg=scoring_cfg,
                historical=historical,
            )
        )
    return tuple(results)
