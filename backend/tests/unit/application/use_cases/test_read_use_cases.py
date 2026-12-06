"""Read use cases over the in-memory event log (PT.4)."""

import json
from pathlib import Path

import pytest

from cricinsights.bootstrap import Container, build_container

MANIFEST = json.loads(
    (Path(__file__).resolve().parents[3] / "fixtures" / "cricsheet" / "manifest.json").read_text()
)
EXPECTED = next(m for m in MANIFEST["matches"] if m["file"] == "1535465.json")


def replay(container: Container, count: int | None = None) -> None:
    for event in container.replay_events[:count]:
        container.ingest(event)


def first_innings_length(container: Container) -> int:
    return sum(1 for e in container.replay_events if e.innings_no == 1)


@pytest.fixture
def c() -> Container:
    return build_container()


def test_unknown_match_returns_none(c: Container) -> None:
    assert c.get_match("nope") is None
    assert c.get_scorecard("nope") is None
    assert c.get_balls("nope") is None
    assert c.get_charts("nope") is None


def test_before_the_first_ball(c: Container) -> None:
    (summary,) = c.get_matches()
    assert summary.status == "upcoming"
    assert summary.status_text == "Royal Challengers Bengaluru won the toss and chose to field"
    assert (summary.home.short_name, summary.away.short_name) == ("GT", "RCB")
    detail = c.get_match(summary.id)
    assert detail is not None
    assert detail.header is None
    assert detail.last_seq == 0
    assert detail.info.city == "Ahmedabad"
    assert len(detail.info.teams[0].players) == 11  # the XI: the impact player comes later
    assert detail.info.teams[0].impact_player is None
    scorecard = c.get_scorecard(summary.id)
    assert scorecard is not None and scorecard.innings == []
    balls = c.get_balls(summary.id)
    assert balls is not None and balls.balls == []


def test_live_header_mid_first_innings(c: Container) -> None:
    replay(c, 30)
    match_id = c.record.match.id
    detail = c.get_match(match_id)
    assert detail is not None and detail.header is not None
    header = detail.header
    assert detail.summary.status == "live"
    assert detail.last_seq == 30
    assert header.innings_no == 1
    assert header.batting_team.short_name == "GT"
    assert header.target is None and header.required_run_rate is None
    assert header.balls_left is None
    assert 1 <= len(header.batters) <= 2
    assert sum(b.on_strike for b in header.batters) <= 1
    assert header.bowler is not None
    assert 1 <= len(header.this_over) <= 8
    assert header.first_innings is None


def test_innings_break_and_chase_header(c: Container) -> None:
    first = first_innings_length(c)
    replay(c, first)
    match_id = c.record.match.id
    (summary,) = c.get_matches()
    assert summary.status == "innings_break"
    assert summary.status_text == "Innings break · RCB need 156 to win"

    replay_more = c.replay_events[first : first + 12]
    for event in replay_more:
        c.ingest(event)
    detail = c.get_match(match_id)
    assert detail is not None and detail.header is not None
    header = detail.header
    assert header.innings_no == 2
    assert header.target == 156
    assert header.runs_needed == 156 - header.runs
    assert header.balls_left is not None and header.required_run_rate is not None
    assert header.first_innings is not None and header.first_innings.runs == 155
    assert detail.summary.status_text.startswith("RCB need ")


def test_full_replay_scorecard_matches_official_totals(c: Container) -> None:
    replay(c)
    match_id = c.record.match.id
    (summary,) = c.get_matches()
    assert summary.status == "completed"
    assert summary.status_text == "Royal Challengers Bengaluru won by 5 wickets"
    scorecard = c.get_scorecard(match_id)
    assert scorecard is not None
    for innings, expected in zip(scorecard.innings, EXPECTED["innings"], strict=True):
        assert (innings.runs, innings.wickets, innings.overs, innings.extras.total) == (
            expected["runs"],
            expected["wickets"],
            expected["overs"],
            expected["extras"],
        )
        assert sum(b.runs for b in innings.batting) + innings.extras.total == innings.runs
        assert len(innings.fall_of_wickets) == innings.wickets
        assert sum(p.runs for p in innings.partnerships) == innings.runs
        for p in innings.partnerships:
            assert p.batter_a.share_pct + p.batter_b.share_pct == pytest.approx(100.0)
    first = scorecard.innings[0]
    assert len(first.batting) + len(first.yet_to_bat) <= 12
    assert first.bowling[0].overs != "0.0"


def test_ball_feed_and_since_seq(c: Container) -> None:
    replay(c)
    match_id = c.record.match.id
    feed = c.get_balls(match_id)
    assert feed is not None
    assert len(feed.balls) == len(c.replay_events)
    assert [b.seq for b in feed.balls] == sorted(b.seq for b in feed.balls)
    over_ends = [b for b in feed.balls if b.end_of_over is not None]
    assert len(over_ends) == 20 + 18  # 20 complete overs, then 18 complete in the chase
    assert feed.balls[0].label == "0.1"
    wicket = next(b for b in feed.balls if b.is_wicket)
    assert "OUT!" in wicket.text
    four = next(b for b in feed.balls if b.is_four)
    assert four.text.endswith("FOUR") and four.chip == "4"
    wide = next(b for b in feed.balls if b.chip.endswith("wd"))
    assert "wide" in wide.text and wide.is_extra

    newer = c.get_balls(match_id, since_seq=feed.last_seq - 3)
    assert newer is not None
    assert [b.seq for b in newer.balls] == [feed.last_seq - 2, feed.last_seq - 1, feed.last_seq]
    second = c.get_balls(match_id, innings_no=2)
    assert second is not None and {b.innings_no for b in second.balls} == {2}


def test_charts_series(c: Container) -> None:
    replay(c)
    charts = c.get_charts(c.record.match.id)
    assert charts is not None
    first, second = charts.innings
    assert len(first.points) == 20
    assert first.points[-1].cumulative_runs == 155
    assert first.points[-1].cumulative_wickets == 8
    assert all(p.required_run_rate is None for p in first.points)
    assert len(second.points) == 18
    assert second.points[0].required_run_rate is not None
    assert sum(p.runs for p in second.points) == 161


def test_correction_replaces_the_original_delivery(c: Container) -> None:
    replay(c, 6)
    match_id = c.record.match.id
    original = c.replay_events[0]
    before = c.get_match(match_id)
    assert before is not None and before.header is not None
    correction = original.model_copy(update={"version": 2, "runs_bat": original.runs_bat + 2})
    c.ingest(correction)
    after = c.get_match(match_id)
    assert after is not None and after.header is not None
    assert after.header.runs == before.header.runs + 2
    feed = c.get_balls(match_id)
    assert feed is not None
    assert len(feed.balls) == 6  # still six deliveries, first one corrected
    assert feed.last_seq == 7
