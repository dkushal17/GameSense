"""PT.17: GetPressure over the in-memory event log (B8)."""

import pytest

from cricinsights.bootstrap import Container, build_container


@pytest.fixture
def c() -> Container:
    return build_container()


def test_unknown_match_and_empty_match(c: Container) -> None:
    assert c.get_pressure("nope") is None
    empty = c.get_pressure(c.record.match.id)
    assert empty is not None
    assert (empty.innings, empty.last_seq, empty.config_version) == ([], 0, "pressure_v2")
    assert empty.profile == "IPL"
    assert [b.name for b in empty.bands] == ["Low", "Building", "High", "Extreme"]


def test_full_match_has_one_point_per_legal_ball(c: Container) -> None:
    for event in c.replay_events:
        c.ingest(event)
    pressure = c.get_pressure(c.record.match.id)
    assert pressure is not None
    first, second = pressure.innings
    assert (first.team.short_name, second.team.short_name) == ("GT", "RCB")
    assert len(first.points) == 120  # GT batted 20 overs
    assert len(second.points) == 108  # RCB won in 18 overs
    assert [p.legal_ball for p in second.points] == list(range(1, 109))
    assert all(p.par_run_rate == 10.3 and p.required_run_rate is None for p in first.points)  # IPL
    assert all(p.par_run_rate is None for p in second.points)
    assert second.points[-1].r == 0.0  # target reached
    assert sum(p.wicket for p in first.points) == 8
    assert sum(p.wicket for p in second.points) == 5
    for innings in (first, second):
        assert innings.points[0].reason is not None  # the first reading always names its band
        assert innings.latest_reason == [p.reason for p in innings.points if p.reason][-1]
        for before, after in zip(innings.points, innings.points[1:], strict=False):
            assert (after.reason is not None) == (after.band != before.band)


def test_innings_filter(c: Container) -> None:
    for event in c.replay_events:
        c.ingest(event)
    only_second = c.get_pressure(c.record.match.id, innings_no=2)
    assert only_second is not None
    assert [i.innings_no for i in only_second.innings] == [2]
    missing = c.get_pressure(c.record.match.id, innings_no=3)
    assert missing is not None and missing.innings == []


def test_rebuilt_series_equals_live_readings(c: Container) -> None:
    """Rule 15: the reading seen live after each ball equals the full rebuild."""
    live = []
    for event in c.replay_events:
        c.ingest(event)
        now = c.get_pressure(c.record.match.id, innings_no=event.innings_no)
        assert now is not None
        point = now.innings[0].points[-1] if now.innings[0].points else None
        if point is not None and point.seq == event.seq:
            live.append(point)
    rebuilt = c.get_pressure(c.record.match.id)
    assert rebuilt is not None
    assert live == [p for i in rebuilt.innings for p in i.points]
