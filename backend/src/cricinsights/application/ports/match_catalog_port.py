"""Static match facts (teams, XIs, toss, officials, result)."""

from __future__ import annotations

from typing import Protocol

from cricinsights.application.dto.match_record import MatchRecord


class MatchCatalogPort(Protocol):
    def list_matches(self) -> list[MatchRecord]: ...

    def get(self, match_id: str) -> MatchRecord | None: ...
