"""One match: summary, live header (B2), main-screen insights (B8, B12) and match info (B11)."""

from __future__ import annotations

from cricinsights.application.dto.read_models import MatchDetailOut
from cricinsights.application.insights import live_insights
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import live_header, match_info, match_summary
from cricinsights.application.timeline import load_timeline
from cricinsights.domain.pressure.pressure_index import PressureConfig
from cricinsights.domain.win_probability.model import WinProbabilityConfig


class GetMatch:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        pressure_config: PressureConfig,
        win_config: WinProbabilityConfig,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._pressure_config = pressure_config
        self._win_config = win_config

    def __call__(self, match_id: str) -> MatchDetailOut | None:
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        return MatchDetailOut(
            summary=match_summary(record, timeline.states),
            header=live_header(record, timeline.states),
            info=match_info(record, timeline.last_seq),
            last_seq=timeline.last_seq,
            insights=live_insights(record, timeline, self._pressure_config, self._win_config),
        )
