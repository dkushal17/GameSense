"""PA.2: post-innings report building blocks (A4, ADR 0011)."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from cricinsights.config import load_report_config
from cricinsights.domain.errors import InvalidConfigError, InvalidModelError
from cricinsights.domain.models.ball import Ball, Extras, Wicket, WicketKind
from cricinsights.domain.report.summary import (
    BatterScore,
    BowlerScore,
    Phase,
    ReportConfig,
    Swing,
    phase_summaries,
    top_batters,
    top_bowlers,
    turning_points,
)

PHASES = (Phase("powerplay", 1, 6), Phase("middle", 7, 15), Phase("death", 16, 20))
CONFIG_DIR = Path(__file__).parents[5] / "config"

_seq = iter(range(1, 10_000))


def ball(over: int, runs: int = 0, **kw: object) -> Ball:
    """A delivery in 1-based ``over``."""
    return Ball(
        seq=next(_seq),
        innings_no=1,
        over_no=over - 1,
        ball_in_over=1,
        bowler_id="bw",
        striker_id="s",
        non_striker_id="ns",
        runs_bat=runs,
        **kw,  # type: ignore[arg-type]
    )


def test_phase_summaries_count_runs_extras_wickets_dots_and_boundaries() -> None:
    balls = [
        ball(1, 4, is_boundary=True),
        ball(1),  # dot
        ball(1, extras=Extras(wides=1)),  # not legal, 1 run, not a dot
        ball(6, 6, is_boundary=True),
        ball(6, wicket=Wicket(WicketKind.BOWLED, "s")),  # a wicket is also a dot
        ball(7, 1),
        ball(7, extras=Extras(legbyes=1)),  # legal, not a dot
        ball(15, wicket=Wicket(WicketKind.RETIRED_HURT, "s")),  # not a fallen wicket
    ]
    power, middle, death = phase_summaries(balls, PHASES)
    assert (power.runs, power.wickets, power.legal_balls, power.dots) == (11, 1, 4, 2)
    assert (power.fours, power.sixes) == (1, 1)
    assert power.run_rate.value == Decimal("16.50")
    assert power.dot_percent == Decimal("50")
    assert (middle.runs, middle.wickets, middle.legal_balls, middle.dots) == (2, 0, 3, 1)
    assert middle.dot_percent == Decimal("33")
    # Not reached yet.
    assert (death.runs, death.legal_balls, death.dot_percent, death.run_rate.value) == (
        0,
        0,
        None,
        None,
    )
    assert [s.phase.name for s in phase_summaries([], PHASES)] == ["powerplay", "middle", "death"]


def test_phase_needs_ordered_overs() -> None:
    with pytest.raises(InvalidModelError):
        Phase("bad", 7, 6)
    with pytest.raises(InvalidModelError):
        Phase("bad", 0, 6)


def test_turning_points_are_the_biggest_swings_in_bowling_order() -> None:
    swings = [
        Swing(1, 50, 52),
        Swing(2, 52, 40),  # -12
        Swing(3, 40, 40),  # no change: never a turning point
        Swing(4, 40, 55),  # +15
        Swing(5, 55, 43),  # -12, ties with seq 2: the earlier ball wins
        Swing(6, 43, 44),
    ]
    assert [s.seq for s in turning_points(swings, 3)] == [2, 4, 5]
    assert [s.seq for s in turning_points(swings, 2)] == [2, 4]
    assert turning_points(swings[2:3], 5) == []
    assert Swing(2, 52, 40).change == -12


def test_top_batters_by_runs_then_fewer_balls_then_order() -> None:
    scores = [
        BatterScore("a", 30, 20),
        BatterScore("b", 45, 30),
        BatterScore("c", 30, 15),
        BatterScore("d", 30, 15),  # same as c: batted later
        BatterScore("e", 0, 0),  # did not face
    ]
    assert [s.player_id for s in top_batters(scores, 3)] == ["b", "c", "d"]
    assert [s.player_id for s in top_batters(scores, 10)] == ["b", "c", "d", "a"]
    assert top_batters([], 3) == []


def test_top_bowlers_by_wickets_then_fewer_runs_then_order() -> None:
    scores = [
        BowlerScore("a", 1, 20, 24),
        BowlerScore("b", 3, 40, 24),
        BowlerScore("c", 1, 12, 18),
        BowlerScore("d", 1, 12, 24),  # same wickets and runs as c: bowled later
        BowlerScore("e", 0, 5, 0),  # only wides
    ]
    assert [s.player_id for s in top_bowlers(scores, 3)] == ["b", "c", "d"]
    assert len(top_bowlers(scores, 10)) == 4


def test_report_config_loads_and_fails_fast(tmp_path: Path) -> None:
    config = load_report_config(CONFIG_DIR)
    assert config == ReportConfig("report_v1", 5, 3, 3, 3, ("High", "Extreme"))
    with pytest.raises(InvalidModelError):
        ReportConfig("x", 0, 3, 3, 3, ("High",))
    with pytest.raises(InvalidModelError):
        ReportConfig("x", 5, 3, 3, 3, ())
    (tmp_path / "report.yaml").write_text(
        "version: x\nturning_points: 5\ntop_batters: 0\ntop_bowlers: 3\ntop_zones: 3\n"
        "high_pressure_bands: [High]\n",
        encoding="utf-8",
    )
    with pytest.raises(InvalidConfigError, match="report"):
        load_report_config(tmp_path)
    (tmp_path / "report.yaml").write_text("version: x\n", encoding="utf-8")
    with pytest.raises(InvalidConfigError, match="report"):
        load_report_config(tmp_path)
