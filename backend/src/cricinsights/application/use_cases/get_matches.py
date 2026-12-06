"""List matches with their status and scores (B1)."""

from __future__ import annotations

from cricinsights.application.dto.read_models import MatchSummaryOut
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import match_summary
from cricinsights.application.timeline import load_timeline

_STATUS_ORDER = {"live": 0, "innings_break": 0, "upcoming": 1, "completed": 2}


class GetMatches:
    def __init__(
        self, catalog: MatchCatalogPort, store: EventStorePort, max_legal_balls: int
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls

    def __call__(self) -> list[MatchSummaryOut]:
        summaries = []
        for record in self._catalog.list_matches():
            loaded = load_timeline(
                self._catalog, self._store, record.match.id, self._max_legal_balls
            )
            if loaded is not None:
                summaries.append(match_summary(record, loaded[1].states))
        return sorted(summaries, key=lambda s: _STATUS_ORDER[s.status])
