"""Replay-synchronized dew impact API & future-leakage tests (PA.11 MT.4)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient

from cricinsights.adapters.feeds.replay.conditions_file import load_match_timeline
from cricinsights.adapters.feeds.replay.weather_file import load_weather_dataset
from cricinsights.application.dto.conditions import DewObservation
from cricinsights.application.use_cases.get_dew_impact import GetDewImpact
from cricinsights.bootstrap import build_container
from cricinsights.config import Settings, load_dew_config
from cricinsights.entrypoints.api.main import create_app

IST = timezone(timedelta(hours=5, minutes=30))


def _match_id(client: TestClient) -> str:
    return str(client.get("/api/v1/matches").json()[0]["id"])


def test_dew_impact_follows_replay_forward_backward_without_future_leakage() -> None:
    with TestClient(create_app(build_container())) as client:
        mid = _match_id(client)

        # Pre-match (seq = 0): exact scheduled start milestone, Low risk, no innings started.
        pre = client.get(f"/api/v1/matches/{mid}/dew").json()
        assert pre["last_seq"] == 0
        assert pre["store_last_seq"] == 0
        assert pre["total_deliveries"] == 233
        assert pre["current_innings_no"] is None
        assert pre["timestamp_is_estimated"] is False
        assert datetime.fromisoformat(pre["match_timestamp"]) == datetime(
            2026, 5, 31, 19, 30, tzinfo=IST
        )
        assert pre["category"] == "Low"
        assert pre["score"] == 1
        assert [p["timestamp"][:16] for p in pre["timeline_series"]] == ["2026-05-31T19:00"]
        assert [s["status"] for s in pre["innings_summaries"]] == ["pending", "pending"]
        assert pre["observations"] == []
        assert pre["observations_status"] == "On-field dew not confirmed."

        # Advance 1st innings partway (60 balls) -> estimated timestamp inside innings 1.
        for _ in range(60):
            client.post(f"/api/v1/matches/{mid}/replay", json={"action": "step"})
        mid_inn1 = client.get(f"/api/v1/matches/{mid}/dew").json()
        assert mid_inn1["last_seq"] == 60
        assert mid_inn1["current_innings_no"] == 1
        assert mid_inn1["timestamp_is_estimated"] is True
        assert mid_inn1["category"] == "Low"
        assert mid_inn1["score"] == 1
        assert mid_inn1["innings_summaries"][0]["status"] == "in_progress"
        assert mid_inn1["innings_summaries"][1]["status"] == "pending"
        # Future hours (> 20:xx) must NOT leak in timeline_series!
        cutoff = datetime.fromisoformat(mid_inn1["match_timestamp"])
        assert all(
            datetime.fromisoformat(p["timestamp"]) <= cutoff for p in mid_inn1["timeline_series"]
        )

        # Attempting to query ?seq=233 while store is at seq=60 must NOT leak future balls/weather.
        clamped = client.get(f"/api/v1/matches/{mid}/dew?seq=233").json()
        assert clamped["last_seq"] == 60
        assert clamped["store_last_seq"] == 60
        assert clamped["category"] == "Low"

        # Finish replay (seq = 233, 23:26 IST) -> crosses 23:00 (spread 5.0°C -> Moderate 3).
        client.post(f"/api/v1/matches/{mid}/replay", json={"action": "finish"})
        finished = client.get(f"/api/v1/matches/{mid}/dew").json()
        assert finished["last_seq"] == 233
        assert finished["current_innings_no"] == 2
        assert finished["timestamp_is_estimated"] is True
        assert finished["category"] == "Moderate"
        assert finished["score"] == 3
        assert finished["dew_point_depression_c"] == 5.0
        assert len(finished["timeline_series"]) == 5  # 19:00..23:00 IST
        assert [s["status"] for s in finished["innings_summaries"]] == [
            "completed",
            "completed",
        ]
        assert finished["innings_summaries"][0]["peak_category"] == "Low"
        assert finished["innings_summaries"][0]["peak_score"] == 1
        assert finished["innings_summaries"][1]["peak_category"] == "Moderate"
        assert finished["innings_summaries"][1]["peak_score"] == 3

        # Rewind via ?seq=150 (early 2nd innings, ~22:08 IST): before 23:00 -> back to Low!
        rewound_early_inn2 = client.get(f"/api/v1/matches/{mid}/dew?seq=150").json()
        assert rewound_early_inn2["last_seq"] == 150
        assert rewound_early_inn2["current_innings_no"] == 2
        assert rewound_early_inn2["category"] == "Low"
        assert rewound_early_inn2["score"] == 1
        assert rewound_early_inn2["innings_summaries"][1]["status"] == "in_progress"
        assert rewound_early_inn2["innings_summaries"][1]["peak_category"] == "Low"

        # Reset replay -> back to pre-match seq=0 (19:30 IST exact milestone).
        client.post(f"/api/v1/matches/{mid}/replay", json={"action": "reset"})
        reset = client.get(f"/api/v1/matches/{mid}/dew").json()
        assert reset["last_seq"] == 0
        assert reset["timestamp_is_estimated"] is False
        assert reset["category"] == "Low"
        assert [s["status"] for s in reset["innings_summaries"]] == ["pending", "pending"]


def test_future_verified_observations_hidden_until_replay_reaches_them() -> None:
    settings = Settings()
    c = build_container(settings)
    weather = load_weather_dataset(settings.weather_dir / "1535465.json")
    timeline = load_match_timeline(settings.conditions_dir / "1535465.yaml")
    assert timeline is not None
    obs = DewObservation(
        timestamp=datetime(2026, 5, 31, 22, 30, tzinfo=IST),
        source_label="Broadcast check",
        source_url="https://www.cricbuzz.com/live-cricket-full-commentary/155409/gt-vs-rcb-final-indian-premier-league-2026",
        innings_no=2,
        over_ref="10.2",
        summary="Bowler seen wiping moisture from the ball.",
    )
    edited_timeline = replace(timeline, dew_observations=(obs,))
    use_case = GetDewImpact(
        c.catalog,
        c.store,
        c.max_legal_balls,
        weather,
        edited_timeline,
        load_dew_config(settings.config_dir),
    )

    match_id = c.record.match.id
    for ev in c.replay_events:
        c.store.append(ev)

    # At seq=150 (~22:08 IST < 22:30 IST): observation must stay hidden!
    early = use_case(match_id, at_seq=150)
    assert early is not None
    assert early.observations == []
    assert early.observations_status == timeline.dew_observations_status

    # At seq=233 (23:26 IST >= 22:30 IST): verified observation becomes visible.
    late = use_case(match_id, at_seq=233)
    assert late is not None
    assert len(late.observations) == 1
    assert late.observations[0].over_ref == "10.2"
    assert late.observations_status == "Verified on-field observation recorded."


def test_missing_weather_or_timeline_returns_404(tmp_path: Path) -> None:
    c = build_container(Settings(weather_dir=tmp_path))
    with TestClient(create_app(c)) as client:
        mid = _match_id(client)
        assert client.get(f"/api/v1/matches/{mid}/dew").status_code == 404
        assert client.get(f"/api/v1/matches/{UUID(int=0)}/dew").status_code == 404


def test_existing_venue_endpoint_remains_unaffected() -> None:
    with TestClient(create_app(build_container())) as client:
        mid = _match_id(client)
        res = client.get(f"/api/v1/matches/{mid}/venue")
        assert res.status_code == 200
        body: dict[str, Any] = res.json()
        assert body["name"] == "Narendra Modi Stadium"


def test_timezone_conversion_selects_correct_utc_weather_record_for_ist_match() -> None:
    settings = Settings()
    c = build_container(settings)
    weather = load_weather_dataset(settings.weather_dir / "1535465.json")
    timeline = load_match_timeline(settings.conditions_dir / "1535465.yaml")
    assert weather is not None and timeline is not None

    # Convert hourly timestamps to UTC; scheduled start is 19:30 IST (= 14:00 UTC),
    # which must select the 14:00 UTC (19:30 IST? Wait: 19:00 IST is 13:30 UTC) record.
    utc_hourly = tuple(replace(r, timestamp=r.timestamp.astimezone(UTC)) for r in weather.hourly)
    utc_weather = replace(weather, hourly=utc_hourly)
    use_case = GetDewImpact(
        c.catalog,
        c.store,
        c.max_legal_balls,
        utc_weather,
        timeline,
        load_dew_config(settings.config_dir),
    )

    out = use_case(c.record.match.id)
    assert out is not None
    # 19:30 IST == 14:00 UTC -> latest record <= 14:00 UTC is 13:30 UTC (19:00 IST)
    assert out.observation_timestamp.astimezone(IST) == datetime(2026, 5, 31, 19, 0, tzinfo=IST)
    assert out.dew_point_depression_c == 10.2
