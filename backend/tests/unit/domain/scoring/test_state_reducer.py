from collections.abc import Iterable
from dataclasses import dataclass, field

import pytest

from cricinsights.domain.errors import InvalidStateError
from cricinsights.domain.models.ball import Ball, Extras, Wicket, WicketKind
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.scoring.state_reducer import apply, over_chip


@dataclass
class Sim:
    """Feeds balls to the reducer, tracking seq and the over/ball counters like a scorer."""

    state: InningsState = field(
        default_factory=lambda: InningsState(
            innings_no=1, batting_team_id="A", bowling_team_id="B", max_legal_balls=120
        )
    )
    over_no: int = 0
    ball_in_over: int = 0
    legal_in_over: int = 0
    seq: int = 0

    def ball(
        self,
        striker: str,
        non_striker: str,
        bowler: str = "b1",
        *,
        runs: int = 0,
        boundary: bool = False,
        extras: Extras | None = None,
        wicket: Wicket | None = None,
    ) -> InningsState:
        if self.legal_in_over == 6:
            self.over_no += 1
            self.ball_in_over = 0
            self.legal_in_over = 0
        self.seq += 1
        self.ball_in_over += 1
        b = Ball(
            seq=self.seq,
            innings_no=self.state.innings_no,
            over_no=self.over_no,
            ball_in_over=self.ball_in_over,
            bowler_id=bowler,
            striker_id=striker,
            non_striker_id=non_striker,
            runs_bat=runs,
            extras=extras or Extras(),
            is_boundary=boundary,
            wicket=wicket,
        )
        self.legal_in_over += int(b.is_legal)
        self.state = apply(self.state, b)
        return self.state

    def dots(
        self, n: int, striker: str = "p1", non_striker: str = "p2", bowler: str = "b1"
    ) -> None:
        for _ in range(n):
            self.ball(striker, non_striker, bowler)


def runs_of(state: InningsState, ids: Iterable[str]) -> list[tuple[int, int]]:
    return [(b.runs, b.balls) for pid in ids if (b := state.batter(pid)) is not None]


# --- single deliveries ------------------------------------------------------------


def test_first_ball_brings_in_openers_and_bowler() -> None:
    sim = Sim()
    s = sim.ball("p1", "p2")
    assert [b.player_id for b in s.batters] == ["p1", "p2"]
    assert [b.player_id for b in s.bowlers] == ["b1"]
    assert str(s.score) == "0/0"
    assert str(s.overs_bowled) == "0.1"
    assert runs_of(s, ["p1", "p2"]) == [(0, 1), (0, 0)]
    bowler = s.bowler("b1")
    assert bowler is not None
    assert (bowler.legal_balls, bowler.dots) == (1, 1)
    assert s.this_over == ("•",)
    assert s.last_seq == 1


def test_apply_does_not_mutate_input_state() -> None:
    sim = Sim()
    before = sim.state
    sim.ball("p1", "p2", runs=4, boundary=True)
    assert before.runs == 0
    assert before.batters == ()


@pytest.mark.parametrize(
    ("runs", "boundary", "next_striker"),
    [
        (0, False, "p1"),
        (1, False, "p2"),
        (2, False, "p1"),
        (3, False, "p2"),
        (4, True, "p1"),
        (6, True, "p1"),
        (4, False, "p1"),
        (5, False, "p2"),
    ],
)
def test_strike_rotation_on_runs(runs: int, boundary: bool, next_striker: str) -> None:
    s = Sim().ball("p1", "p2", runs=runs, boundary=boundary)
    assert s.striker_id == next_striker
    assert s.runs == runs


def test_boundaries_counted() -> None:
    sim = Sim()
    sim.ball("p1", "p2", runs=4, boundary=True)
    sim.ball("p1", "p2", runs=6, boundary=True)
    s = sim.ball("p1", "p2", runs=4)  # all run, not a boundary
    p1 = s.batter("p1")
    assert p1 is not None
    assert (p1.runs, p1.balls, p1.fours, p1.sixes) == (14, 3, 1, 1)


# --- over boundaries ------------------------------------------------------------


