"""Settings from the environment and versioned YAML from ``config/``."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

from cricinsights.application.dto.venue import PitchDefaults
from cricinsights.domain.alerts.detector import AlertConfig, AlertKind, AlertTemplate
from cricinsights.domain.decisions.detector import CueRule, DecisionConfig
from cricinsights.domain.decisions.explainer import ExplanationGuardrailConfig
from cricinsights.domain.decisions.historical import (
    HistoricalBatterStat,
    HistoricalBowlerStat,
    HistoricalFeatureTables,
    HistoricalMatchupStat,
    HistoricalVenueStat,
    UnavailableHistoricalDimension,
)
from cricinsights.domain.decisions.scorer import DecisionScoringConfig
from cricinsights.domain.errors import InvalidConfigError, InvalidModelError
from cricinsights.domain.fieldview.zones import (
    BoundaryDimensions,
    DrawDistances,
    FieldZones,
    Zone,
)
from cricinsights.domain.players.stats import Milestones
from cricinsights.domain.pressure.bands import Band, Bands
from cricinsights.domain.pressure.pressure_index import (
    Caps,
    CompetitionProfile,
    PressureConfig,
    Weights,
)
from cricinsights.domain.pressure.reasons import ReasonPhrases
from cricinsights.domain.report.summary import ReportConfig
from cricinsights.domain.venue.dew import DewBand, DewRiskConfig, DewTacticalNote
from cricinsights.domain.venue.history import StyleRules
from cricinsights.domain.win_probability.model import FormatParams, WinProbabilityConfig

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Override any field with an env var, e.g. ``CRICINSIGHTS_MATCH_FILE=...``."""

    model_config = SettingsConfigDict(env_prefix="CRICINSIGHTS_", env_file=".env", extra="ignore")

    match_file: Path = REPO_ROOT / "backend" / "tests" / "fixtures" / "cricsheet" / "1535465.json"
    # Optional commentary per match: <commentary_dir>/<match file name>.txt (ADR 0009).
    commentary_dir: Path = REPO_ROOT / "backend" / "data" / "commentary"
    config_dir: Path = REPO_ROOT / "config"
    # Optional player profiles per match: <players_dir>/<match file name>.yaml (ADR 0010).
    players_dir: Path = REPO_ROOT / "backend" / "data" / "players"
    # Earlier match files of the same competition and season: "before this match" (ADR 0010).
    history_dir: Path = REPO_ROOT / "backend" / "tests" / "fixtures" / "cricsheet"
    # Optional venue per match: <venues_dir>/<match file name>.yaml (A0, ADR 0012).
    venues_dir: Path = REPO_ROOT / "backend" / "data" / "venues"
    # Optional historical weather per match: <weather_dir>/<match file name>.json (PA.11, ADR 0012).
    weather_dir: Path = REPO_ROOT / "backend" / "data" / "weather"
    # A1 pre-cut-off feature tables: <features_dir>/features_<match file name>.json (ADR 0013).
    features_dir: Path = REPO_ROOT / "ml" / "data"
    # Optional match timeline & dew observations: <conditions_dir>/<match file name>.yaml (PA.11).
    conditions_dir: Path = REPO_ROOT / "backend" / "data" / "conditions"
    # A ground's earlier matches: <venue_history_root>/<folder named in the venue file>/.
    venue_history_root: Path = REPO_ROOT / "backend" / "data" / "history"
    # Bowling styles for venue history, keyed by Cricsheet registry id (local only).
    bowling_styles_file: Path = REPO_ROOT / "backend" / "data" / "players" / "bowling_styles.yaml"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    default_replay_speed: float = 10.0
    # Real-time gap between deliveries; replay speed divides it (10x -> 4 s per ball).
    replay_seconds_per_ball: float = 40.0
    min_replay_speed: float = 1.0
    max_replay_speed: float = 240.0
    heartbeat_seconds: float = 15.0


@dataclass(frozen=True, slots=True)
class PhaseRange:
    name: str
    first_over: int
    last_over: int


@dataclass(frozen=True, slots=True)
class FormatConfig:
    total_overs: int
    phases: tuple[PhaseRange, ...]


