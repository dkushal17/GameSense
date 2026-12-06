"""Replay-synchronized explainable dew-risk analysis use case (PA.11, A0)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from cricinsights.application.dto.conditions import InningsMilestone, MatchTimeline
from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import (
    DewCheckedSourceOut,
    DewFactorOut,
    DewImpactOut,
    DewInningsSummaryOut,
    DewMetadataOut,
    DewObservationOut,
    DewPointInTimeOut,
    DewTacticalNoteOut,
)
from cricinsights.application.dto.weather import HourlyWeatherRecord, WeatherDataset
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import team_out
from cricinsights.application.timeline import build_timeline, effective_events
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.values.overs import BALLS_PER_OVER, Overs
from cricinsights.domain.venue.dew import (
    DewRiskAssessment,
    DewRiskConfig,
    MatchTacticalContext,
    WeatherInput,
    estimate_dew_risk,
)


def _weather_input(record: HourlyWeatherRecord) -> WeatherInput:
    return WeatherInput(
        timestamp=record.timestamp,
        temperature_c=record.temperature_c,
        dew_point_c=record.dew_point_c,
        wind_speed_kmh=record.wind_speed_kmh,
        is_day=record.is_day,
        relative_humidity_pct=record.relative_humidity_pct,
        cloud_cover_pct=record.cloud_cover_pct,
        precipitation_mm=record.precipitation_mm,
    )


def _latest_at_or_before(
    hourly: tuple[HourlyWeatherRecord, ...], target: datetime
) -> HourlyWeatherRecord | None:
    target_utc = target.astimezone(UTC)
    eligible = [r for r in hourly if r.timestamp.astimezone(UTC) <= target_utc]
    return eligible[-1] if eligible else None


def _point_out(assessment: DewRiskAssessment) -> DewPointInTimeOut:
    return DewPointInTimeOut(
        timestamp=assessment.observation_timestamp,
        status=assessment.status,
        category=assessment.category,
        score=assessment.score,
        max_score=assessment.max_score,
        temperature_c=assessment.temperature_c,
        dew_point_c=assessment.dew_point_c,
        dew_point_depression_c=assessment.dew_point_depression_c,
        relative_humidity_pct=assessment.relative_humidity_pct,
        wind_speed_kmh=assessment.wind_speed_kmh,
        cloud_cover_pct=assessment.cloud_cover_pct,
        precipitation_mm=assessment.precipitation_mm,
        is_day=assessment.is_day,
    )


class GetDewImpact:
    """Compute replay-synchronized dew risk without leaking future weather or observations."""

    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        weather: WeatherDataset | None,
        match_timeline: MatchTimeline | None,
        dew_config: DewRiskConfig,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._weather = weather
        self._match_timeline = match_timeline
        self._dew_config = dew_config

    def __call__(self, match_id: str, at_seq: int | None = None) -> DewImpactOut | None:
        record = self._catalog.get(match_id)
        if record is None or self._weather is None or self._match_timeline is None:
            return None

        hourly = tuple(sorted(self._weather.hourly, key=lambda r: r.timestamp.astimezone(UTC)))
        if not hourly:
            return None

        stored = effective_events(self._store.list(UUID(match_id)))
        store_last_seq = max((e.seq for e in stored), default=0)
        eval_seq = store_last_seq if at_seq is None else min(max(0, at_seq), store_last_seq)
        played = [e for e in stored if e.seq <= eval_seq]
        ball_timeline = build_timeline(record, played, self._max_legal_balls)

        current_innings_no: int | None = None
        current_over_label: str | None = None
        if eval_seq == 0 or not played:
            match_ts = self._match_timeline.scheduled_start
            ts_estimated = False
            ts_label = "Scheduled match start (verified milestone)"
        else:
            last_event = played[-1]
            clock = self._match_timeline.ball_clock.get(eval_seq)
            current_innings_no = last_event.innings_no
            current_over_label = ball_timeline.balls[-1].label if ball_timeline.balls else None
            if clock is not None:
                match_ts = clock.timestamp
                ts_estimated = clock.is_estimated
                ts_label = (
                    "Estimated delivery time (interpolated between verified innings milestones)"
                    if clock.is_estimated
                    else "Exact delivery timestamp"
                )
            else:
                match_ts = self._match_timeline.innings[-1].end
                ts_estimated = True
                ts_label = "Estimated milestone timestamp"

        match_utc = match_ts.astimezone(UTC)
        # Future on-field observations remain hidden until replay reaches their timestamp.
        visible_obs = [
            DewObservationOut(
                timestamp=o.timestamp,
                source_label=o.source_label,
                source_url=o.source_url,
                innings_no=o.innings_no,
                over_ref=o.over_ref,
                summary=o.summary,
            )
            for o in self._match_timeline.dew_observations
            if o.timestamp.astimezone(UTC) <= match_utc
        ]
        obs_status = (
            "Verified on-field observation recorded."
            if visible_obs
            else self._match_timeline.dew_observations_status
        )

        total_deliveries = max((m.seq_end for m in self._match_timeline.innings), default=0)
        tactical_context = self._build_tactical_context(
            record=record,
            state=ball_timeline.states[-1] if ball_timeline.states else None,
            on_field_dew_confirmed=bool(visible_obs),
            match_finished=total_deliveries > 0 and eval_seq >= total_deliveries,
        )

        data_source = self._weather.metadata.data_type_label
        current_weather = _latest_at_or_before(hourly, match_ts) or hourly[0]
        current = estimate_dew_risk(
            _weather_input(current_weather),
            self._dew_config,
            data_source=data_source,
            match_context=tactical_context,
        )

        # Reveal timeline weather strictly up to current match_ts (no future leakage).
        start_floor = self._match_timeline.scheduled_start.replace(
            minute=0, second=0, microsecond=0
        )
        window_anchor = _latest_at_or_before(hourly, start_floor) or hourly[0]
        anchor_utc = window_anchor.timestamp.astimezone(UTC)
        series_records = [
            r for r in hourly if anchor_utc <= r.timestamp.astimezone(UTC) <= match_utc
        ]
        timeline_series = [
            _point_out(
                estimate_dew_risk(_weather_input(r), self._dew_config, data_source=data_source)
            )
            for r in series_records
        ]

        innings_summaries = [
            self._innings_summary(
                record=record,
                milestone=milestone,
                eval_seq=eval_seq,
                match_ts=match_ts,
                hourly=hourly,
                data_source=data_source,
            )
            for milestone in self._match_timeline.innings
        ]
        meta = self._weather.metadata
        return DewImpactOut(
            match_id=match_id,
            last_seq=eval_seq,
            store_last_seq=store_last_seq,
            total_deliveries=total_deliveries,
            current_innings_no=current_innings_no,
            current_over_label=current_over_label,
            match_timestamp=match_ts,
            timestamp_is_estimated=ts_estimated,
            timestamp_label=ts_label,
            timeline_note=self._match_timeline.timeline_note,
            observation_timestamp=current.observation_timestamp,
            status=current.status,
            category=current.category,
            score=current.score,
            max_score=current.max_score,
            dew_point_depression_c=current.dew_point_depression_c,
            temperature_c=current.temperature_c,
            dew_point_c=current.dew_point_c,
            relative_humidity_pct=current.relative_humidity_pct,
            wind_speed_kmh=current.wind_speed_kmh,
            cloud_cover_pct=current.cloud_cover_pct,
            precipitation_mm=current.precipitation_mm,
            is_day=current.is_day,
            contributing_factors=[
                DewFactorOut(
                    key=f.key,
                    label=f.label,
                    points=f.points,
                    max_points=f.max_points,
                    triggered=f.triggered,
                    detail=f.detail,
                )
                for f in current.contributing_factors
            ],
            limitations=list(current.limitations),
            anomalies=list(current.anomalies),
            tactical_implications=[
                DewTacticalNoteOut(area=n.area, guidance=n.guidance)
                for n in current.tactical_implications
            ],
            timeline_series=timeline_series,
            innings_summaries=innings_summaries,
            observations_status=obs_status,
            observations=visible_obs,
            checked_sources=[
                DewCheckedSourceOut(label=c.label, url=c.url, note=c.note)
                for c in self._match_timeline.checked_sources
            ],
            weather_metadata=DewMetadataOut(
                source=meta.source,
                source_url=meta.source_url,
                documentation_url=meta.documentation_url,
                retrieved_at=meta.retrieved_at,
                requested_latitude=meta.requested_coordinates.latitude,
                requested_longitude=meta.requested_coordinates.longitude,
                returned_latitude=meta.returned_coordinates.latitude,
                returned_longitude=meta.returned_coordinates.longitude,
                elevation_m=meta.elevation_m,
                timezone=meta.timezone,
                model=meta.model,
                data_type_label=meta.data_type_label,
            ),
        )

    def _build_tactical_context(
        self,
        *,
        record: MatchRecord,
        state: InningsState | None,
        on_field_dew_confirmed: bool,
        match_finished: bool,
    ) -> MatchTacticalContext:
        toss = record.match.toss
        toss_summary: str | None = None
        if toss is not None:
            winner = record.match.sheet_for(toss.winner_team_id).team.short_name
            toss_summary = f"{winner} won toss & chose to {toss.decision.value}"

        if state is None:
            first_plan = record.plan_for(1)
            assert first_plan is not None
            bat_name = record.match.sheet_for(first_plan.batting_team_id).team.short_name
            bowl_name = record.match.sheet_for(first_plan.bowling_team_id).team.short_name
            return MatchTacticalContext(
                innings_no=None,
                batting_team_name=bat_name,
                bowling_team_name=bowl_name,
                runs=0,
                wickets=0,
                overs_text="0.0",
                over_number=0,
                target=None,
                runs_needed=None,
                balls_remaining=None,
                toss_summary=toss_summary,
                on_field_dew_confirmed=on_field_dew_confirmed,
                match_finished=False,
            )

        bat_name = record.match.sheet_for(state.batting_team_id).team.short_name
        bowl_name = record.match.sheet_for(state.bowling_team_id).team.short_name
        runs_needed = max(0, state.target - state.runs) if state.target is not None else None
        balls_remaining = (
            max(0, self._max_legal_balls - state.legal_balls) if state.innings_no == 2 else None
        )
        return MatchTacticalContext(
            innings_no=state.innings_no,
            batting_team_name=bat_name,
            bowling_team_name=bowl_name,
            runs=state.runs,
            wickets=state.wickets,
            overs_text=str(Overs(state.legal_balls)),
            over_number=state.legal_balls // BALLS_PER_OVER,
            target=state.target,
            runs_needed=runs_needed,
            balls_remaining=balls_remaining,
            toss_summary=toss_summary,
            on_field_dew_confirmed=on_field_dew_confirmed,
            match_finished=match_finished,
        )

    def _innings_summary(
        self,
        *,
        record: MatchRecord,
        milestone: InningsMilestone,
        eval_seq: int,
        match_ts: datetime,
        hourly: tuple[HourlyWeatherRecord, ...],
        data_source: str,
    ) -> DewInningsSummaryOut:
        plan = record.plan_for(milestone.innings_no)
        assert plan is not None
        bat_team = team_out(record.match.sheet_for(plan.batting_team_id))
        bowl_team = team_out(record.match.sheet_for(plan.bowling_team_id))

        if eval_seq < milestone.seq_start:
            return DewInningsSummaryOut(
                innings_no=milestone.innings_no,
                batting_team=bat_team,
                bowling_team=bowl_team,
                status="pending",
                started_at=milestone.start,
                elapsed_until=None,
                records_count=0,
                peak_category=None,
                peak_score=None,
                latest_category=None,
                latest_score=None,
                min_depression_c=None,
                max_humidity_pct=None,
                note="Innings has not started at this replay position.",
            )

        status: Literal["in_progress", "completed"] = (
            "completed" if eval_seq >= milestone.seq_end else "in_progress"
        )
        elapsed_until = (
            milestone.end if match_ts.astimezone(UTC) > milestone.end.astimezone(UTC) else match_ts
        )
        start_hour = _latest_at_or_before(hourly, milestone.start) or hourly[0]
        start_utc = start_hour.timestamp.astimezone(UTC)
        end_utc = elapsed_until.astimezone(UTC)
        records = [r for r in hourly if start_utc <= r.timestamp.astimezone(UTC) <= end_utc]
        assessments = [
            estimate_dew_risk(_weather_input(r), self._dew_config, data_source=data_source)
            for r in records
        ]
        valid = [a for a in assessments if a.score is not None]
        if not valid:
            return DewInningsSummaryOut(
                innings_no=milestone.innings_no,
                batting_team=bat_team,
                bowling_team=bowl_team,
                status=status,
                started_at=milestone.start,
                elapsed_until=elapsed_until,
                records_count=len(records),
                peak_category="Unavailable",
                peak_score=None,
                latest_category="Unavailable",
                latest_score=None,
                min_depression_c=None,
                max_humidity_pct=None,
                note="Weather values unavailable for elapsed play in this innings.",
            )

        peak = max(valid, key=lambda a: a.score or 0)
        latest = valid[-1]
        spreads = [a.dew_point_depression_c for a in valid if a.dew_point_depression_c is not None]
        humidities = [a.relative_humidity_pct for a in valid if a.relative_humidity_pct is not None]
        min_spread = min(spreads) if spreads else None
        max_rh = max(humidities) if humidities else None
        return DewInningsSummaryOut(
            innings_no=milestone.innings_no,
            batting_team=bat_team,
            bowling_team=bowl_team,
            status=status,
            started_at=milestone.start,
            elapsed_until=elapsed_until,
            records_count=len(records),
            peak_category=peak.category,
            peak_score=peak.score,
            latest_category=latest.category,
            latest_score=latest.score,
            min_depression_c=min_spread,
            max_humidity_pct=max_rh,
            note=(
                f"Computed from {len(records)} hourly record(s) up to elapsed play "
                f"(peak {peak.category}, score {peak.score}/{peak.max_score})."
            ),
        )
