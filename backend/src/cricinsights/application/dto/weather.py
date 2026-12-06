"""Historical weather dataset DTOs for prototype conditions (PA.11, ADR 0012)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Coordinates:
    latitude: float
    longitude: float


@dataclass(frozen=True, slots=True)
class WeatherUnits:
    time: str
    temperature_2m: str
    relative_humidity_2m: str
    dew_point_2m: str
    wind_speed_10m: str
    cloud_cover: str
    precipitation: str
    is_day: str


@dataclass(frozen=True, slots=True)
class HourlyWeatherRecord:
    """One hourly record from historical reanalysis/model output; missing values remain None."""

    timestamp: datetime
    temperature_c: float | None
    relative_humidity_pct: float | None
    dew_point_c: float | None
    wind_speed_kmh: float | None
    cloud_cover_pct: float | None
    precipitation_mm: float | None
    is_day: bool | None


@dataclass(frozen=True, slots=True)
class WeatherMetadata:
    match_id_key: str
    match_name: str
    venue: str
    source: str
    source_url: str
    documentation_url: str
    retrieved_at: datetime
    requested_coordinates: Coordinates
    returned_coordinates: Coordinates
    elevation_m: float | None
    timezone: str
    timezone_abbreviation: str
    utc_offset_seconds: int
    model: str
    model_reported_in_payload: bool
    data_type_label: str


@dataclass(frozen=True, slots=True)
class WeatherDataset:
    metadata: WeatherMetadata
    units: WeatherUnits
    hourly: tuple[HourlyWeatherRecord, ...]