def load_format_config(config_dir: Path, match_format: str) -> FormatConfig:
    data = yaml.safe_load((config_dir / "phases.yaml").read_text(encoding="utf-8"))
    fmt = data["formats"][match_format]
    return FormatConfig(
        total_overs=int(fmt["total_overs"]),
        phases=tuple(
            PhaseRange(p["name"], int(p["first_over"]), int(p["last_over"])) for p in fmt["phases"]
        ),
    )


PRESSURE_CONFIG_FILE = "pressure_v2.yaml"


def _fraction(value: Any) -> Fraction:
    """Exact value of a YAML number (``0.35`` -> ``7/20``), so weight sums are exact."""
    return Fraction(str(value))


def load_pressure_config(config_dir: Path, file_name: str = PRESSURE_CONFIG_FILE) -> PressureConfig:
    """Parse the Pressure Index config; the domain dataclasses validate it."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    weights, caps, reasons = data["weights"], data["caps"], data["reasons"]
    return PressureConfig(
        version=str(data["version"]),
        weights=Weights(
            dots=_fraction(weights["D"]),
            drought=_fraction(weights["B"]),
            rate=_fraction(weights["R"]),
            wickets=_fraction(weights["W"]),
        ),
        caps=Caps(
            dots=int(caps["dots"]),
            drought=int(caps["drought"]),
            rrr_gap=_fraction(caps["rrr_gap"]),
            par_gap=_fraction(caps["par_gap"]),
            wickets_window=int(caps["wickets_window"]),
            wickets_cap=int(caps["wickets_cap"]),
        ),
        bands=Bands(
            tuple(Band(str(b["name"]), int(b["min"]), int(b["max"])) for b in data["bands"])
        ),
        par_run_rates={str(k): _fraction(v) for k, v in data["par_run_rates"].items()},
        profiles=tuple(
            CompetitionProfile(
                name=str(p["name"]),
                series_prefix=str(p["series_prefix"]),
                par_run_rates={str(k): _fraction(v) for k, v in p["par_run_rates"].items()},
                dots_cap=int(p["caps"]["dots"]),
                drought_cap=int(p["caps"]["drought"]),
            )
            for p in data.get("profiles", [])
        ),
        phrases=ReasonPhrases(
            headline=str(reasons["headline"]),
            separator=str(reasons["separator"]),
            max_drivers=int(reasons["max_drivers"]),
            calm=str(reasons["calm"]),
            dots=str(reasons["dots"]),
            dot=str(reasons["dot"]),
            drought=str(reasons["drought"]),
            chase_gap=str(reasons["chase_gap"]),
            par_gap=str(reasons["par_gap"]),
            out_of_balls=str(reasons["out_of_balls"]),
            wickets=str(reasons["wickets"]),
            wicket=str(reasons["wicket"]),
        ),
    )


WIN_PROBABILITY_CONFIG_FILE = "win_probability_v1.yaml"


def load_win_probability_config(
    config_dir: Path, file_name: str = WIN_PROBABILITY_CONFIG_FILE
) -> WinProbabilityConfig:
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    return WinProbabilityConfig(
        version=str(data["version"]),
        formats={
            str(name): FormatParams(
                runs_per_ball=float(f["runs_per_ball"]),
                wicket_exponent=float(f["wicket_exponent"]),
                spread_per_sqrt_ball=float(f["spread_per_sqrt_ball"]),
                spread_floor=float(f["spread_floor"]),
            )
            for name, f in data["formats"].items()
        },
    )


ALERTS_CONFIG_FILE = "alerts.yaml"


def load_alert_config(config_dir: Path, file_name: str = ALERTS_CONFIG_FILE) -> AlertConfig:
    """Parse ``config/alerts.yaml``; unknown alert kinds or missing messages fail fast."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    known = {k.value: k for k in AlertKind}
    unknown = set(data["messages"]) - set(known)
    if unknown:
        raise InvalidConfigError(f"alerts: unknown alert kinds {sorted(unknown)}")
    return AlertConfig(
        version=str(data["version"]),
        fifty=int(data["milestones"]["fifty"]),
        hundred=int(data["milestones"]["hundred"]),
        five_for=int(data["five_for"]),
        pressure_bands=frozenset(str(b) for b in data["pressure_bands"]),
        templates={
            known[key]: AlertTemplate(title=str(m["title"]), text=str(m["text"]))
            for key, m in data["messages"].items()
        },
    )


