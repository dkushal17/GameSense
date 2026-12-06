"""Read models returned by the read use cases and served by the API.

These are the shapes the frontend sees; TypeScript types are generated from them
via OpenAPI. Display values (overs, rates) are pre-formatted strings so every client
shows identical cricket notation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

MatchStatusName = Literal["upcoming", "live", "innings_break", "completed"]


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True)


# --- shared ----------------------------------------------------------------------


class TeamOut(_Model):
    id: str
    name: str
    short_name: str


class InningsScoreOut(_Model):
    innings_no: int
    team_id: str
    runs: int
    wickets: int
    overs: str
    is_complete: bool


# --- B1 match list -----------------------------------------------------------------


class MatchSummaryOut(_Model):
    id: str
    series_name: str | None
    status: MatchStatusName
    status_text: str
    home: TeamOut
    away: TeamOut
    scores: list[InningsScoreOut]
    venue: str
    start_date: str


# --- B2 live header --------------------------------------------------------------


class BatterNowOut(_Model):
    id: str
    name: str
    runs: int
    balls: int
    fours: int
    sixes: int
    on_strike: bool


class BowlerNowOut(_Model):
    id: str
    name: str
    overs: str
    maidens: int
    runs: int
    wickets: int
    economy: str


class PartnershipNowOut(_Model):
    runs: int
    balls: int


class LiveHeaderOut(_Model):
    innings_no: int
    batting_team: TeamOut
    bowling_team: TeamOut
    runs: int
    wickets: int
    overs: str
    current_run_rate: str
    target: int | None
    runs_needed: int | None
    balls_left: int | None
    required_run_rate: str | None
    batters: list[BatterNowOut]
    bowler: BowlerNowOut | None
    this_over: list[str]
    partnership: PartnershipNowOut | None
    first_innings: InningsScoreOut | None


# --- B11 match info ----------------------------------------------------------------


class PlayerOut(_Model):
    id: str
    name: str
    batting_order: int
    is_captain: bool
    is_keeper: bool


class ImpactPlayerOut(_Model):
    """An impact player substitution that has happened (IPL)."""

    player: PlayerOut
    replaced_id: str
    replaced: str
    innings_no: int
    over: int  # 1-based over in which they came on


class TeamSheetOut(_Model):
    team: TeamOut
    players: list[PlayerOut]
    """The starting XI (an impact player is not part of it)."""
    impact_player: ImpactPlayerOut | None = None
    """Shown only once the substitution has been made in the match so far."""


class MatchInfoOut(_Model):
    venue: str
    city: str | None
    start_time: str
    start_time_known: bool
    toss: str | None
    umpires: list[str]
    result: str | None
    teams: list[TeamSheetOut]


class MatchDetailOut(_Model):
    summary: MatchSummaryOut
    header: LiveHeaderOut | None
    info: MatchInfoOut
    last_seq: int
    insights: LiveInsightsOut | None = None


# --- B3 ball feed ------------------------------------------------------------------


class OverEndOut(_Model):
    over: int
    runs: int
    wickets: int
    score: str
    batters: str
    bowler: str


class AlertOut(_Model):
    """One alert a delivery triggers (B9): ``type`` is a ``config/alerts.yaml`` kind."""

    type: str
    title: str
    text: str


class BallOut(_Model):
    seq: int
    innings_no: int
    over_no: int
    label: str
    bowler: str
    batter: str
    bowler_id: str  # opens the Player Card (B10)
    batter_id: str
    chip: str
    runs: int
    is_four: bool
    is_six: bool
    is_wicket: bool
    is_extra: bool
    text: str
    score: str
    end_of_over: OverEndOut | None
    alerts: list[AlertOut] = []
    placed: bool = False  # has a Field View position (B7)


class BallsOut(_Model):
    match_id: str
    last_seq: int
    balls: list[BallOut]


# --- B4 / B5 scorecard and partnerships ----------------------------------------------


class BattingRowOut(_Model):
    id: str
    name: str
    dismissal: str
    is_out: bool
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: str


class BowlingRowOut(_Model):
    id: str
    name: str
    overs: str
    maidens: int
    runs: int
    wickets: int
    economy: str
    dots: int
    wides: int
    noballs: int


class ExtrasOut(_Model):
    byes: int
    legbyes: int
    wides: int
    noballs: int
    penalty: int
    total: int


class FallOfWicketOut(_Model):
    wicket_number: int
    runs: int
    name: str
    overs: str


class PartnershipBatterOut(_Model):
    id: str
    name: str
    runs: int
    balls: int
    share_pct: float


class PartnershipOut(_Model):
    wicket_number: int
    runs: int
    balls: int
    run_rate: str
    extras: int
    batter_a: PartnershipBatterOut
    batter_b: PartnershipBatterOut
    is_unbroken: bool


class InningsScorecardOut(_Model):
    innings_no: int
    batting_team: TeamOut
    bowling_team: TeamOut
    runs: int
    wickets: int
    overs: str
    run_rate: str
    batting: list[BattingRowOut]
    yet_to_bat: list[str]
    bowling: list[BowlingRowOut]
    extras: ExtrasOut
    fall_of_wickets: list[FallOfWicketOut]
    partnerships: list[PartnershipOut]


class ScorecardOut(_Model):
    match_id: str
    last_seq: int
    innings: list[InningsScorecardOut]


# --- B6 charts ---------------------------------------------------------------------


class ChartPointOut(_Model):
    over: int
    runs: int
    wickets: int
    cumulative_runs: int
    cumulative_wickets: int
    run_rate: float | None
    required_run_rate: float | None


class InningsChartOut(_Model):
    innings_no: int
    team: TeamOut
    points: list[ChartPointOut]


class ChartsOut(_Model):
    match_id: str
    last_seq: int
    innings: list[InningsChartOut]


# --- Pressure Index (B8) -------------------------------------------------------------


class PressureBandOut(_Model):
    name: str
    min: int
    max: int


class PressurePointOut(_Model):
    """Pressure after one legal delivery. Components ``d``, ``b``, ``r``, ``w`` are 0..1."""

    seq: int
    innings_no: int
    legal_ball: int
    overs: str
    pi: int
    band: str
    d: float
    b: float
    r: float
    w: float
    dot_streak: int
    balls_since_boundary: int
    recent_wickets: int
    run_rate: float
    required_run_rate: float | None
    par_run_rate: float | None
    wicket: bool
    reason: str | None


class InningsPressureOut(_Model):
    innings_no: int
    team: TeamOut
    points: list[PressurePointOut]
    latest_reason: str | None


class PressureOut(_Model):
    match_id: str
    last_seq: int
    config_version: str
    profile: str  # competition profile applied (ADR 0006), e.g. "IPL" or "default"
    bands: list[PressureBandOut]
    innings: list[InningsPressureOut]


# --- B12 win probability -----------------------------------------------------------------


class WinPointOut(_Model):
    """Chance of the side batting first winning, after one legal ball (``seq`` 0 = pre-match)."""

    seq: int
    innings_no: int
    match_ball: int
    overs: str
    first_team_pct: float


class WinNowOut(_Model):
    first_team: TeamOut
    second_team: TeamOut
    first_team_pct: float
    second_team_pct: float


class WinProbabilityOut(_Model):
    match_id: str
    last_seq: int
    config_version: str
    first_team: TeamOut
    second_team: TeamOut
    points: list[WinPointOut]


class LiveInsightsOut(_Model):
    """Current Pressure Index (B8) and win chance (B12) for the score header."""

    pressure: PressurePointOut | None
    pressure_reason: str | None
    pressure_reason_overs: str | None
    pressure_bands: list[PressureBandOut]
    pressure_profile: str
    win: WinNowOut


class PlayerBattingOut(_Model):
    """One batting innings in this match, so far."""

    innings_no: int
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: str | None
    dismissal: str
    is_out: bool


class PlayerBowlingOut(_Model):
    """One bowling innings in this match, so far."""

    innings_no: int
    overs: str
    maidens: int
    runs: int
    wickets: int
    economy: str | None


class BattingTotalsOut(_Model):
    innings: int
    not_outs: int
    runs: int
    balls: int
    highest: str  # "75*" when not out
    average: str | None
    strike_rate: str | None
    fours: int
    sixes: int
    fifties: int
    hundreds: int


class BowlingTotalsOut(_Model):
    innings: int
    overs: str
    maidens: int
    runs: int
    wickets: int
    economy: str | None
    average: str | None
    best: str | None


class PlayerHistoryOut(_Model):
    """Totals from earlier matches of this competition and season in our data (ADR 0010)."""

    label: str
    matches: int  # earlier matches the player was in a squad for
    matches_in_data: int  # earlier matches of the competition in our data
    batting: BattingTotalsOut | None  # None: did not bat in them
    bowling: BowlingTotalsOut | None  # None: did not bowl in them


class PlayerCardOut(_Model):
    """Player Card (B10)."""

    id: str
    name: str
    full_name: str | None  # from the optional player profile file (ADR 0010)
    team: TeamOut
    batting_hand: Literal["left", "right"] | None
    role: str | None  # e.g. "Top-order batter"; not in Cricsheet data
    bowling_style: str | None  # not in Cricsheet data
    is_captain: bool
    is_keeper: bool
    batting: list[PlayerBattingOut]
    bowling: list[PlayerBowlingOut]
    before: PlayerHistoryOut


MatchDetailOut.model_rebuild()


# --- B7 Field View ---------------------------------------------------------------------


class FieldZoneOut(_Model):
    """A sector of the drawn ground. ``name`` is the position for a right-hander,
    ``name_left`` the position a left-hander hits into there (mirrored field)."""

    id: int
    name: str
    name_left: str
    start: float
    end: float


class FieldPlayerOut(_Model):
    id: str
    name: str
    left_handed: bool


class BoundaryDimensionsOut(_Model):
    straight_m: float
    behind_m: float
    off_square_m: float
    leg_square_m: float
    inner_ring_m: float
    pitch_length_m: float
    illustrative: bool = True
    note: str = ""


class FieldBallOut(_Model):
    seq: int
    innings_no: int
    over_no: int
    label: str
    batter_id: str
    batter: str
    bowler_id: str
    bowler: str
    runs: int
    outcome: Literal["dot", "runs", "four", "six", "wicket"]
    placed: bool
    approximate: bool
    angle: float | None
    distance: float | None
    zone: int | None
    zone_name: str | None
    ground_zone: int | None
    left_handed: bool
    text: str


class ZoneTotalOut(_Model):
    zone: int
    runs: int
    balls: int
    boundaries: int
    runs_pct: float


class FieldViewOut(_Model):
    match_id: str
    last_seq: int
    config_version: str
    innings_no: int | None
    innings: list[int]
    has_placement: bool
    inner_ring: float
    boundary: BoundaryDimensionsOut | None = None
    zones: list[FieldZoneOut]
    batters: list[FieldPlayerOut]
    bowlers: list[FieldPlayerOut]
    phases: list[str]
    balls: list[FieldBallOut]
    zone_totals: list[ZoneTotalOut]
    total_balls: int
    placed_balls: int
    unplaced_runs: int


# --- A4 post-innings report (ADR 0011) ----------------------------------------------


class ReportSummaryOut(_Model):
    batting_team: TeamOut
    bowling_team: TeamOut
    runs: int
    wickets: int
    overs: str
    run_rate: str
    extras: int
    # "Target 156" after the 1st innings; the result after the last one.
    outcome: str


class ReportPhaseOut(_Model):
    name: str
    first_over: int
    last_over: int
    runs: int
    wickets: int
    overs: str
    run_rate: str | None
    dot_pct: int | None
    fours: int
    sixes: int


class ReportPressurePointOut(_Model):
    legal_ball: int
    overs: str
    pi: int
    band: str
    wicket: bool


class ReportPressureOut(_Model):
    bands: list[PressureBandOut]
    points: list[ReportPressurePointOut]
    peak: PressurePointOut | None
    high_bands: list[str]
    # Share of legal balls bowled with the Pressure Index in ``high_bands``.
    high_pct: int | None


class TurningPointOut(_Model):
    seq: int
    label: str
    text: str
    score: str
    batter: str
    batter_id: str
    bowler: str
    bowler_id: str
    placed: bool
    # The batting side's win chance (%) before and after the ball.
    before_pct: float
    after_pct: float
    change_pct: float


class ReportZoneOut(_Model):
    zone: int
    name: str
    runs: int
    balls: int
    boundaries: int
    runs_pct: float


class InningsReportOut(_Model):
    match_id: str
    last_seq: int
    config_version: str
    innings_no: int
    # Innings whose report is ready (completed innings).
    ready_innings: list[int]
    summary: ReportSummaryOut
    phases: list[ReportPhaseOut]
    pressure: ReportPressureOut
    turning_points: list[TurningPointOut]
    top_batters: list[BattingRowOut]
    top_bowlers: list[BowlingRowOut]
    best_partnership: PartnershipOut | None
    has_placement: bool
    top_zones: list[ReportZoneOut]
    # Advanced sections not built yet (A1-A3), named so the page can say so.
    coming_later: list[str]


# --- A0 venue & conditions (ADR 0012) ---------------------------------------------------


class SourceOut(_Model):
    label: str
    url: str
    licence: str | None


class PhotoOut(_Model):
    path: str
    caption: str
    credit: str
    licence: str
    url: str


class ChaseOut(_Model):
    team: str
    opponent: str
    runs: int
    wickets: int
    season: str
    date: str


class BowlerTypeOut(_Model):
    type: Literal["pace", "spin", "unknown"]
    bowlers: int
    legal_balls: int
    overs: str
    conceded: int
    wickets: int
    economy: str | None
    strike_rate: str | None
    dot_pct: int | None
    boundary_pct: int | None
    # Share of all bowler wickets at the ground taken by this type.
    wicket_share_pct: int | None
    small_sample: bool


class VenueHistoryOut(_Model):
    # Matches at this ground played before the selected match (``before``).
    before: str
    matches: int
    first_season: str | None
    last_season: str | None
    no_result: int
    ties: int
    rain_affected: int
    # Full-length decided matches, used for score averages.
    score_matches: int
    first_innings_avg: float | None
    second_innings_avg: float | None
    highest_chase: ChaseOut | None
    batting_first_wins: int
    chasing_wins: int
    batting_first_pct: int | None
    powerplay_avg: float | None
    powerplay_wickets_avg: float | None
    by_type: list[BowlerTypeOut]
    # Share of legal balls bowled by bowlers whose style is known.
    styles_known_pct: int | None
    source: SourceOut
    styles_source: SourceOut


class PitchTeamNoteOut(_Model):
    team: TeamOut
    role: Literal["batting_first", "chasing"]
    text: str


class PitchReportOut(_Model):
    number: int | None
    soil: str | None
    appearance: str | None
    grass_cover: str | None
    moisture: str | None
    expected_pace: str | None
    expected_spin: str | None
    reported_at: datetime
    reporters: str
    source: SourceOut
    quote: str
    quote_source: SourceOut
    team_notes: list[PitchTeamNoteOut]
    is_hypothetical: bool = False
    hypothetical_fields: list[str] = []


class VenueOut(_Model):
    match_id: str
    name: str
    city: str
    country: str
    latitude: float
    longitude: float
    capacity: int | None
    opened: str | None
    ends: list[str]
    surface: str | None
    centre_pitches: int | None
    facts_source: SourceOut
    photo: PhotoOut | None
    names_in_history: list[str]
    history: VenueHistoryOut
    pitch_report: PitchReportOut | None


class DewFactorOut(_Model):
    key: str
    label: str
    points: int
    max_points: int
    triggered: bool
    detail: str


class DewTacticalNoteOut(_Model):
    area: str
    guidance: str


class DewObservationOut(_Model):
    timestamp: datetime
    source_label: str
    source_url: str
    innings_no: int | None
    over_ref: str | None
    summary: str


class DewCheckedSourceOut(_Model):
    label: str
    url: str
    note: str


class DewPointInTimeOut(_Model):
    timestamp: datetime
    status: str
    category: str
    score: int | None
    max_score: int
    temperature_c: float | None
    dew_point_c: float | None
    dew_point_depression_c: float | None
    relative_humidity_pct: float | None
    wind_speed_kmh: float | None
    cloud_cover_pct: float | None
    precipitation_mm: float | None
    is_day: bool | None


class DewInningsSummaryOut(_Model):
    innings_no: int
    batting_team: TeamOut
    bowling_team: TeamOut
    status: Literal["pending", "in_progress", "completed"]
    started_at: datetime
    elapsed_until: datetime | None
    records_count: int
    peak_category: str | None
    peak_score: int | None
    latest_category: str | None
    latest_score: int | None
    min_depression_c: float | None
    max_humidity_pct: float | None
    note: str


class DewMetadataOut(_Model):
    source: str
    source_url: str
    documentation_url: str
    retrieved_at: datetime
    requested_latitude: float
    requested_longitude: float
    returned_latitude: float
    returned_longitude: float
    elevation_m: float | None
    timezone: str
    model: str
    data_type_label: str


class DewImpactOut(_Model):
    """Replay-synchronized explainable dew-risk analysis (PA.11, A0)."""

    match_id: str
    last_seq: int
    store_last_seq: int
    total_deliveries: int
    current_innings_no: int | None
    current_over_label: str | None
    match_timestamp: datetime
    timestamp_is_estimated: bool
    timestamp_label: str
    timeline_note: str
    observation_timestamp: datetime
    status: str
    category: str
    score: int | None
    max_score: int
    dew_point_depression_c: float | None
    temperature_c: float | None
    dew_point_c: float | None
    relative_humidity_pct: float | None
    wind_speed_kmh: float | None
    cloud_cover_pct: float | None
    precipitation_mm: float | None
    is_day: bool | None
    contributing_factors: list[DewFactorOut]
    limitations: list[str]
    anomalies: list[str]
    tactical_implications: list[DewTacticalNoteOut]
    timeline_series: list[DewPointInTimeOut]
    innings_summaries: list[DewInningsSummaryOut]
    observations_status: str
    observations: list[DewObservationOut]
    checked_sources: list[DewCheckedSourceOut]
    weather_metadata: DewMetadataOut


# --- A1 retrospective decision explainer (ADR 0013, PA.21) --------------------------------


class DecisionFactorOut(_Model):
    key: str
    label: str
    stance: Literal[
        "supports_decision", "opposes_decision", "neutral_context", "insufficient_evidence"
    ]
    is_historical: bool
    sample_size: int | None
    sample_unit: str | None
    min_sample_required: int | None
    data_source: str
    summary: str


class DecisionContextOut(_Model):
    """What the visuals need: the state just before the decision and the ball's cues."""

    phase: Literal["powerplay", "middle", "death"]
    score: str
    overs: str
    target: int | None
    current_run_rate: float
    required_run_rate: float | None
    pressure_pi: int | None
    pressure_band: str | None
    striker_id: str | None
    striker_name: str | None
    bowler_id: str | None
    bowler_name: str | None
    bowler_type: Literal["pace", "spin", "unknown"]
    bowler_style: str | None
    bowler_overs_before: str
    bowler_quota_overs: int
    zone_id: int | None
    zone_name: str | None
    zone_depth: Literal["inner", "outer"] | None
    # Rope distance for the zone's side of the ground; the ground file says if illustrative.
    zone_boundary_m: float | None
    zone_boundary_side: str | None
    field_cue: str | None
    line: str | None
    length: str | None
    variation: str | None
    angle: str | None
    shot: str | None


