"""PT.40: batting and bowling totals for the Player Card (B10)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.players.stats import (
    BattingLine,
    BowlingLine,
    Milestones,
    batting_totals,
    bowling_totals,
)

M = Milestones(50, 100)


def test_batting_totals() -> None:
    t = batting_totals(
        [
            BattingLine(105, 60, 10, 5, is_out=False),
            BattingLine(50, 40, 4, 1, is_out=True),
            BattingLine(49, 30, 3, 2, is_out=True),
            BattingLine(0, 1, 0, 0, is_out=True),
        ],
        M,
    )
    assert (t.innings, t.not_outs, t.runs, t.balls, t.fours, t.sixes) == (4, 1, 204, 131, 17, 8)
    assert (t.highest, t.highest_not_out, t.fifties, t.hundreds) == (105, True, 1, 1)
    assert t.average == Decimal("68.00")
    assert t.strike_rate == Decimal("155.73")


def test_never_out_has_no_average_and_ties_prefer_not_out() -> None:
    t = batting_totals(
        [BattingLine(30, 20, 0, 0, is_out=True), BattingLine(30, 10, 0, 0, is_out=False)], M
    )
    assert (t.highest, t.highest_not_out) == (30, True)
    only_not_out = batting_totals([BattingLine(12, 0, 0, 0, is_out=False)], M)
    assert only_not_out.average is None and only_not_out.strike_rate is None
    empty = batting_totals([], M)
    assert (empty.innings, empty.highest, empty.highest_not_out) == (0, 0, False)


def test_bowling_totals_and_best() -> None:
    t = bowling_totals(
        [
            BowlingLine(24, 30, 2, 0),
            BowlingLine(24, 24, 3, 1),
            BowlingLine(18, 20, 3, 0),  # 3 wickets for fewer runs: the best
            BowlingLine(0, 0, 0, 0),  # never bowled: not an innings
            BowlingLine(0, 2, 0, 0),  # only wides: an innings
        ]
    )
    assert (t.innings, t.legal_balls, t.runs, t.wickets, t.maidens) == (4, 66, 76, 8, 1)
    assert t.best == "3/20"
    assert t.economy == Decimal("6.91")
    assert t.average == Decimal("9.50")


def test_no_wicket_and_no_bowling() -> None:
    t = bowling_totals([BowlingLine(12, 20, 0, 0)])
    assert t.average is None and t.best == "0/20" and t.economy == Decimal("10.00")
    empty = bowling_totals([])
    assert empty.best is None and empty.economy is None


@pytest.mark.parametrize(("fifty", "hundred"), [(0, 100), (100, 50), (50, 50)])
def test_bad_milestones_fail(fifty: int, hundred: int) -> None:
    with pytest.raises(InvalidModelError):
        Milestones(fifty, hundred)
