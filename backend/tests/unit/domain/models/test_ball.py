import pytest

from cricinsights.domain.errors import InvalidBallError
from cricinsights.domain.models.ball import (
    Ball,
    Extras,
    ExtrasType,
    Placement,
    PlacementDepth,
    PlacementSource,
    Wicket,
    WicketKind,
)


def make_ball(**overrides: object) -> Ball:
    fields: dict[str, object] = {
        "seq": 1,
        "innings_no": 1,
        "over_no": 0,
        "ball_in_over": 1,
        "bowler_id": "bowler",
        "striker_id": "striker",
        "non_striker_id": "runner",
    }
    fields.update(overrides)
    return Ball(**fields)  # type: ignore[arg-type]


# --- Extras ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("extras", "primary", "legal"),
    [
        (Extras(), ExtrasType.NONE, True),
        (Extras(wides=1), ExtrasType.WIDE, False),
        (Extras(noballs=1), ExtrasType.NOBALL, False),
        (Extras(byes=2), ExtrasType.BYE, True),
        (Extras(legbyes=1), ExtrasType.LEGBYE, True),
        (Extras(penalty=5), ExtrasType.PENALTY, True),
        (Extras(noballs=1, byes=2), ExtrasType.NOBALL, False),
        (Extras(wides=1, penalty=5), ExtrasType.WIDE, False),
    ],
)
def test_extras_primary_type_and_legality(extras: Extras, primary: ExtrasType, legal: bool) -> None:
    assert extras.primary_type is primary
    assert extras.is_legal_delivery is legal


def test_extras_total() -> None:
    assert Extras(noballs=1, legbyes=2, penalty=5).total == 8


@pytest.mark.parametrize(
    "kwargs",
    [
        {"wides": 1, "noballs": 1},
        {"wides": 1, "byes": 1},
        {"wides": 1, "legbyes": 1},
        {"byes": 1, "legbyes": 1},
        {"byes": -1},
    ],
)
def test_extras_rejects_impossible_combinations(kwargs: dict[str, int]) -> None:
    with pytest.raises(InvalidBallError):
        Extras(**kwargs)


# --- Ball --------------------------------------------------------------------


def test_plain_ball_properties() -> None:
    ball = make_ball(runs_bat=1)
    assert ball.is_legal
    assert ball.total_runs == 1
    assert ball.bowler_runs == 1
    assert ball.faced_by_striker
    assert ball.runs_run == 1


def test_wide_properties() -> None:
    ball = make_ball(extras=Extras(wides=5))  # wide that went to the boundary
    assert not ball.is_legal
    assert not ball.faced_by_striker
    assert ball.bowler_runs == 5
    assert ball.runs_run == 4


def test_noball_with_runs_off_bat() -> None:
    ball = make_ball(runs_bat=4, is_boundary=True, extras=Extras(noballs=1))
    assert not ball.is_legal
    assert ball.faced_by_striker
    assert ball.total_runs == 5
    assert ball.bowler_runs == 5
    assert ball.runs_run == 0


def test_byes_are_not_charged_to_bowler() -> None:
    ball = make_ball(extras=Extras(legbyes=3))
    assert ball.bowler_runs == 0
    assert ball.total_runs == 3
    assert ball.runs_run == 3


def test_four_runs_run_is_not_a_boundary() -> None:
    ball = make_ball(runs_bat=4, is_boundary=False)
    assert ball.runs_run == 4


@pytest.mark.parametrize(
    "overrides",
    [
        {"seq": 0},
        {"innings_no": 0},
        {"over_no": -1},
        {"ball_in_over": 0},
        {"runs_bat": -1},
        {"non_striker_id": "striker"},
        {"bowler_id": "striker"},
        {"runs_bat": 1, "extras": Extras(wides=1)},
        {"runs_bat": 3, "is_boundary": True},
    ],
)
def test_ball_rejects_invalid_deliveries(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidBallError):
        make_ball(**overrides)


# --- Wickets -----------------------------------------------------------------


def test_bowler_credit_and_counting() -> None:
    assert WicketKind.CAUGHT.credited_to_bowler
    assert not WicketKind.RUN_OUT.credited_to_bowler
    assert WicketKind.RUN_OUT.counts_as_wicket
    assert WicketKind.RETIRED_OUT.counts_as_wicket
    assert not WicketKind.RETIRED_HURT.counts_as_wicket
    assert WicketKind.RETIRED_HURT.is_retirement


def test_run_out_of_non_striker_is_valid() -> None:
    ball = make_ball(wicket=Wicket(WicketKind.RUN_OUT, "runner", ("fielder",)))
    assert ball.wicket is not None


def test_stumped_off_a_wide_is_valid() -> None:
    make_ball(extras=Extras(wides=1), wicket=Wicket(WicketKind.STUMPED, "striker", ("keeper",)))


def test_run_out_off_a_noball_is_valid() -> None:
    make_ball(extras=Extras(noballs=1), wicket=Wicket(WicketKind.RUN_OUT, "striker"))


def test_non_striker_can_retire() -> None:
    make_ball(wicket=Wicket(WicketKind.RETIRED_HURT, "runner"))


@pytest.mark.parametrize(
    ("extras", "wicket"),
    [
        (Extras(), Wicket(WicketKind.BOWLED, "runner")),
        (Extras(), Wicket(WicketKind.RUN_OUT, "someone-else")),
        (Extras(), Wicket(WicketKind.RETIRED_HURT, "someone-else")),
        (Extras(noballs=1), Wicket(WicketKind.BOWLED, "striker")),
        (Extras(noballs=1), Wicket(WicketKind.CAUGHT, "striker")),
        (Extras(wides=1), Wicket(WicketKind.CAUGHT, "striker")),
        (Extras(wides=1), Wicket(WicketKind.LBW, "striker")),
    ],
)
def test_impossible_dismissals_are_rejected(extras: Extras, wicket: Wicket) -> None:
    with pytest.raises(InvalidBallError):
        make_ball(extras=extras, wicket=wicket)


# --- Placement ---------------------------------------------------------------


def test_placement_with_zone_or_coordinates() -> None:
    Placement(PlacementSource.PARSED, zone=5, depth=PlacementDepth.OUTER)
    Placement(PlacementSource.PROVIDER, x=0.2, y=0.9)


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"x": 0.5},
        {"zone": 3, "x": 0.5},
        {"x": 1.2, "y": 0.5},
        {"zone": 0},
    ],
)
def test_placement_rejects_invalid(kwargs: dict[str, object]) -> None:
    with pytest.raises(InvalidBallError):
        Placement(PlacementSource.PROVIDER, **kwargs)  # type: ignore[arg-type]
