"""Alerts each delivery triggers (B9, ADR 0008), keyed by ``seq``. Pure."""

from __future__ import annotations

from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import AlertOut
from cricinsights.application.timeline import Timeline
from cricinsights.domain.alerts.detector import (
    Alert,
    AlertConfig,
    ball_alerts,
    pressure_alert,
)
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.pressure.pressure_index import PressureConfig, innings_pressure


def alerts_by_seq(
    record: MatchRecord,
    timeline: Timeline,
    alert_config: AlertConfig,
    pressure_config: PressureConfig,
) -> dict[int, list[AlertOut]]:
    """Ball alerts from the state before/after each delivery, plus pressure-band entries.

    Pressure uses the match's competition profile (ADR 0006).
    """
    pressure_config = pressure_config.for_series(record.match.series_name)
    par_rate = pressure_config.par_rate(record.match.format.value)
    found: dict[int, list[Alert]] = {}
    before: InningsState | None = None
    for ball, after in timeline.deliveries:
        if before is not None and before.innings_no != ball.innings_no:
            before = None
        found.setdefault(ball.seq, []).extend(
            ball_alerts(before, ball, after, record.names, alert_config)
        )
        before = after
    for innings_no in sorted({b.innings_no for b, _ in timeline.deliveries}):
        deliveries = [d for d in timeline.deliveries if d[0].innings_no == innings_no]
        previous: str | None = None
        for reading in innings_pressure(deliveries, pressure_config, par_rate):
            alert = pressure_alert(previous, reading, pressure_config, alert_config)
            if alert is not None:
                found.setdefault(reading.seq, []).append(alert)
            previous = reading.band
    return {
        seq: [AlertOut(type=a.kind.value, title=a.title, text=a.text) for a in alerts]
        for seq, alerts in found.items()
        if alerts
    }