class DecisionOut(_Model):
    decision_id: str
    seq: int
    innings_no: int
    over_no: int
    ball_label: str
    role: Literal["batter", "bowler", "captain"]
    kind: str
    actor_id: str
    actor_name: str
    title: str
    concise_summary: str
    what_decision: str
    pre_decision_situation: str
    supporting_factors: list[str]
    historical_evidence: list[str]
    trade_offs: list[str]
    # Kept apart from the reasoning: one ball's result does not grade the decision.
    immediate_observed_outcome: str
    outcome_quality_note: str
    narrator_mode: str
    verified_intent_statement: str | None
    insufficient_data_notes: list[str]
    factors: list[DecisionFactorOut]
    context: DecisionContextOut
    evidence: list[str]


class BoundaryOut(_Model):
    straight_m: float
    behind_m: float
    off_square_m: float
    leg_square_m: float
    illustrative: bool
    note: str


class DecisionBriefOut(_Model):
    """One line per decision for the timeline; details come with ``?ball=``."""

    decision_id: str
    seq: int
    innings_no: int
    ball_label: str
    role: Literal["batter", "bowler", "captain"]
    kind: str
    actor_id: str
    actor_name: str
    title: str


class DecisionZoneOut(_Model):
    id: int
    name: str
    start: float  # degrees clockwise from straight, as in Field View
    end: float


class DecisionsOut(_Model):
    match_id: str
    # Decisions come only from balls up to here (the replay position or ``seq``).
    last_seq: int
    config_version: str
    min_historical_sample: int
    boundary: BoundaryOut | None
    zones: list[DecisionZoneOut]
    index: list[DecisionBriefOut]
    # Full explanations for the ball asked for (``?ball=``); empty without it.
    ball: int | None
    decisions: list[DecisionOut]
