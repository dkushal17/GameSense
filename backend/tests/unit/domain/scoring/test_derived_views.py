"""Scorecard, partnerships and chart series against a hand-computed two-over chase (P1.6).

Target 30 off 2 overs (12 balls). Batting order p1..p5.

Over 1 (b1):  p1 FOUR | p1 1 | p2 wide | p2 dot | p2 c f1 b b1 | p3 SIX | p3 1 leg-bye
Over 2 (b2):  p3 six dots (a maiden)
"""

from decimal import Decimal

import pytest

from cricinsights.domain.models.ball import Ball, Extras, Wicket, WicketKind
from cricinsights.domain.models.innings import Dismissal, InningsState, Partnership
from cricinsights.domain.scoring.charts import build_series
from cricinsights.domain.scoring.partnerships import build_partnerships
from cricinsights.domain.scoring.scorecard import build_scorecard, dismissal_text, strike_rate
from cricinsights.domain.scoring.state_reducer import apply

NAMES = {
    "p1": "Player One",
    "p2": "Player Two",
    "p3": "Player Three",
    "b1": "Bowler One",
    "b2": "Bowler Two",
    "f1": "Fielder",
}
ORDER = ["p1", "p2", "p3", "p4", "p5"]


def chase_state() -> InningsState:
    balls = [
        Ball(1, 2, 0, 1, "b1", "p1", "p2", runs_bat=4, is_boundary=True),
        Ball(2, 2, 0, 2, "b1", "p1", "p2", runs_bat=1),
        Ball(3, 2, 0, 3, "b1", "p2", "p1", extras=Extras(wides=1)),
        Ball(4, 2, 0, 4, "b1", "p2", "p1"),
        Ball(5, 2, 0, 5, "b1", "p2", "p1", wicket=Wicket(WicketKind.CAUGHT, "p2", ("f1",))),
        Ball(6, 2, 0, 6, "b1", "p3", "p1", runs_bat=6, is_boundary=True),
        Ball(7, 2, 0, 7, "b1", "p3", "p1", extras=Extras(legbyes=1)),
        *(Ball(8 + i, 2, 1, i + 1, "b2", "p3", "p1") for i in range(6)),
    ]
    state = InningsState(
        innings_no=2, batting_team_id="B", bowling_team_id="A", max_legal_balls=12, target=30
    )
    for ball in balls:
        state = apply(state, ball)
    return state


# --- scorecard -----------------------------------------------------------------


def test_scorecard_totals() -> None:
    card = build_scorecard(chase_state(), ORDER, NAMES)
    assert str(card.total) == "13/1"
    assert str(card.overs) == "2.0"
    assert str(card.run_rate) == "6.50"
    assert card.yet_to_bat == ("p4", "p5")


def test_batting_rows_with_strike_rates() -> None:
    card = build_scorecard(chase_state(), ORDER, NAMES)
    rows = {r.player_id: r for r in card.batting}
    assert [r.player_id for r in card.batting] == ["p1", "p2", "p3"]
    p1, p2, p3 = rows["p1"], rows["p2"], rows["p3"]
    assert (p1.runs, p1.balls, p1.fours, p1.sixes, p1.strike_rate) == (
        5, 2, 1, 0, Decimal("250.00"),
    )  # fmt: skip
    assert (p1.dismissal, p1.is_out) == ("not out", False)
    assert (p2.runs, p2.balls, p2.strike_rate) == (0, 2, Decimal("0.00"))
    assert (p2.dismissal, p2.is_out) == ("c Fielder b Bowler One", True)
    assert (p3.runs, p3.balls, p3.sixes, p3.strike_rate) == (6, 8, 1, Decimal("75.00"))


def test_bowling_rows_with_economy_maidens_and_dots() -> None:
    card = build_scorecard(chase_state(), ORDER, NAMES)
    b1, b2 = card.bowling
    assert (b1.name, str(b1.overs), b1.maidens, b1.runs, b1.wickets) == (
        "Bowler One",
        "1.0",
        0,
        12,
        1,
    )
    assert (str(b1.economy), b1.dots, b1.wides, b1.noballs) == ("12.00", 3, 1, 0)
    assert (str(b2.overs), b2.maidens, b2.runs, b2.wickets, str(b2.economy), b2.dots) == (
        "1.0", 1, 0, 0, "0.00", 6,
    )  # fmt: skip


def test_extras_breakdown() -> None:
    extras = build_scorecard(chase_state(), ORDER, NAMES).extras
    assert (extras.byes, extras.legbyes, extras.wides, extras.noballs, extras.penalty) == (
        0, 1, 1, 0, 0,
    )  # fmt: skip
    assert extras.total == 2


def test_fall_of_wickets_string() -> None:
    (fow,) = build_scorecard(chase_state(), ORDER, NAMES).fall_of_wickets
    assert str(fow) == "6-1 (Player Two, 0.4 ov)"


def test_unknown_names_fall_back_to_ids() -> None:
    card = build_scorecard(chase_state(), ORDER, {})
    assert card.batting[0].name == "p1"
    assert card.batting[1].dismissal == "c f1 b b1"


