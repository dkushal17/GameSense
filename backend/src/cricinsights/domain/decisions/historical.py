"""Pure-stdlib historical feature domain models for A1 contextual factor scoring.

Loaded outside ``domain/`` from pre-cutoff serialized feature tables
(e.g., ``ml/data/features_1535465.json``). Never performs I/O here.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class HistoricalBatterStat:
    """Historical batter performance overall, by phase, or vs bowling type."""

    sample_size: int
    sample_unit: str
    data_source: str
    balls_faced: int
    runs: int
    dismissals: int
    strike_rate: float | None
    average: float | None
    dot_pct: float | None
    rotation_pct: float | None
    boundary_pct: float | None

    @property
    def balls_per_dismissal(self) -> float | None:
        if self.dismissals <= 0 or self.balls_faced <= 0:
            return None
        return round(self.balls_faced / self.dismissals, 2)


@dataclass(frozen=True, slots=True)
class HistoricalMatchupStat:
    """Historical batter-vs-bowler matchup record."""

    batter_id: str
    batter_name: str
    bowler_id: str
    bowler_name: str
    bowler_type: str
    stat: HistoricalBatterStat


@dataclass(frozen=True, slots=True)
class HistoricalBowlerStat:
    """Historical bowler performance overall or in a phase."""

    sample_size: int
    sample_unit: str
    data_source: str
    legal_balls: int
    runs_conceded: int
    wickets: int
    economy: float | None
    bowling_strike_rate: float | None
    dot_pct: float | None
    boundary_pct: float | None


@dataclass(frozen=True, slots=True)
class HistoricalVenueStat:
    """Historical venue profile summary (pre-cutoff)."""

    matches_sample_size: int
    scores_sample_size: int
    data_source: str
    batting_first_wins: int
    chasing_wins: int
    first_innings_avg: float | None
    second_innings_avg: float | None
    pace_balls: int
    pace_economy: float | None
    pace_strike_rate: float | None
    spin_balls: int
    spin_economy: float | None
    spin_strike_rate: float | None


@dataclass(frozen=True, slots=True)
class UnavailableHistoricalDimension:
    """Explicit marker when Cricsheet lacks a historical tracking dimension."""

    key: str
    sample_size: int
    sample_unit: str
    data_source: str
    reason: str


@dataclass(frozen=True, slots=True)
class HistoricalFeatureTables:
    """Container of pre-cutoff historical feature tables passed into factor scoring."""

    match_id: str
    cutoff_date: str
    min_sample_size: int
    data_source: str
    batter_vs_bowler: dict[tuple[str, str], HistoricalMatchupStat] = field(default_factory=dict)
    batter_vs_type: dict[tuple[str, str], HistoricalBatterStat] = field(default_factory=dict)
    batter_overall: dict[str, HistoricalBatterStat] = field(default_factory=dict)
    batter_phases: dict[tuple[str, str], HistoricalBatterStat] = field(default_factory=dict)
    bowler_overall: dict[str, HistoricalBowlerStat] = field(default_factory=dict)
    bowler_phases: dict[tuple[str, str], HistoricalBowlerStat] = field(default_factory=dict)
    venue: HistoricalVenueStat | None = None
    unavailable: dict[str, UnavailableHistoricalDimension] = field(default_factory=dict)
