"""Full scorecard and partnerships for every innings started (B4, B5)."""

from __future__ import annotations

from cricinsights.application.dto.read_models import ScorecardOut
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import innings_scorecard
from cricinsights.application.timeline import load_timeline


class GetScorecard:
    def __init__(
        self, catalog: MatchCatalogPort, store: EventStorePort, max_legal_balls: int
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls

    def __call__(self, match_id: str) -> ScorecardOut | None:
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        return ScorecardOut(
            match_id=match_id,
            last_seq=timeline.last_seq,
            innings=[innings_scorecard(record, s) for s in timeline.states],
        )
