"""Pressure Index series per innings (B8), folded from the event log + pressure config."""

from __future__ import annotations

from cricinsights.application.dto.read_models import PressureOut
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import innings_pressure_out, pressure_bands
from cricinsights.application.timeline import load_timeline
from cricinsights.domain.pressure.pressure_index import PressureConfig, innings_pressure


class GetPressure:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        config: PressureConfig,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._config = config

    def __call__(self, match_id: str, innings_no: int | None = None) -> PressureOut | None:
        """``None`` for an unknown match. ``innings_no`` keeps only that innings."""
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        config = self._config.for_series(record.match.series_name)  # ADR 0006
        par_rate = config.par_rate(record.match.format.value)
        innings = []
        for state in timeline.states:
            if innings_no is not None and state.innings_no != innings_no:
                continue
            deliveries = [d for d in timeline.deliveries if d[0].innings_no == state.innings_no]
            readings = innings_pressure(deliveries, config, par_rate)
            innings.append(
                innings_pressure_out(
                    record, state.innings_no, state.batting_team_id, readings, config
                )
            )
        return PressureOut(
            match_id=match_id,
            last_seq=timeline.last_seq,
            config_version=config.version,
            profile=config.profile,
            bands=pressure_bands(config.bands),
            innings=innings,
        )
