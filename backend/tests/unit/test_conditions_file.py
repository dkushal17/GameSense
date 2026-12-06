"""Unit tests for match timeline milestones & verified dew observations (PA.11 MT.2)."""

from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from cricinsights.adapters.feeds.replay.conditions_file import (
    ConditionsFormatError,
    load_match_timeline,
    parse_match_timeline,
)
from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file
from cricinsights.config import Settings

IST = timezone(timedelta(hours=5, minutes=30))


def test_shipped_final_timeline_aligns_with_cricsheet_and_milestones() -> None:
    settings = Settings()
    loaded = load_match_file(settings.match_file)
    timeline = load_match_timeline(settings.conditions_dir / "1535465.yaml")
    assert timeline is not None

    assert timeline.match_id_key == "1535465"
    assert timeline.timezone == "Asia/Kolkata"
    assert timeline.scheduled_start == datetime(2026, 5, 31, 19, 30, tzinfo=IST)
    assert timeline.delivery_timestamps_available is False

    assert len(timeline.innings) == 2
    inn1, inn2 = timeline.innings
    assert (inn1.seq_start, inn1.seq_end) == (1, 124)
    assert inn1.start == datetime(2026, 5, 31, 19, 32, tzinfo=IST)
    assert inn1.end == datetime(2026, 5, 31, 21, 18, tzinfo=IST)
    assert (inn2.seq_start, inn2.seq_end) == (125, 233)
    assert inn2.start == datetime(2026, 5, 31, 21, 45, tzinfo=IST)
    assert inn2.end == datetime(2026, 5, 31, 23, 26, tzinfo=IST)

    assert timeline.innings_break is not None
    assert timeline.innings_break.start == datetime(2026, 5, 31, 21, 18, tzinfo=IST)
    assert timeline.innings_break.end == datetime(2026, 5, 31, 21, 45, tzinfo=IST)

    # Every replay ball in 1535465.json gets a monotonic estimated timestamp.
    assert len(timeline.ball_clock) == len(loaded.events) == 233
    assert timeline.ball_clock[1].timestamp == inn1.start
    assert timeline.ball_clock[124].timestamp == inn1.end
    assert timeline.ball_clock[125].timestamp == inn2.start
    assert timeline.ball_clock[233].timestamp == inn2.end
    assert all(entry.is_estimated for entry in timeline.ball_clock.values())
    for event in loaded.events:
        assert timeline.ball_clock[event.seq].innings_no == event.innings_no
    timestamps = [timeline.ball_clock[s].timestamp for s in range(1, 234)]
    assert timestamps == sorted(timestamps)

    # No confirmed on-field dew observation -> explicit fallback message + checked sources.
    assert timeline.dew_observations == ()
    assert timeline.dew_observations_status == "On-field dew not confirmed."
    urls = {s.url for s in timeline.checked_sources}
    assert any("iplt20.com" in u for u in urls)
    assert any("cricbuzz.com" in u for u in urls)


def test_missing_conditions_file_returns_none(tmp_path: Path) -> None:
    assert load_match_timeline(tmp_path / "missing.yaml") is None


def test_parses_verified_observations_and_rejects_invalid_timelines() -> None:
    raw = yaml.safe_load((Settings().conditions_dir / "1535465.yaml").read_text(encoding="utf-8"))

    with_obs = copy.deepcopy(raw)
    with_obs["dew_observations"] = [
        {
            "timestamp": "2026-05-31T22:15:00+05:30",
            "source_label": "Broadcast commentary",
            "source_url": "https://www.cricbuzz.com/live-cricket-full-commentary/155409/gt-vs-rcb-final-indian-premier-league-2026",
            "innings_no": 2,
            "over_ref": "8.2",
            "summary": "Bowler seen wiping moisture off the ball with a towel.",
        }
    ]
    parsed = parse_match_timeline(with_obs)
    assert len(parsed.dew_observations) == 1
    assert parsed.dew_observations[0].innings_no == 2
    assert parsed.dew_observations[0].over_ref == "8.2"

    bad_obs = copy.deepcopy(raw)
    bad_obs["dew_observations"] = [
        {
            "timestamp": "2026-05-31T22:15:00+05:30",
            "source_label": "Broadcast",
            "source_url": "",
            "summary": "No URL",
        }
    ]
    with pytest.raises(ConditionsFormatError, match="source_url"):
        parse_match_timeline(bad_obs)

    bad_order = copy.deepcopy(raw)
    bad_order["innings"][0]["end"] = "2026-05-31T19:00:00+05:30"
    with pytest.raises(ConditionsFormatError, match="end before start"):
        parse_match_timeline(bad_order)
