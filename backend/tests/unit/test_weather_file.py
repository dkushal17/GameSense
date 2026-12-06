"""Unit tests for the local Open-Meteo historical weather dataset and loader (PA.11 MT.1)."""

from __future__ import annotations

import copy
import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from cricinsights.adapters.feeds.replay.weather_file import (
    WeatherFormatError,
    load_weather_dataset,
    parse_weather_dataset,
)
from cricinsights.config import Settings

IST = timezone(timedelta(hours=5, minutes=30))


def test_shipped_final_weather_dataset_has_all_required_metadata_and_hours() -> None:
    path = Settings().weather_dir / "1535465.json"
    dataset = load_weather_dataset(path)
    assert dataset is not None

    meta = dataset.metadata
    assert meta.match_id_key == "1535465"
    assert meta.source == "Open-Meteo Historical Weather API"
    assert meta.source_url.startswith("https://archive-api.open-meteo.com/v1/archive?")
    assert "latitude=23.0919" in meta.source_url
    assert "longitude=72.5975" in meta.source_url
    assert "timezone=Asia%2FKolkata" in meta.source_url
    assert meta.documentation_url == "https://open-meteo.com/en/docs/historical-weather-api"
    assert meta.requested_coordinates.latitude == pytest.approx(23.0919)
    assert meta.requested_coordinates.longitude == pytest.approx(72.5975)
    assert meta.returned_coordinates.latitude != meta.requested_coordinates.latitude
    assert meta.returned_coordinates.longitude != meta.requested_coordinates.longitude
    assert meta.timezone == "Asia/Kolkata"
    assert meta.utc_offset_seconds == 19800
    assert meta.retrieved_at.tzinfo is not None
    assert "best_match" in meta.model
    assert "historical model-based weather data" in meta.data_type_label.lower()
    assert "not direct measurements inside the stadium" in meta.data_type_label.lower()

    assert dataset.units.temperature_2m == "°C"
    assert dataset.units.relative_humidity_2m == "%"
    assert dataset.units.dew_point_2m == "°C"
    assert dataset.units.wind_speed_10m == "km/h"
    assert dataset.units.cloud_cover == "%"
    assert dataset.units.precipitation == "mm"

    assert len(dataset.hourly) == 24
    first, last = dataset.hourly[0], dataset.hourly[-1]
    assert first.timestamp == datetime(2026, 5, 31, 0, 0, tzinfo=IST)
    assert last.timestamp == datetime(2026, 5, 31, 23, 0, tzinfo=IST)

    # Check the match evening window (19:00-23:00 IST) converts cleanly to UTC.
    r19 = dataset.hourly[19]
    assert r19.timestamp.astimezone(UTC) == datetime(2026, 5, 31, 13, 30, tzinfo=UTC)
    assert r19.temperature_c == 33.7
    assert r19.dew_point_c == 23.5
    assert r19.wind_speed_kmh == 11.4
    assert r19.is_day is False

    r23 = dataset.hourly[23]
    assert r23.temperature_c == 30.7
    assert r23.dew_point_c == 25.7


def test_missing_weather_file_returns_none(tmp_path: Path) -> None:
    assert load_weather_dataset(tmp_path / "missing.json") is None


def test_missing_hourly_values_are_preserved_as_none_never_fabricated() -> None:
    raw = json.loads((Settings().weather_dir / "1535465.json").read_text(encoding="utf-8"))
    edited = copy.deepcopy(raw)
    edited["hourly"]["dew_point_2m"][19] = None
    edited["hourly"]["wind_speed_10m"][19] = None
    edited["hourly"]["is_day"][19] = None

    dataset = parse_weather_dataset(edited)
    r19 = dataset.hourly[19]
    assert r19.temperature_c == 33.7
    assert r19.dew_point_c is None
    assert r19.wind_speed_kmh is None
    assert r19.is_day is None


def test_rejects_mismatched_hourly_length_and_invalid_values() -> None:
    raw = json.loads((Settings().weather_dir / "1535465.json").read_text(encoding="utf-8"))

    bad_len = copy.deepcopy(raw)
    bad_len["hourly"]["temperature_2m"].pop()
    with pytest.raises(WeatherFormatError, match=r"hourly\.temperature_2m"):
        parse_weather_dataset(bad_len)

    bad_ts = copy.deepcopy(raw)
    bad_ts["hourly"]["time"][0] = "not-a-timestamp"
    with pytest.raises(WeatherFormatError, match="invalid ISO timestamp"):
        parse_weather_dataset(bad_ts)

    bad_bool = copy.deepcopy(raw)
    bad_bool["hourly"]["is_day"][0] = 2
    with pytest.raises(WeatherFormatError, match="is_day"):
        parse_weather_dataset(bad_bool)