ZONES_CONFIG_FILE = "zones.yaml"


def load_field_zones(config_dir: Path, file_name: str = ZONES_CONFIG_FILE) -> FieldZones:
    """Parse ``config/zones.yaml``; the domain checks the sectors cover 360° exactly."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    draw = data["draw"]
    b_raw = data.get("boundary")
    boundary = (
        BoundaryDimensions(
            straight_m=float(b_raw["straight_m"]),
            behind_m=float(b_raw["behind_m"]),
            off_square_m=float(b_raw["off_square_m"]),
            leg_square_m=float(b_raw["leg_square_m"]),
            inner_ring_m=float(b_raw["inner_ring_m"]),
            pitch_length_m=float(b_raw["pitch_length_m"]),
            illustrative=bool(b_raw.get("illustrative", True)),
            note=str(b_raw.get("note", "")),
        )
        if isinstance(b_raw, dict)
        else None
    )
    return FieldZones(
        version=str(data["version"]),
        zones=tuple(
            Zone(int(z["id"]), str(z["name"]), float(z["from"]), float(z["to"]))
            for z in data["zones"]
        ),
        inner_ring=float(data["inner_ring"]),
        draw=DrawDistances(
            inner=float(draw["inner"]),
            outer=float(draw["outer"]),
            four=float(draw["four"]),
            six=float(draw["six"]),
            spread_degrees=float(draw["spread_degrees"]),
            spread_distance=float(draw["spread_distance"]),
        ),
        boundary=boundary,
    )


PLAYER_CARD_CONFIG_FILE = "player_card.yaml"


def load_player_card_config(
    config_dir: Path, file_name: str = PLAYER_CARD_CONFIG_FILE
) -> Milestones:
    """Parse ``config/player_card.yaml`` (B10 milestones); bad values fail fast."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        return Milestones(int(data["milestones"]["fifty"]), int(data["milestones"]["hundred"]))
    except (InvalidModelError, KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"player_card: {error}") from error


REPORT_CONFIG_FILE = "report.yaml"


def load_report_config(config_dir: Path, file_name: str = REPORT_CONFIG_FILE) -> ReportConfig:
    """Parse ``config/report.yaml`` (A4); bad values fail fast."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        return ReportConfig(
            version=str(data["version"]),
            turning_points=int(data["turning_points"]),
            top_batters=int(data["top_batters"]),
            top_bowlers=int(data["top_bowlers"]),
            top_zones=int(data["top_zones"]),
            high_pressure_bands=tuple(str(b) for b in data["high_pressure_bands"]),
        )
    except (InvalidModelError, KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"report: {error}") from error


CONDITIONS_CONFIG_FILE = "conditions.yaml"


def load_conditions_config(config_dir: Path, file_name: str = CONDITIONS_CONFIG_FILE) -> StyleRules:
    """Parse ``config/conditions.yaml`` (A0); bad values fail fast."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        return StyleRules(
            pace_words=tuple(str(w).lower() for w in data["pace_words"]),
            spin_words=tuple(str(w).lower() for w in data["spin_words"]),
            min_balls_for_rates=int(data["min_balls_for_rates"]),
        )
    except (InvalidModelError, KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"conditions: {error}") from error