def test_end_of_over_swaps_strike_and_resets_this_over() -> None:
    sim = Sim()
    sim.dots(5)
    s = sim.ball("p1", "p2")
    assert str(s.overs_bowled) == "1.0"
    assert s.striker_id == "p2"
    assert s.non_striker_id == "p1"
    assert len(s.this_over) == 6
    s = sim.ball("p2", "p1", bowler="b2")
    assert s.this_over == ("•",)
    assert [o.over_no for o in s.overs] == [0, 1]


def test_single_off_last_ball_keeps_strike() -> None:
    sim = Sim()
    sim.dots(5)
    s = sim.ball("p1", "p2", runs=1)
    assert s.striker_id == "p1"


def test_maiden_over() -> None:
    sim = Sim()
    sim.dots(6)
    bowler = sim.state.bowler("b1")
    assert bowler is not None
    assert (bowler.maidens, str(bowler.overs), bowler.runs, bowler.dots) == (1, "1.0", 0, 6)


def test_leg_byes_do_not_spoil_a_maiden() -> None:
    sim = Sim()
    sim.dots(5)
    sim.ball("p1", "p2", extras=Extras(legbyes=1))
    bowler = sim.state.bowler("b1")
    assert bowler is not None
    assert bowler.maidens == 1
    assert sim.state.runs == 1


def test_wide_spoils_a_maiden_and_over_needs_six_legal_balls() -> None:
    sim = Sim()
    sim.dots(3)
    sim.ball("p1", "p2", extras=Extras(wides=1))
    assert str(sim.state.overs_bowled) == "0.3"
    sim.dots(3)
    s = sim.state
    assert str(s.overs_bowled) == "1.0"
    assert len(s.this_over) == 7
    bowler = s.bowler("b1")
    assert bowler is not None
    assert (bowler.maidens, bowler.runs, bowler.wides) == (0, 1, 1)


def test_over_shared_by_two_bowlers_is_never_a_maiden() -> None:
    sim = Sim()
    sim.dots(3, bowler="b1")
    sim.dots(3, bowler="b2")
    assert all(b.maidens == 0 for b in sim.state.bowlers)
    assert sim.state.overs[0].bowler_ids == ("b1", "b2")


# --- wides and no-balls -------------------------------------------------------------


def test_wide_with_runs() -> None:
    s = Sim().ball("p1", "p2", extras=Extras(wides=2))  # wide + 1 run
    assert s.runs == 2
    assert s.legal_balls == 0
    assert s.extras.wides == 2
    assert s.striker_id == "p2"  # one run run
    assert runs_of(s, ["p1"]) == [(0, 0)]  # a wide is not a ball faced
    bowler = s.bowler("b1")
    assert bowler is not None
    assert (bowler.runs, bowler.legal_balls, bowler.wides, bowler.dots) == (2, 0, 1, 0)
    assert s.this_over == ("2wd",)


def test_wide_to_the_boundary_does_not_swap() -> None:
    s = Sim().ball("p1", "p2", extras=Extras(wides=5))
    assert s.striker_id == "p1"
    assert s.runs == 5


def test_noball_with_runs_off_the_bat() -> None:
    s = Sim().ball("p1", "p2", runs=4, boundary=True, extras=Extras(noballs=1))
    assert s.runs == 5
    assert s.legal_balls == 0
    assert runs_of(s, ["p1"]) == [(4, 1)]  # a no-ball counts as a ball faced
    bowler = s.bowler("b1")
    assert bowler is not None
    assert (bowler.runs, bowler.legal_balls, bowler.noballs) == (5, 0, 1)
    assert s.extras.noballs == 1
    assert s.this_over == ("4nb",)


def test_noball_with_byes() -> None:
    s = Sim().ball("p1", "p2", extras=Extras(noballs=1, byes=1))
    assert s.runs == 2
    assert (s.extras.noballs, s.extras.byes) == (1, 1)
    bowler = s.bowler("b1")
    assert bowler is not None
    assert bowler.runs == 1  # only the no-ball is charged to the bowler
    assert s.striker_id == "p2"


