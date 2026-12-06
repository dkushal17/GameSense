"""Venue facts for the prototype match (A0, ADR 0012), as loaded from the venue file."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Source:
    label: str
    url: str
    licence: str | None = None


@dataclass(frozen=True, slots=True)
class Photo:
    path: str
    caption: str
    credit: str
    licence: str
    url: str


@dataclass(frozen=True, slots=True)
class PitchReport:
    """Pre-match broadcast observations and match-specific interpretation."""

    number: int | None
    soil: str | None
    appearance: str | None
    grass_cover: str | None
    moisture: str | None
    expected_pace: str | None
    expected_spin: str | None
    reported_at: datetime
    reporters: str
    source: Source
    quote: str
    quote_source: Source
    batting_first: str
    chasing: str


@dataclass(frozen=True, slots=True)
class PitchDefaults:
    """Prototype fallback values when original pitch observations are absent (PA.8)."""

    number: int
    soil: str
    appearance: str
    grass_cover: str
    moisture: str
    expected_pace: str
    expected_spin: str
    reporters: str
    source_label: str
    quote: str
    quote_source_label: str
    batting_first: str
    chasing: str


@dataclass(frozen=True, slots=True)
class VenueInfo:
    name: str
    city: str
    country: str
    latitude: float
    longitude: float
    capacity: int | None
    opened: str | None
    ends: tuple[str, ...]
    surface: str | None
    centre_pitches: int | None
    facts_source: Source
    photo: Photo | None
    history_folder: str
    history_names: tuple[str, ...]
    history_source: Source
    pitch_report: PitchReport | None = None
