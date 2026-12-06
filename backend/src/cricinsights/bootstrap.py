"""The only place that builds adapters and injects them into use cases."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.adapters.feeds.replay.commentary_file import load_commentary
from cricinsights.adapters.feeds.replay.conditions_file import load_match_timeline
from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file, person_id_for
from cricinsights.adapters.feeds.replay.history import load_earlier_matches
from cricinsights.adapters.feeds.replay.players_file import load_player_profiles
from cricinsights.adapters.feeds.replay.venue_history import (
    load_bowling_styles,
    load_venue_history,
    load_venue_info,
)
from cricinsights.adapters.feeds.replay.weather_file import load_weather_dataset
from cricinsights.adapters.messaging.memory_broadcaster import InMemoryBroadcaster
from cricinsights.adapters.parsing.commentary_parser import CommentaryParser, load_phrase_map
from cricinsights.adapters.persistence.memory_catalog import InMemoryMatchCatalog
from cricinsights.adapters.persistence.memory_event_store import InMemoryEventStore
from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.use_cases.explain_decisions import ExplainDecisions
from cricinsights.application.use_cases.get_balls import GetBalls
from cricinsights.application.use_cases.get_charts import GetCharts
from cricinsights.application.use_cases.get_decisions import GetDecisions
from cricinsights.application.use_cases.get_dew_impact import GetDewImpact
from cricinsights.application.use_cases.get_fieldview import GetFieldView
from cricinsights.application.use_cases.get_innings_report import GetInningsReport
from cricinsights.application.use_cases.get_match import GetMatch
from cricinsights.application.use_cases.get_matches import GetMatches
from cricinsights.application.use_cases.get_player_card import GetPlayerCard
from cricinsights.application.use_cases.get_pressure import GetPressure
from cricinsights.application.use_cases.get_scorecard import GetScorecard
from cricinsights.application.use_cases.get_venue import GetVenue
from cricinsights.application.use_cases.get_win_probability import GetWinProbability
from cricinsights.application.use_cases.ingest_ball_event import IngestBallEvent
from cricinsights.config import (
    Settings,
    load_alert_config,
    load_conditions_config,
    load_decision_config,
    load_decision_scoring_config,
    load_dew_config,
    load_explanation_guardrail_config,
    load_field_zones,
    load_format_config,
    load_historical_features,
    load_pitch_defaults,
    load_player_card_config,
    load_pressure_config,
    load_report_config,
    load_win_probability_config,
)
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.fieldview.zones import FieldZones
from cricinsights.domain.report.summary import Phase
from cricinsights.domain.values.overs import BALLS_PER_OVER


@dataclass(frozen=True)
class Container:
    settings: Settings
    record: MatchRecord
    replay_events: tuple[BallEvent, ...]
    max_legal_balls: int
    field_zones: FieldZones
    catalog: InMemoryMatchCatalog
    store: InMemoryEventStore
    broadcaster: InMemoryBroadcaster
    ingest: IngestBallEvent
    get_matches: GetMatches
    get_match: GetMatch
    get_scorecard: GetScorecard
    get_balls: GetBalls
    get_charts: GetCharts
    get_fieldview: GetFieldView
    get_pressure: GetPressure
    get_win_probability: GetWinProbability
    get_player_card: GetPlayerCard
    get_report: GetInningsReport
    get_venue: GetVenue
    get_dew_impact: GetDewImpact
    get_decisions: GetDecisions


def build_container(settings: Settings | None = None) -> Container:
    settings = settings or Settings()
    loaded = load_match_file(settings.match_file)
    fmt = load_format_config(settings.config_dir, loaded.record.match.format.value)
    pressure_config = load_pressure_config(settings.config_dir)
    pressure_config.par_rate(loaded.record.match.format.value)  # fail fast on a missing format
    win_config = load_win_probability_config(settings.config_dir)
    win_config.params(loaded.record.match.format.value)  # fail fast on a missing format
    alert_config = load_alert_config(settings.config_dir)
    unknown_bands = alert_config.pressure_bands - {b.name for b in pressure_config.bands.bands}
    if unknown_bands:  # fail fast: alert bands must be Pressure Index bands
        raise InvalidConfigError(f"alerts: unknown pressure bands {sorted(unknown_bands)}")
    report_config = load_report_config(settings.config_dir)
    unknown_report_bands = set(report_config.high_pressure_bands) - {
        b.name for b in pressure_config.bands.bands
    }
    if unknown_report_bands:  # fail fast: report bands must be Pressure Index bands
        raise InvalidConfigError(f"report: unknown pressure bands {sorted(unknown_report_bands)}")
    field_zones = load_field_zones(settings.config_dir)
    parser = CommentaryParser(load_phrase_map(settings.config_dir, field_zones), field_zones)
    record, events = load_commentary(  # ADR 0009: optional, adds placement + hands
        settings.commentary_dir / f"{settings.match_file.stem}.txt",
        loaded.record,
        loaded.events,
        parser,
    )
    record = load_player_profiles(  # ADR 0010: optional role, hand, bowling style
        settings.players_dir / f"{settings.match_file.stem}.yaml", record
    )
    store = InMemoryEventStore()
    broadcaster = InMemoryBroadcaster()
    catalog = InMemoryMatchCatalog([record])
    max_legal_balls = fmt.total_overs * BALLS_PER_OVER
    reads = (catalog, store, max_legal_balls)
    get_scorecard = GetScorecard(*reads)
    get_fieldview = GetFieldView(
        *reads, field_zones, {p.name: (p.first_over, p.last_over) for p in fmt.phases}
    )
    get_pressure = GetPressure(*reads, pressure_config)
    get_win_probability = GetWinProbability(*reads, win_config)
    venue = load_venue_info(settings.venues_dir / f"{settings.match_file.stem}.yaml")
    weather_dataset = load_weather_dataset(
        settings.weather_dir / f"{settings.match_file.stem}.json"
    )
    match_timeline = load_match_timeline(
        settings.conditions_dir / f"{settings.match_file.stem}.yaml"
    )
    dew_config = load_dew_config(settings.config_dir)
    powerplay = next((p for p in fmt.phases if p.name == "powerplay"), None)
    features_file = settings.features_dir / f"features_{settings.match_file.stem}.json"
    decision_config = load_decision_config(settings.config_dir)
    historical = (
        load_historical_features(features_file, person_id_for)
        if features_file.exists()
        else None
    )
    explainer = ExplainDecisions(  # A1, ADR 0013; no narrator: deterministic text only
        decision_cfg=decision_config,
        scoring_cfg=load_decision_scoring_config(settings.config_dir),
        guardrails=load_explanation_guardrail_config(settings.config_dir),
        historical=historical,
    )

    def pressure_after(match_id: str) -> dict[int, tuple[int, str]]:
        p = get_pressure(match_id)
        return {pt.seq: (pt.pi, pt.band) for inn in p.innings for pt in inn.points} if p else {}

    return Container(
        settings=settings,
        record=record,
        replay_events=events,
        max_legal_balls=max_legal_balls,
        field_zones=field_zones,
        catalog=catalog,
        store=store,
        broadcaster=broadcaster,
        ingest=IngestBallEvent(store, broadcaster),
        get_matches=GetMatches(*reads),
        get_match=GetMatch(*reads, pressure_config, win_config),
        get_scorecard=get_scorecard,
        get_balls=GetBalls(*reads, alert_config, pressure_config),
        get_charts=GetCharts(*reads),
        get_fieldview=get_fieldview,
        get_pressure=get_pressure,
        get_win_probability=get_win_probability,
        get_player_card=GetPlayerCard(  # ADR 0010
            *reads,
            lambda: load_earlier_matches(settings.history_dir, settings.match_file),
            load_player_card_config(settings.config_dir),
        ),
        get_report=GetInningsReport(  # A4, ADR 0011
            *reads,
            report_config,
            [Phase(p.name, p.first_over, p.last_over) for p in fmt.phases],
            get_scorecard,
            get_pressure,
            get_win_probability,
            get_fieldview,
        ),
        get_venue=GetVenue(  # A0, ADR 0012
            catalog,
            venue,
            lambda: (
                load_venue_history(
                    settings.venue_history_root / venue.history_folder, set(venue.history_names)
                )
                if venue
                else ()
            ),
            lambda: load_bowling_styles(settings.bowling_styles_file),
            load_conditions_config(settings.config_dir),
            powerplay.last_over if powerplay else 6,
            load_pitch_defaults(settings.config_dir),
        ),
        get_dew_impact=GetDewImpact(  # PA.11, A0
            *reads,
            weather_dataset,
            match_timeline,
            dew_config,
        ),
        get_decisions=GetDecisions(  # PA.21, A1
            catalog,
            store,
            field_zones,
            lambda: load_bowling_styles(settings.bowling_styles_file),
            load_conditions_config(settings.config_dir),
            explainer,
            pressure_after,
            decision_config.version,
        ),
    )
