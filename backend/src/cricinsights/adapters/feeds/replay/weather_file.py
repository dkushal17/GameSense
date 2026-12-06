"""Load local Open-Meteo historical weather datasets without network calls (PA.11)."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from cricinsights.application.dto.weather import (
    Coordinates,
    HourlyWeatherRecord,
    WeatherDataset,
    WeatherMetadata,
    WeatherUnits,
)

_HOURLY_FIELDS = (
    "temperature_2m",
    "relative_humidity_2m",
    "dew_point_2m",
    "wind_speed_10m",
    "cloud_cover",
    "precipitation",
    "is_day",
)


class WeatherFormatError(ValueError):
    """The local weather dataset is malformed or missing required fields."""


def _tzinfo(tz_name: str, offset_seconds: int) -> tzinfo:
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(seconds=offset_seconds))


def _opt_float(value: Any, *, field_name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise WeatherFormatError(f"{field_name}: boolean is not a valid measurement")
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise WeatherFormatError(f"{field_name}: invalid numeric value {value!r}") from error
    if not math.isfinite(number):
        raise WeatherFormatError(f"{field_name}: non-finite value {value!r}")
    return number


def _opt_bool(value: Any, *, field_name: str) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    raise WeatherFormatError(f"{field_name}: expected 0, 1, or null, got {value!r}")


def _parse_timestamp(raw_ts: str, tz: tzinfo) -> datetime:
    try:
        dt = datetime.fromisoformat(raw_ts)
    except ValueError as error:
        raise WeatherFormatError(f"invalid ISO timestamp {raw_ts!r}") from error
    return dt.replace(tzinfo=tz) if dt.tzinfo is None else dt


def parse_weather_dataset(raw: dict[str, Any]) -> WeatherDataset:
    """Parse and validate a saved Open-Meteo JSON document into ``WeatherDataset``."""
    try:
        meta_raw = raw["metadata"]
        req_coords = meta_raw["requested_coordinates"]
        units_raw = raw["hourly_units"]
        hourly_raw = raw["hourly"]
        times: Sequence[str] = hourly_raw["time"]
        utc_offset_seconds = int(raw["utc_offset_seconds"])
        tz_name = str(raw["timezone"])
        tz = _tzinfo(tz_name, utc_offset_seconds)
        retrieved_raw = str(meta_raw["retrieved_at"])
        retrieved_at = datetime.fromisoformat(retrieved_raw)
        if retrieved_at.tzinfo is None:
            raise WeatherFormatError("metadata.retrieved_at must include timezone offset")

        metadata = WeatherMetadata(
            match_id_key=str(meta_raw["match_id_key"]),
            match_name=str(meta_raw["match_name"]),
            venue=str(meta_raw["venue"]),
            source=str(meta_raw["source"]),
            source_url=str(meta_raw["source_url"]),
            documentation_url=str(meta_raw["documentation_url"]),
            retrieved_at=retrieved_at,
            requested_coordinates=Coordinates(
                latitude=float(req_coords["latitude"]),
                longitude=float(req_coords["longitude"]),
            ),
            returned_coordinates=Coordinates(
                latitude=float(raw["latitude"]),
                longitude=float(raw["longitude"]),
            ),
            elevation_m=_opt_float(raw.get("elevation"), field_name="elevation"),
            timezone=tz_name,
            timezone_abbreviation=str(raw["timezone_abbreviation"]),
            utc_offset_seconds=utc_offset_seconds,
            model=str(meta_raw["model"]),
            model_reported_in_payload=bool(meta_raw["model_reported_in_payload"]),
            data_type_label=str(meta_raw["data_type_label"]),
        )
        units = WeatherUnits(
            time=str(units_raw["time"]),
            temperature_2m=str(units_raw["temperature_2m"]),
            relative_humidity_2m=str(units_raw["relative_humidity_2m"]),
            dew_point_2m=str(units_raw["dew_point_2m"]),
            wind_speed_10m=str(units_raw["wind_speed_10m"]),
            cloud_cover=str(units_raw["cloud_cover"]),
            precipitation=str(units_raw["precipitation"]),
            is_day=str(units_raw["is_day"]),
        )
    except KeyError as error:
        raise WeatherFormatError(f"missing weather field {error.args[0]!r}") from error
    except (TypeError, ValueError) as error:
        if isinstance(error, WeatherFormatError):
            raise
        raise WeatherFormatError(str(error)) from error

    n = len(times)
    for field_name in _HOURLY_FIELDS:
        series = hourly_raw.get(field_name)
        if not isinstance(series, list) or len(series) != n:
            raise WeatherFormatError(f"hourly.{field_name}: expected {n} entries")

    records = tuple(
        HourlyWeatherRecord(
            timestamp=_parse_timestamp(times[i], tz),
            temperature_c=_opt_float(hourly_raw["temperature_2m"][i], field_name="temperature_2m"),
            relative_humidity_pct=_opt_float(
                hourly_raw["relative_humidity_2m"][i], field_name="relative_humidity_2m"
            ),
            dew_point_c=_opt_float(hourly_raw["dew_point_2m"][i], field_name="dew_point_2m"),
            wind_speed_kmh=_opt_float(hourly_raw["wind_speed_10m"][i], field_name="wind_speed_10m"),
            cloud_cover_pct=_opt_float(hourly_raw["cloud_cover"][i], field_name="cloud_cover"),
            precipitation_mm=_opt_float(hourly_raw["precipitation"][i], field_name="precipitation"),
            is_day=_opt_bool(hourly_raw["is_day"][i], field_name="is_day"),
        )
        for i in range(n)
    )
    return WeatherDataset(metadata=metadata, units=units, hourly=records)


def load_weather_dataset(path: Path) -> WeatherDataset | None:
    """Read ``<weather_dir>/<match>.json`` if present, or ``None`` if no dataset exists."""
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise WeatherFormatError(f"{path.name}: invalid JSON ({error})") from error
    if not isinstance(raw, dict):
        raise WeatherFormatError(f"{path.name}: top-level value must be an object")
    return parse_weather_dataset(raw)
