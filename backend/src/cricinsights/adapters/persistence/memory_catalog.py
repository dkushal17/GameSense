"""In-memory match catalog (prototype, ADR 0004)."""

from __future__ import annotations

from collections.abc import Iterable

from cricinsights.application.dto.match_record import MatchRecord


class InMemoryMatchCatalog:
    def __init__(self, records: Iterable[MatchRecord]) -> None:
        self._records = {r.match.id: r for r in records}

    def list_matches(self) -> list[MatchRecord]:
        return list(self._records.values())

    def get(self, match_id: str) -> MatchRecord | None:
        return self._records.get(match_id)