def load_pitch_defaults(config_dir: Path, file_name: str = CONDITIONS_CONFIG_FILE) -> PitchDefaults:
    """Parse ``pitch_defaults`` from ``config/conditions.yaml`` (PA.8); bad values fail fast."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        raw = data["pitch_defaults"]
        number = int(raw["number"])
        if number < 1:
            raise ValueError("pitch_defaults.number must be positive")
        fields = {
            k: str(raw[k]).strip()
            for k in (
                "soil",
                "appearance",
                "grass_cover",
                "moisture",
                "expected_pace",
                "expected_spin",
                "reporters",
                "source_label",
                "quote",
                "quote_source_label",
                "batting_first",
                "chasing",
            )
        }
        empty = [k for k, v in fields.items() if not v]
        if empty:
            raise ValueError(f"pitch_defaults fields must not be empty: {sorted(empty)}")
        return PitchDefaults(number=number, **fields)
    except (KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"conditions pitch_defaults: {error}") from error


def load_dew_config(config_dir: Path, file_name: str = CONDITIONS_CONFIG_FILE) -> DewRiskConfig:
    """Parse ``dew_risk`` from ``config/conditions.yaml`` (PA.11); bad values fail fast."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        raw = data["dew_risk"]
        th, pts = raw["thresholds"], raw["points"]
        bands = tuple(
            DewBand(name=str(b["name"]), min_score=int(b["min"]), max_score=int(b["max"]))
            for b in raw["bands"]
        )
        tactical = {
            str(cat): tuple(
                DewTacticalNote(area=str(item["area"]), guidance=str(item["guidance"]))
                for item in items
            )
            for cat, items in raw["tactical_implications"].items()
        }
        return DewRiskConfig(
            spread_low_c=Decimal(str(th["spread_low_c"])),
            spread_mid_c=Decimal(str(th["spread_mid_c"])),
            wind_below_kmh=Decimal(str(th["wind_below_kmh"])),
            spread_low_points=int(pts["spread_low"]),
            spread_mid_points=int(pts["spread_mid"]),
            wind_calm_points=int(pts["wind_calm"]),
            nighttime_points=int(pts["nighttime"]),
            bands=bands,
            limitations=tuple(str(line) for line in raw["limitations"]),
            tactical_implications=tactical,
        )
    except (InvalidConfigError, KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"conditions.dew_risk: {error}") from error


DECISION_CONFIG_FILE = "decision_explainer.yaml"


def _cue_rules(items: list[dict[str, Any]]) -> tuple[CueRule, ...]:
    return tuple(
        CueRule(
            name=str(item["name"]),
            keywords=tuple(str(kw) for kw in item["keywords"]),
            aggressive=bool(item.get("aggressive", False)),
        )
        for item in items
    )


def load_decision_config(config_dir: Path, file_name: str = DECISION_CONFIG_FILE) -> DecisionConfig:
    """Parse ``config/decision_explainer.yaml`` (A1); invalid values fail fast."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        sb = data["shorter_boundary_zones"]
        return DecisionConfig(
            version=str(data["version"]),
            min_historical_sample=int(data["min_historical_sample"]),
            square_off_zones=frozenset(str(z) for z in sb["square_off"]),
            square_leg_zones=frozenset(str(z) for z in sb["square_leg"]),
            behind_zones=frozenset(str(z) for z in sb["behind"]),
            shot_patterns=_cue_rules(data["shot_patterns"]),
            line_patterns=_cue_rules(data["line_patterns"]),
            length_patterns=_cue_rules(data["length_patterns"]),
            variation_patterns=_cue_rules(data["variation_patterns"]),
            angle_patterns=_cue_rules(data["angle_patterns"]),
            field_mention_patterns=tuple(str(p) for p in data["field_mention_patterns"]),
            decline_run_patterns=tuple(str(p) for p in data["decline_run_patterns"]),
        )
    except (InvalidConfigError, KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"decision_explainer: {error}") from error


def load_decision_scoring_config(
    config_dir: Path, file_name: str = DECISION_CONFIG_FILE
) -> DecisionScoringConfig:
    """Parse ``scoring`` from ``config/decision_explainer.yaml`` (A1 MT.4)."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        sc = data["scoring"]
        return DecisionScoringConfig(
            max_overs_per_bowler_t20=int(sc["max_overs_per_bowler_t20"]),
            batter_high_sr=float(sc["batter_high_sr"]),
            batter_low_sr=float(sc["batter_low_sr"]),
            batter_high_boundary_pct=float(sc["batter_high_boundary_pct"]),
            batter_high_dot_pct=float(sc["batter_high_dot_pct"]),
            batter_vulnerable_bpd=float(sc["batter_vulnerable_bpd"]),
            batter_min_dismissals_vuln=int(sc["batter_min_dismissals_vuln"]),
            bowler_strong_econ_pp_mid=float(sc["bowler_strong_econ_pp_mid"]),
            bowler_expensive_econ_pp_mid=float(sc["bowler_expensive_econ_pp_mid"]),
            bowler_strong_econ_death=float(sc["bowler_strong_econ_death"]),
            bowler_expensive_econ_death=float(sc["bowler_expensive_econ_death"]),
            bowler_strong_sr=float(sc["bowler_strong_sr"]),
            pressure_high_pi=int(sc["pressure_high_pi"]),
            pressure_low_pi=int(sc["pressure_low_pi"]),
            dot_streak_pressure=int(sc["dot_streak_pressure"]),
            drought_balls_pressure=int(sc["drought_balls_pressure"]),
            wickets_collapsed=int(sc["wickets_collapsed"]),
            wickets_in_hand_max_fallen=int(sc["wickets_in_hand_max_fallen"]),
            rrr_steep_gap=float(sc["rrr_steep_gap"]),
            rrr_comfortable_gap=float(sc["rrr_comfortable_gap"]),
            powerplay_max_outer_fielders=int(sc["powerplay_max_outer_fielders"]),
            shorter_boundary_max_m=float(sc["shorter_boundary_max_m"]),
        )
    except (InvalidConfigError, KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"decision_explainer.scoring: {error}") from error


