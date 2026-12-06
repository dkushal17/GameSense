"""Match timeline milestones and verified on-field dew observation DTOs (PA.11)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class InningsMilestone:
    innings_no: int
    seq_start: int
    seq_end: int
    start: datetime
    end: datetime
    source: str


@dataclass(frozen=True, slots=True)
class InningsBreak:
    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class BallClockEntry:
    seq: int
    innings_no: int
    timestamp: datetime
    is_estimated: bool
    source: str


@dataclass(frozen=True, slots=True)
class DewObservation:
    """Verified on-field or broadcast dew/wet-outfield/grip observation."""

    timestamp: datetime
    source_label: str
    source_url: str
    innings_no: int | None
    over_ref: str | None
    summary: str


@dataclass(frozen=True, slots=True)
class CheckedSource:
    label: str
    url: str
    note: str


@dataclass(frozen=True, slots=True)
class MatchTimeline:
    match_id_key: str
    timezone: str
    scheduled_start: datetime
    delivery_timestamps_available: bool
    timeline_note: str
    innings: tuple[InningsMilestone, ...]
    innings_break: InningsBreak | None
    dew_observations_status: str
    checked_sources: tuple[CheckedSource, ...]
    dew_observations: tuple[DewObservation, ...]
    ball_clock: dict[int, BallClockEntry]