def test_strike_rate_before_first_ball() -> None:
    assert strike_rate(0, 0) is None
    assert strike_rate(1, 3) == Decimal("33.33")


@pytest.mark.parametrize(
    ("dismissal", "text"),
    [
        (None, "not out"),
        (Dismissal(WicketKind.BOWLED, "b1"), "b Bowler One"),
        (Dismissal(WicketKind.CAUGHT, "b1", ("f1",)), "c Fielder b Bowler One"),
        (Dismissal(WicketKind.CAUGHT, "b1"), "c b Bowler One"),
        (Dismissal(WicketKind.CAUGHT_AND_BOWLED, "b1"), "c & b Bowler One"),
        (Dismissal(WicketKind.LBW, "b1"), "lbw b Bowler One"),
        (Dismissal(WicketKind.STUMPED, "b1", ("f1",)), "st Fielder b Bowler One"),
        (Dismissal(WicketKind.STUMPED, "b1"), "st b Bowler One"),
        (Dismissal(WicketKind.HIT_WICKET, "b1"), "hit wicket b Bowler One"),
        (Dismissal(WicketKind.RUN_OUT, None, ("f1", "b2")), "run out (Fielder/Bowler Two)"),
        (Dismissal(WicketKind.RUN_OUT), "run out"),
        (Dismissal(WicketKind.RETIRED_HURT), "retired hurt"),
        (Dismissal(WicketKind.OBSTRUCTING_THE_FIELD), "obstructing the field"),
    ],
)
def test_dismissal_text(dismissal: Dismissal | None, text: str) -> None:
    assert dismissal_text(dismissal, NAMES) == text


# --- partnerships --------------------------------------------------------------


def test_partnerships_and_split_bars() -> None:
    first, second = build_partnerships(chase_state())
    assert (first.wicket_number, first.runs, first.balls, first.extras, first.is_unbroken) == (
        1, 6, 4, 1, False,
    )  # fmt: skip
    assert (first.batter_a.player_id, first.batter_a.runs, first.batter_a.balls) == ("p1", 5, 2)
    assert (first.batter_b.player_id, first.batter_b.runs, first.batter_b.balls) == ("p2", 0, 2)
    assert (first.batter_a.share_pct, first.batter_b.share_pct) == (
        Decimal("100.0"),
        Decimal("0.0"),
    )
    assert str(first.run_rate) == "9.00"

    assert (second.wicket_number, second.runs, second.balls, second.is_unbroken) == (2, 7, 8, True)
    assert (second.batter_a.player_id, second.batter_b.player_id) == ("p1", "p3")
    assert (second.batter_b.runs, second.batter_b.balls) == (6, 8)
    assert str(second.run_rate) == "5.25"


def test_partnership_shares_sum_to_100() -> None:
    state = InningsState(
        innings_no=1,
        batting_team_id="A",
        bowling_team_id="B",
        max_legal_balls=120,
        partnerships=(
            Partnership(1, "p1", "p2", batter_a_runs=1, batter_b_runs=2, runs=3),
            Partnership(2, "p1", "p3"),
        ),
    )
    third, empty = build_partnerships(state)
    assert (third.batter_a.share_pct, third.batter_b.share_pct) == (
        Decimal("33.3"), Decimal("66.7"),
    )  # fmt: skip
    assert (empty.batter_a.share_pct, empty.batter_b.share_pct) == (
        Decimal("50.0"),
        Decimal("50.0"),
    )
    assert empty.run_rate.value is None


# --- charts --------------------------------------------------------------------


def test_per_over_chart_series() -> None:
    series = build_series(chase_state())
    assert (series.innings_no, series.batting_team_id) == (2, "B")
    first, second = series.points
    # Manhattan
    assert (first.over, first.runs_in_over, first.wickets_in_over) == (1, 13, 1)
    assert (second.over, second.runs_in_over, second.wickets_in_over) == (2, 0, 0)
    # Worm
    assert [p.cumulative_runs for p in series.points] == [13, 13]
    assert [p.cumulative_wickets for p in series.points] == [1, 1]
    # Run rates: needs 17 off 6 after over 1; no balls left after over 2.
    assert (str(first.current_run_rate), str(first.required_run_rate)) == ("13.00", "17.00")
    assert str(second.current_run_rate) == "6.50"
    assert second.required_run_rate is not None and second.required_run_rate.value is None


def test_first_innings_has_no_required_rate() -> None:
    state = apply(
        InningsState(innings_no=1, batting_team_id="A", bowling_team_id="B", max_legal_balls=120),
        Ball(1, 1, 0, 1, "b1", "p1", "p2", runs_bat=2),
    )
    (point,) = build_series(state).points
    assert point.required_run_rate is None
    assert (point.over, point.legal_balls, str(point.current_run_rate)) == (1, 1, "12.00")


def test_empty_innings_has_no_points() -> None:
    state = InningsState(
        innings_no=1, batting_team_id="A", bowling_team_id="B", max_legal_balls=120
    )
    assert build_series(state).points == ()
