from decimal import Decimal

import pytest

from cricinsights.domain.errors import InvalidOversError, InvalidScoreError
from cricinsights.domain.values.overs import Overs
from cricinsights.domain.values.run_rate import RunRate
from cricinsights.domain.values.score import Score

# --- Overs -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("balls", "notation"),
    [(0, "0.0"), (1, "0.1"), (5, "0.5"), (6, "1.0"), (7, "1.1"), (87, "14.3"), (120, "20.0")],
)
def test_overs_notation_round_trip(balls: int, notation: str) -> None:
    assert str(Overs(balls)) == notation
    assert Overs.from_notation(notation) == Overs(balls)


def test_overs_rollover_from_point_five_to_next_over() -> None:
    assert str(Overs(Overs.from_notation("0.5").legal_balls + 1)) == "1.0"


def test_overs_parts() -> None:
    overs = Overs(87)
    assert (overs.completed_overs, overs.balls_in_over) == (14, 3)


def test_overs_whole_number_notation() -> None:
    assert Overs.from_notation("20") == Overs(120)


@pytest.mark.parametrize("bad", ["0.6", "14.7", "", "abc", "1.x", "-1.0", "1."])
def test_overs_rejects_invalid_notation(bad: str) -> None:
    with pytest.raises(InvalidOversError):
        Overs.from_notation(bad)


def test_overs_rejects_negative_balls() -> None:
    with pytest.raises(InvalidOversError):
        Overs(-1)


def test_overs_ordering() -> None:
    assert Overs(6) > Overs(5)


# --- Score -----------------------------------------------------------------


def test_score_display_and_all_out() -> None:
    assert str(Score(155, 8)) == "155/8"
    assert str(Score()) == "0/0"
    assert not Score(155, 8).all_out
    assert Score(96, 10).all_out


@pytest.mark.parametrize(("runs", "wickets"), [(-1, 0), (0, -1), (0, 11)])
def test_score_rejects_out_of_range(runs: int, wickets: int) -> None:
    with pytest.raises(InvalidScoreError):
        Score(runs, wickets)


# --- RunRate ---------------------------------------------------------------


def test_crr_with_zero_balls_has_no_value() -> None:
    rate = RunRate.of(0, 0)
    assert rate.value is None
    assert str(rate) == "-"


def test_crr_two_decimal_rounding() -> None:
    # 87 runs off 87 balls (14.3 overs) = 6.00
    assert str(RunRate.of(87, 87)) == "6.00"
    # 100 runs off 70 balls = 8.5714... -> 8.57
    assert RunRate.of(100, 70).value == Decimal("8.57")
    # 1 run off 8 balls = 0.75 exactly; 1 off 16 = 0.375 -> rounds half up to 0.38
    assert str(RunRate.of(1, 16)) == "0.38"


def test_rrr() -> None:
    # needs 50 off 30 balls -> 10.00
    assert str(RunRate.required(50, 30)) == "10.00"
    # target already reached -> 0.00
    assert str(RunRate.required(-3, 12)) == "0.00"
    # no balls left -> undefined
    assert RunRate.required(5, 0).value is None


def test_run_rate_rejects_negative_inputs() -> None:
    with pytest.raises(InvalidScoreError):
        RunRate.of(-1, 6)
    with pytest.raises(InvalidScoreError):
        RunRate.of(1, -6)
