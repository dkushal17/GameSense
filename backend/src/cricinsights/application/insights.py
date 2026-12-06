"""Current Pressure Index and win chance for the match's main screen (B8, B12). Pure."""

from __future__ import annotations

from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import LiveInsightsOut, WinNowOut
from cricinsights.application.presenters import (
    innings_pressure_out,
    pressure_bands,
    team_out,
)
from cricinsights.application.timeline import Timeline
from cricinsights.application.win_series import PERCENT, first_batting_ids, win_points
from cricinsights.domain.pressure.pressure_index import PressureConfig, innings_pressure
from cricinsights.domain.win_probability.model import WinProbabilityConfig


def live_insights(
    record: MatchRecord,
    timeline: Timeline,
    pressure_config: PressureConfig,
    win_config: WinProbabilityConfig,
) -> LiveInsightsOut:
    match_format = record.match.format.value
    pressure_config = pressure_config.for_series(record.match.series_name)  # ADR 0006
    point = reason = reason_overs = None
    if timeline.states:
        state = timeline.states[-1]
        deliveries = [d for d in timeline.deliveries if d[0].innings_no == state.innings_no]
        readings = innings_pressure(
            deliveries, pressure_config, pressure_config.par_rate(match_format)
        )
        innings = innings_pressure_out(
            record, state.innings_no, state.batting_team_id, readings, pressure_config
        )
        point = innings.points[-1] if innings.points else None
        changes = [p for p in innings.points if p.reason is not None]
        if changes:
            reason, reason_overs = changes[-1].reason, changes[-1].overs
    first_id, second_id = first_batting_ids(record)
    first_pct = win_points(record, timeline, win_config.params(match_format))[-1].first_team_pct
    return LiveInsightsOut(
        pressure=point,
        pressure_reason=reason,
        pressure_reason_overs=reason_overs,
        pressure_bands=pressure_bands(pressure_config.bands),
        pressure_profile=pressure_config.profile,
        win=WinNowOut(
            first_team=team_out(record.match.sheet_for(first_id)),
            second_team=team_out(record.match.sheet_for(second_id)),
            first_team_pct=first_pct,
            second_team_pct=round(PERCENT - first_pct, 1),
        ),
    )