def test_byes_and_penalty() -> None:
    sim = Sim()
    sim.ball("p1", "p2", extras=Extras(byes=4))
    s = sim.ball("p1", "p2", extras=Extras(penalty=5))
    assert s.runs == 9
    assert (s.extras.byes, s.extras.penalty, s.extras.total) == (4, 5, 9)
    bowler = s.bowler("b1")
    assert bowler is not None
    assert bowler.runs == 0
    assert s.this_over == ("4b", "5")


# --- wickets ------------------------------------------------------------------------


def test_bowled_wicket_and_fall_of_wicket() -> None:
    sim = Sim()
    sim.ball("p1", "p2", runs=4, boundary=True)
    s = sim.ball("p1", "p2", wicket=Wicket(WicketKind.BOWLED, "p1"))
    assert str(s.score) == "4/1"
    p1 = s.batter("p1")
    assert p1 is not None and p1.is_out and p1.dismissal is not None
    assert p1.dismissal.bowler_id == "b1"
    assert s.fall_of_wickets[0].runs == 4
    assert str(s.fall_of_wickets[0].overs) == "0.2"
    assert s.fall_of_wickets[0].player_out_id == "p1"
    assert s.striker_id is None and s.non_striker_id == "p2"
    bowler = s.bowler("b1")
    assert bowler is not None and bowler.wickets == 1
    assert s.this_over[-1] == "W"
    assert s.current_partnership is None


def test_new_batter_starts_next_partnership() -> None:
    sim = Sim()
    sim.ball("p1", "p2", runs=1)
    sim.ball("p2", "p1", wicket=Wicket(WicketKind.CAUGHT, "p2", ("f1",)))
    s = sim.ball("p3", "p1", runs=2)
    assert [b.player_id for b in s.batters] == ["p1", "p2", "p3"]
    assert len(s.partnerships) == 2
    first, second = s.partnerships
    assert (first.wicket_number, first.runs, first.is_unbroken) == (1, 1, False)
    assert (second.wicket_number, second.batter_a_id, second.batter_b_id) == (2, "p1", "p3")
    assert (second.batter_b_runs, second.runs) == (2, 2)


def test_run_out_completing_a_run() -> None:
    s = Sim().ball("p1", "p2", runs=1, wicket=Wicket(WicketKind.RUN_OUT, "p1", ("f1",)))
    assert str(s.score) == "1/1"
    p1 = s.batter("p1")
    assert p1 is not None and p1.dismissal is not None
    assert p1.dismissal.bowler_id is None  # run outs are not the bowler's wicket
    assert p1.runs == 1
    bowler = s.bowler("b1")
    assert bowler is not None and bowler.wickets == 0
    # p1 ran to the other end and was run out there; p2 is now on strike.
    assert s.striker_id == "p2"
    assert s.non_striker_id is None


def test_non_striker_dismissal() -> None:
    s = Sim().ball("p1", "p2", wicket=Wicket(WicketKind.RUN_OUT, "p2", ("f1",)))
    p2 = s.batter("p2")
    assert p2 is not None and p2.is_out
    assert p2.balls == 0
    p1 = s.batter("p1")
    assert p1 is not None and not p1.is_out and p1.balls == 1
    assert s.striker_id == "p1"
    assert s.non_striker_id is None
    assert s.fall_of_wickets[0].player_out_id == "p2"


def test_stumped_off_a_wide() -> None:
    s = Sim().ball(
        "p1", "p2", extras=Extras(wides=1), wicket=Wicket(WicketKind.STUMPED, "p1", ("k",))
    )
    assert str(s.score) == "1/1"
    assert s.legal_balls == 0
    bowler = s.bowler("b1")
    assert bowler is not None and bowler.wickets == 1


def test_all_out_blocks_further_balls() -> None:
    sim = Sim()
    batters = [f"p{i}" for i in range(1, 12)]
    non_striker = batters[0]
    for i, striker in enumerate(batters[1:], start=1):
        sim.ball(
            striker, non_striker, bowler=f"b{i % 2}", wicket=Wicket(WicketKind.BOWLED, striker)
        )
    assert sim.state.wickets == 10
    assert sim.state.is_complete
    with pytest.raises(InvalidStateError):
        sim.ball("p1", "p12")


