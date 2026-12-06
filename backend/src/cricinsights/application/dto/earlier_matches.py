"""Earlier matches of the same competition and season, for "before this match" (B10, ADR 0010)."""

from __future__ import annotations

from dataclasses import dataclass

from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.dto.match_record import MatchRecord


@dataclass(frozen=True, slots=True)
class EarlierMatches:
    label: str  # e.g. "Indian Premier League 2026"
    matches: tuple[tuple[MatchRecord, tuple[BallEvent, ...]], ...] = ()
