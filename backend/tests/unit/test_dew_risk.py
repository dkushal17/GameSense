"""Unit tests for the pure explainable dew-risk heuristic (PA.11 MT.3)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from cricinsights.config import Settings, load_dew_config
from cricinsights.domain.venue.dew import (
    DewRiskConfig,
    MatchTacticalContext,
    WeatherInput,
    estimate_dew_risk,
)

IST = timezone(timedelta(hours=5, minutes=30))
TS_NIGHT = datetime(2026, 5, 31, 22, 0, tzinfo=IST)
TS_DAY = datetime(2026, 5, 31, 17, 0, tzinfo=IST)
SOURCE = "Historical model-based weather data (Open-Meteo archive)"


def _cfg() -> DewRiskConfig:
    return load_dew_config(Settings().config_dir)


def _reading(**overrides: object) -> WeatherInput:
    base = {
        "timestamp": TS_NIGHT,
        "temperature_c": 31.2,
        "dew_point_c": 24.9,
        "wind_speed_kmh": 10.1,
        "is_day": False,
        "relative_humidity_pct": 69.0,
        "cloud_cover_pct": 49.0,
        "precipitation_mm": 0.0,
    }
    base.update(overrides)
    return WeatherInput(**base)  # type: ignore[arg-type]


def test_low_moderate_and_high_risk_classifications() -> None:
    cfg = _cfg()

    # Score 0 (daytime, spread > 5, windy >= 5) -> Low
    zero = estimate_dew_risk(
        _reading(
            timestamp=TS_DAY, temperature_c=34.0, dew_point_c=20.0, wind_speed_kmh=9.0, is_day=True
        ),
        cfg,
        data_source=SOURCE,
    )
    assert zero.score == 0
    assert zero.category == "Low"

    # Low: spread 10.2°C (+0), wind 11.4 km/h (+0), night (+1) => score 1 -> Low
    low = estimate_dew_risk(
        _reading(temperature_c=33.7, dew_point_c=23.5, wind_speed_kmh=11.4, is_day=False),
        cfg,
        data_source=SOURCE,
    )
    assert low.status == "ok"
    assert low.score == 1
    assert low.max_score == 5
    assert low.category == "Low"
    assert low.dew_point_depression_c == pytest.approx(10.2)
    assert low.observation_timestamp == TS_NIGHT
    assert low.data_source == SOURCE
    assert any("unvalidated heuristic" in line.lower() for line in low.limitations)
    assert any("humidity" in line.lower() for line in low.limitations)
    assert len(low.tactical_implications) >= 6

    # Moderate: spread 4.0°C (+2), wind 8.0 km/h (+0), night (+1) => score 3 -> Moderate
    mod = estimate_dew_risk(
        _reading(temperature_c=29.0, dew_point_c=25.0, wind_speed_kmh=8.0, is_day=False),
        cfg,
        data_source=SOURCE,
    )
    assert mod.score == 3
    assert mod.category == "Moderate"
    assert mod.dew_point_depression_c == pytest.approx(4.0)

    # Score 4 (spread <= 2.0 +3, calm 0.0 km/h +1, daytime +0) -> High
    high_day = estimate_dew_risk(
        _reading(
            timestamp=TS_DAY, temperature_c=26.5, dew_point_c=25.0, wind_speed_kmh=0.0, is_day=True
        ),
        cfg,
        data_source=SOURCE,
    )
    assert high_day.score == 4
    assert high_day.category == "High"

    # High: spread 1.5°C (+3), calm wind 3.0 km/h (+1), night (+1) => score 5 -> High
    high = estimate_dew_risk(
        _reading(temperature_c=26.5, dew_point_c=25.0, wind_speed_kmh=3.0, is_day=False),
        cfg,
        data_source=SOURCE,
    )
    assert high.score == 5
    assert high.category == "High"
    assert high.dew_point_depression_c == pytest.approx(1.5)


def test_exact_spread_and_wind_boundaries_plus_day_vs_night() -> None:
    cfg = _cfg()

    # Exact 2.0°C boundary -> <= 2.0 gets +3 (plus wind >= 5 -> 0, daytime -> 0 => score 3 Moderate)
    at_2 = estimate_dew_risk(
        _reading(
            timestamp=TS_DAY, temperature_c=27.0, dew_point_c=25.0, wind_speed_kmh=6.0, is_day=True
        ),
        cfg,
        data_source=SOURCE,
    )
    assert at_2.dew_point_depression_c == pytest.approx(2.0)
    assert at_2.score == 3
    assert at_2.category == "Moderate"

    # Just above 2.0°C -> 2.1°C gets +2 (score 2 Moderate in day)
    above_2 = estimate_dew_risk(
        _reading(
            timestamp=TS_DAY, temperature_c=27.1, dew_point_c=25.0, wind_speed_kmh=6.0, is_day=True
        ),
        cfg,
        data_source=SOURCE,
    )
    assert above_2.score == 2
    assert above_2.category == "Moderate"

    # Exact 5.0°C boundary (matches 23:00 IST in IPL 2026 Final): <= 5.0 -> +2 + night -> 3.
    at_5 = estimate_dew_risk(
        _reading(temperature_c=30.7, dew_point_c=25.7, wind_speed_kmh=6.9, is_day=False),
        cfg,
        data_source=SOURCE,
    )
    assert at_5.dew_point_depression_c == pytest.approx(5.0)
    assert at_5.score == 3
    assert at_5.category == "Moderate"

    # Just above 5.0°C -> 5.1°C gets +0 + night (+1) = 1 Low
    above_5 = estimate_dew_risk(
        _reading(temperature_c=30.8, dew_point_c=25.7, wind_speed_kmh=6.9, is_day=False),
        cfg,
        data_source=SOURCE,
    )
    assert above_5.score == 1
    assert above_5.category == "Low"

    # Exact 5.0 km/h wind -> NOT below 5.0 -> 0 wind points; 4.9 km/h -> +1 wind point
    wind_exact_5 = estimate_dew_risk(
        _reading(temperature_c=35.0, dew_point_c=20.0, wind_speed_kmh=5.0, is_day=True),
        cfg,
        data_source=SOURCE,
    )
    assert wind_exact_5.score == 0
    assert wind_exact_5.category == "Low"

    wind_below_5 = estimate_dew_risk(
        _reading(temperature_c=35.0, dew_point_c=20.0, wind_speed_kmh=4.9, is_day=True),
        cfg,
        data_source=SOURCE,
    )
    assert wind_below_5.score == 1
    assert wind_below_5.category == "Low"


def test_humidity_and_cloud_are_context_only_never_counted_in_score() -> None:
    cfg = _cfg()
    humid_cloudy = estimate_dew_risk(
        _reading(
            temperature_c=35.0,
            dew_point_c=20.0,
            wind_speed_kmh=10.0,
            is_day=True,
            relative_humidity_pct=99.0,
            cloud_cover_pct=100.0,
        ),
        cfg,
        data_source=SOURCE,
    )
    dry_clear = estimate_dew_risk(
        _reading(
            temperature_c=35.0,
            dew_point_c=20.0,
            wind_speed_kmh=10.0,
            is_day=True,
            relative_humidity_pct=15.0,
            cloud_cover_pct=0.0,
        ),
        cfg,
        data_source=SOURCE,
    )
    assert humid_cloudy.score == dry_clear.score == 0
    assert humid_cloudy.relative_humidity_pct == 99.0
    assert humid_cloudy.cloud_cover_pct == 100.0


def test_temperature_below_dew_point_handled_with_caution_note() -> None:
    cfg = _cfg()
    neg = estimate_dew_risk(
        _reading(temperature_c=24.0, dew_point_c=25.0, wind_speed_kmh=4.0, is_day=False),
        cfg,
        data_source=SOURCE,
    )
    assert neg.status == "ok"
    assert neg.dew_point_depression_c == pytest.approx(-1.0)
    assert neg.score == 5
    assert neg.category == "High"
    assert "temperature_below_dew_point" in neg.anomalies
    assert any("below the reported dew point" in line.lower() for line in neg.limitations)


def test_missing_and_invalid_values_return_unavailable_never_fabricated() -> None:
    cfg = _cfg()

    missing_dp = estimate_dew_risk(_reading(dew_point_c=None), cfg, data_source=SOURCE)
    assert missing_dp.status == "missing"
    assert missing_dp.category == "Unavailable"
    assert missing_dp.score is None
    assert missing_dp.dew_point_depression_c is None

    nan_temp = estimate_dew_risk(_reading(temperature_c=float("nan")), cfg, data_source=SOURCE)
    assert nan_temp.status == "invalid"
    assert nan_temp.category == "Unavailable"
    assert nan_temp.score is None

    neg_wind = estimate_dew_risk(_reading(wind_speed_kmh=-1.0), cfg, data_source=SOURCE)
    assert neg_wind.status == "invalid"
    assert neg_wind.category == "Unavailable"

    bad_rh = estimate_dew_risk(_reading(relative_humidity_pct=105.0), cfg, data_source=SOURCE)
    assert bad_rh.status == "invalid"
    assert bad_rh.category == "Unavailable"

    missing_temp = estimate_dew_risk(_reading(temperature_c=None), cfg, data_source=SOURCE)
    assert missing_temp.status == "missing"

    missing_day = estimate_dew_risk(_reading(is_day=None), cfg, data_source=SOURCE)
    assert missing_day.status == "missing"

    inf_wind = estimate_dew_risk(_reading(wind_speed_kmh=float("inf")), cfg, data_source=SOURCE)
    assert inf_wind.status == "invalid"

    bad_cloud = estimate_dew_risk(_reading(cloud_cover_pct=120.0), cfg, data_source=SOURCE)
    assert bad_cloud.status == "invalid"

    neg_precip = estimate_dew_risk(_reading(precipitation_mm=-0.2), cfg, data_source=SOURCE)
    assert neg_precip.status == "invalid"


def test_tactical_insights_cover_all_seven_areas_and_never_assume_second_innings_dew() -> None:
    cfg = _cfg()
    expected_areas = {
        "Spinner grip and control",
        "Pace bowling variations",
        "Fielding and catching",
        "Outfield behaviour",
        "Bowling changes",
        "Chasing conditions",
        "Captaincy decisions",
    }

    early_chase = MatchTacticalContext(
        innings_no=2,
        batting_team_name="RCB",
        bowling_team_name="GT",
        runs=84,
        wickets=2,
        overs_text="10.0",
        over_number=10,
        target=156,
        runs_needed=72,
        balls_remaining=60,
        toss_summary="RCB won toss & chose to field",
        on_field_dew_confirmed=False,
    )
    low_chase = estimate_dew_risk(
        _reading(temperature_c=31.2, dew_point_c=24.9, wind_speed_kmh=10.1, is_day=False),
        cfg,
        data_source=SOURCE,
        match_context=early_chase,
    )
    assert low_chase.category == "Low"
    by_area = {n.area: n.guidance for n in low_chase.tactical_implications}
    assert set(by_area) == expected_areas
    assert "does not by itself mean dew was present" in by_area["Chasing conditions"]
    assert "On-field moisture remains unconfirmed" in by_area["Spinner grip and control"]
    assert (
        "RCB 84/2 (10.0 ov, middle overs), target 156 (need 72 from 60 balls)"
        in by_area["Bowling changes"]
    )

    late_chase = MatchTacticalContext(
        innings_no=2,
        batting_team_name="RCB",
        bowling_team_name="GT",
        runs=150,
        wickets=5,
        overs_text="17.2",
        over_number=17,
        target=156,
        runs_needed=6,
        balls_remaining=16,
        toss_summary="RCB won toss & chose to field",
        on_field_dew_confirmed=False,
    )
    mod_chase = estimate_dew_risk(
        _reading(temperature_c=30.7, dew_point_c=25.7, wind_speed_kmh=6.9, is_day=False),
        cfg,
        data_source=SOURCE,
        match_context=late_chase,
    )
    assert mod_chase.category == "Moderate"
    mod_by_area = {n.area: n.guidance for n in mod_chase.tactical_implications}
    assert set(mod_by_area) == expected_areas
    assert "death overs" in mod_by_area["Pace bowling variations"]
    assert "unconfirmed" in mod_by_area["Captaincy decisions"].lower()
