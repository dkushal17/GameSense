"""Win probability over the whole match (B12)."""

from __future__ import annotations

from cricinsights.application.dto.read_models import WinProbabilityOut
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import team_out
from cricinsights.application.timeline import load_timeline
from cricinsights.application.win_series import first_batting_ids, win_points
from cricinsights.domain.win_probability.model import FormatParams, WinProbabilityConfig


class GetWinProbability:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        config: WinProbabilityConfig,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._config = config

    def config_params(self, match_format: str) -> FormatParams:
        return self._config.params(match_format)

    def __call__(self, match_id: str) -> WinProbabilityOut | None:
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        first_id, second_id = first_batting_ids(record)
        params = self._config.params(record.match.format.value)
        return WinProbabilityOut(
            match_id=match_id,
            last_seq=timeline.last_seq,
            config_version=self._config.version,
            first_team=team_out(record.match.sheet_for(first_id)),
            second_team=team_out(record.match.sheet_for(second_id)),
            points=win_points(record, timeline, params),
        )
