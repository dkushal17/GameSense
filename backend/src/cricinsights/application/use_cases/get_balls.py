"""Ball-by-ball feed (B3), optionally only balls after ``since_seq`` (gap resync).

Each ball carries the alerts it triggered (B9, ADR 0008).
"""

from __future__ import annotations

from cricinsights.application.alerts import alerts_by_seq
from cricinsights.application.dto.read_models import BallsOut
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.timeline import load_timeline
from cricinsights.domain.alerts.detector import AlertConfig
from cricinsights.domain.pressure.pressure_index import PressureConfig


class GetBalls:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        alert_config: AlertConfig,
        pressure_config: PressureConfig,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._alert_config = alert_config
        self._pressure_config = pressure_config

    def __call__(
        self, match_id: str, since_seq: int = 0, innings_no: int | None = None
    ) -> BallsOut | None:
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        alerts = alerts_by_seq(record, timeline, self._alert_config, self._pressure_config)
        balls = [
            b.model_copy(update={"alerts": alerts.get(b.seq, [])})
            for b in timeline.balls
            if b.seq > since_seq and (innings_no is None or b.innings_no == innings_no)
        ]
        return BallsOut(match_id=match_id, last_seq=timeline.last_seq, balls=balls)