# --- retirements ------------------------------------------------------------------


def test_retired_hurt_is_not_a_wicket_and_batter_can_return() -> None:
    sim = Sim()
    sim.ball("p1", "p2", runs=2)
    s = sim.ball("p1", "p2", wicket=Wicket(WicketKind.RETIRED_HURT, "p1"))
    assert s.wickets == 0
    assert s.fall_of_wickets == ()
    p1 = s.batter("p1")
    assert p1 is not None and not p1.is_out and p1.dismissal is not None
    assert s.this_over[-1] == "•"
    s = sim.ball("p3", "p2", runs=1)
    assert len(s.partnerships) == 2
    assert s.partnerships[1].wicket_number == 1  # still the stand for the 1st wicket
    s = sim.ball("p2", "p3", wicket=Wicket(WicketKind.BOWLED, "p2"))
    s = sim.ball("p1", "p3", runs=1)  # p1 returns
    p1 = s.batter("p1")
    assert p1 is not None and p1.dismissal is None
    assert (p1.runs, p1.balls) == (3, 3)


def test_retired_out_counts_as_a_wicket_not_for_the_bowler() -> None:
    s = Sim().ball("p1", "p2", wicket=Wicket(WicketKind.RETIRED_OUT, "p1"))
    assert s.wickets == 1
    bowler = s.bowler("b1")
    assert bowler is not None and bowler.wickets == 0


# --- chase and guards -------------------------------------------------------------


def test_chase_ends_when_target_reached() -> None:
    sim = Sim(
        state=InningsState(
            innings_no=2, batting_team_id="B", bowling_team_id="A", max_legal_balls=120, target=6
        )
    )
    s = sim.ball("p1", "p2", runs=6, boundary=True)
    assert s.is_complete
    assert s.runs_needed == 0
    with pytest.raises(InvalidStateError):
        sim.ball("p1", "p2")


def test_rejects_wrong_innings_and_stale_seq() -> None:
    sim = Sim()
    sim.ball("p1", "p2")
    stale = Ball(1, 1, 0, 2, "b1", "p1", "p2")
    with pytest.raises(InvalidStateError):
        apply(sim.state, stale)
    wrong_innings = Ball(5, 2, 0, 2, "b1", "p1", "p2")
    with pytest.raises(InvalidStateError):
        apply(sim.state, wrong_innings)


def test_rejects_dismissed_batter_and_batter_bowling() -> None:
    sim = Sim()
    sim.ball("p1", "p2", wicket=Wicket(WicketKind.BOWLED, "p1"))
    with pytest.raises(InvalidStateError):
        apply(sim.state, Ball(2, 1, 0, 2, "b1", "p1", "p2"))
    with pytest.raises(InvalidStateError):
        apply(sim.state, Ball(2, 1, 0, 2, "p1", "p3", "p2"))


def test_rejects_over_going_backwards() -> None:
    sim = Sim()
    sim.dots(6)
    sim.ball("p2", "p1", bowler="b2")
    with pytest.raises(InvalidStateError):
        apply(sim.state, Ball(99, 1, 0, 7, "b1", "p1", "p2"))


@pytest.mark.parametrize(
    ("ball", "chip"),
    [
        (Ball(1, 1, 0, 1, "b", "s", "n"), "•"),
        (Ball(1, 1, 0, 1, "b", "s", "n", runs_bat=3), "3"),
        (Ball(1, 1, 0, 1, "b", "s", "n", extras=Extras(wides=1)), "wd"),
        (Ball(1, 1, 0, 1, "b", "s", "n", extras=Extras(noballs=1)), "nb"),
        (Ball(1, 1, 0, 1, "b", "s", "n", extras=Extras(noballs=1, legbyes=2)), "2nb"),
        (Ball(1, 1, 0, 1, "b", "s", "n", extras=Extras(legbyes=1)), "1lb"),
        (Ball(1, 1, 0, 1, "b", "s", "n", wicket=Wicket(WicketKind.LBW, "s")), "W"),
    ],
)
def test_over_chips(ball: Ball, chip: str) -> None:
    assert over_chip(ball) == chip