def _opt_float(val: Any) -> float | None:
    return None if val is None else float(val)


def _parse_batter_stat(raw: dict[str, Any]) -> HistoricalBatterStat:
    return HistoricalBatterStat(
        sample_size=int(raw["sample_size"]),
        sample_unit=str(raw["sample_unit"]),
        data_source=str(raw["data_source"]),
        balls_faced=int(raw["balls_faced"]),
        runs=int(raw["runs"]),
        dismissals=int(raw["dismissals"]),
        strike_rate=_opt_float(raw.get("strike_rate")),
        average=_opt_float(raw.get("average")),
        dot_pct=_opt_float(raw.get("dot_pct")),
        rotation_pct=_opt_float(raw.get("rotation_pct")),
        boundary_pct=_opt_float(raw.get("boundary_pct")),
    )


def _parse_bowler_stat(raw: dict[str, Any]) -> HistoricalBowlerStat:
    return HistoricalBowlerStat(
        sample_size=int(raw["sample_size"]),
        sample_unit=str(raw["sample_unit"]),
        data_source=str(raw["data_source"]),
        legal_balls=int(raw["legal_balls"]),
        runs_conceded=int(raw["runs_conceded"]),
        wickets=int(raw["wickets"]),
        economy=_opt_float(raw.get("economy")),
        bowling_strike_rate=_opt_float(raw.get("bowling_strike_rate")),
        dot_pct=_opt_float(raw.get("dot_pct")),
        boundary_pct=_opt_float(raw.get("boundary_pct")),
    )


