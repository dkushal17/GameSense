"""PT.22: win probability series and main-screen insights in the match detail."""

import pytest

from cricinsights.bootstrap import Container, build_container


@pytest.fixture
def c() -> Container:
    return build_container()


def test_unknown_match(c: Container) -> None:
    assert c.get_win_probability("nope") is None


def test_before_the_first_ball(c: Container) -> None:
    detail = c.get_match(c.record.match.id)
    assert detail is not None and detail.insights is not None
    i = detail.insights
    assert i.pressure is None and i.pressure_reason is None
    assert (i.win.first_team.short_name, i.win.second_team.short_name) == ("GT", "RCB")
    assert (i.win.first_team_pct, i.win.second_team_pct) == (50.0, 50.0)
    assert [b.name for b in i.pressure_bands] == ["Low", "Building", "High", "Extreme"]
    series = c.get_win_probability(c.record.match.id)
    assert series is not None
    assert [p.match_ball for p in series.points] == [0]


def test_full_match(c: Container) -> None:
    for event in c.replay_events:
        c.ingest(event)
    series = c.get_win_probability(c.record.match.id)
    assert series is not None
    balls = [p.match_ball for p in series.points]
    assert balls == sorted(balls)
    assert balls[-1] == 120 + 108  # GT 20 overs, RCB won in 18
    assert all(0 <= p.first_team_pct <= 100 for p in series.points)
    assert series.points[-1].first_team_pct == 0.0  # RCB chased it down
    detail = c.get_match(c.record.match.id)
    assert detail is not None and detail.insights is not None
    i = detail.insights
    assert (i.win.first_team_pct, i.win.second_team_pct) == (0.0, 100.0)
    assert i.pressure is not None and i.pressure.innings_no == 2
    pressure = c.get_pressure(c.record.match.id, innings_no=2)
    assert pressure is not None
    assert i.pressure == pressure.innings[0].points[-1]
    assert i.pressure_reason == pressure.innings[0].latest_reason
    assert i.pressure_reason_overs is not None