def load_historical_features(
    features_path: Path, player_id: Callable[[str], str] = str
) -> HistoricalFeatureTables:
    """Load precomputed ``ml/data/features_<match_id>.json`` into pure domain tables.

    The file keys players by Cricsheet registry id; ``player_id`` maps that to the
    app's player id so the tables line up with the match (A1, PA.21).
    """
    raw = json.loads(features_path.read_text(encoding="utf-8"))
    pid = player_id
    try:
        bvb: dict[tuple[str, str], HistoricalMatchupStat] = {}
        for item in raw.get("batter_vs_bowler", {}).values():
            key = (pid(str(item["batter_id"])), pid(str(item["bowler_id"])))
            bvb[key] = HistoricalMatchupStat(
                batter_id=key[0],
                batter_name=str(item["batter_name"]),
                bowler_id=key[1],
                bowler_name=str(item["bowler_name"]),
                bowler_type=str(item["bowler_type"]),
                stat=_parse_batter_stat(item),
            )

        bat_vs_type: dict[tuple[str, str], HistoricalBatterStat] = {}
        for bat_id, by_type in raw.get("batter_vs_bowling_type", {}).items():
            for btype, stat_raw in by_type.items():
                bat_vs_type[(pid(str(bat_id)), str(btype))] = _parse_batter_stat(stat_raw)

        bat_overall: dict[str, HistoricalBatterStat] = {}
        bat_phases: dict[tuple[str, str], HistoricalBatterStat] = {}
        for bat_id, pat in raw.get("batter_scoring_patterns", {}).items():
            bat_overall[pid(str(bat_id))] = _parse_batter_stat(pat["overall"])
            for phase, p_raw in pat.get("phases", {}).items():
                bat_phases[(pid(str(bat_id)), str(phase))] = _parse_batter_stat(p_raw)

        bowl_overall: dict[str, HistoricalBowlerStat] = {}
        bowl_phases: dict[tuple[str, str], HistoricalBowlerStat] = {}
        for bowl_id, pat in raw.get("bowler_phase_effectiveness", {}).items():
            bowl_overall[pid(str(bowl_id))] = _parse_bowler_stat(pat["overall"])
            for phase, p_raw in pat.get("phases", {}).items():
                bowl_phases[(pid(str(bowl_id)), str(phase))] = _parse_bowler_stat(p_raw)

        vp = raw.get("venue_performance")
        venue: HistoricalVenueStat | None = None
        if isinstance(vp, dict):
            m = vp["matches"]
            scores = vp["innings_scores"]
            bt = vp["bowling_type"]
            venue = HistoricalVenueStat(
                matches_sample_size=int(m["sample_size"]),
                scores_sample_size=int(scores["sample_size"]),
                data_source=str(m["data_source"]),
                batting_first_wins=int(m["batting_first_wins"]),
                chasing_wins=int(m["chasing_wins"]),
                first_innings_avg=_opt_float(scores.get("first_innings_avg")),
                second_innings_avg=_opt_float(scores.get("second_innings_avg")),
                pace_balls=int(bt["pace"]["sample_size"]),
                pace_economy=_opt_float(bt["pace"].get("economy")),
                pace_strike_rate=_opt_float(bt["pace"].get("bowling_strike_rate")),
                spin_balls=int(bt["spin"]["sample_size"]),
                spin_economy=_opt_float(bt["spin"].get("economy")),
                spin_strike_rate=_opt_float(bt["spin"].get("bowling_strike_rate")),
            )

        unavail: dict[str, UnavailableHistoricalDimension] = {}
        for ukey, uval in raw.get("unavailable_dimensions", {}).items():
            unavail[str(ukey)] = UnavailableHistoricalDimension(
                key=str(ukey),
                sample_size=int(uval["sample_size"]),
                sample_unit=str(uval["sample_unit"]),
                data_source=str(uval["data_source"]),
                reason=str(uval["reason"]),
            )

        return HistoricalFeatureTables(
            match_id=str(raw["match_id"]),
            cutoff_date=str(raw["cutoff_date"]),
            min_sample_size=int(raw["min_sample_size"]),
            data_source=str(raw["data_source"]),
            batter_vs_bowler=bvb,
            batter_vs_type=bat_vs_type,
            batter_overall=bat_overall,
            batter_phases=bat_phases,
            bowler_overall=bowl_overall,
            bowler_phases=bowl_phases,
            venue=venue,
            unavailable=unavail,
        )
    except (KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"historical_features: {error}") from error


def load_explanation_guardrail_config(
    config_dir: Path, file_name: str = DECISION_CONFIG_FILE
) -> ExplanationGuardrailConfig:
    """Parse ``explanation_guardrails`` from ``config/decision_explainer.yaml``."""
    data = yaml.safe_load((config_dir / file_name).read_text(encoding="utf-8"))
    try:
        eg = data["explanation_guardrails"]
        note = " ".join(str(eg["outcome_quality_note"]).split())
        if not note:
            raise ValueError("outcome_quality_note must not be empty")
        return ExplanationGuardrailConfig(
            outcome_quality_note=note,
            banned_intent_phrases=tuple(str(p) for p in eg["banned_intent_phrases"]),
            banned_future_phrases=tuple(str(p) for p in eg["banned_future_phrases"]),
        )
    except (InvalidConfigError, KeyError, TypeError, ValueError) as error:
        raise InvalidConfigError(f"decision_explainer.explanation_guardrails: {error}") from error
