"""Property-based cricket invariants over randomly generated innings (P1.5)."""

from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from cricinsights.domain.models.ball import Ball, Extras, Wicket, WicketKind
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.scoring.state_reducer import apply

MAX_BALLS = 120

OUTCOMES = st.one_of(
    st.tuples(st.just("runs"), st.integers(0, 3)),
    st.tuples(st.just("four"), st.just(4)),
    st.tuples(st.just("six"), st.just(6)),
    st.tuples(st.just("wide"), st.integers(1, 5)),
    st.tuples(st.just("noball"), st.integers(0, 6)),
    st.tuples(st.just("noball_bye"), st.integers(1, 2)),
    st.tuples(st.just("bye"), st.integers(1, 4)),
    st.tuples(st.just("legbye"), st.integers(1, 4)),
    st.tuples(st.just("penalty"), st.just(5)),
    st.tuples(st.just("bowled"), st.just(0)),
    st.tuples(st.just("caught"), st.just(0)),
    st.tuples(st.just("run_out_striker"), st.integers(0, 2)),
    st.tuples(st.just("run_out_non_striker"), st.integers(0, 2)),
    st.tuples(st.just("stumped_wide"), st.just(1)),
    st.tuples(st.just("retired_hurt"), st.just(0)),
)


@dataclass
class Generated:
    balls: list[Ball]
    faced: Counter[str]  # balls faced per batter, counted independently of the reducer


def build_innings(outcomes: list[tuple[str, int]]) -> Generated:
    """Turn random outcomes into a legal delivery sequence, managing the crease like a scorer."""
    balls: list[Ball] = []
    faced: Counter[str] = Counter()
    next_batter = 3
    striker, non_striker = "p1", "p2"
    over_no = legal_in_over = ball_in_over = 0
    wickets = legal = 0

    for seq, (kind, n) in enumerate(outcomes, start=1):
        if wickets == 10 or legal == MAX_BALLS:
            break
        if legal_in_over == 6:
            over_no, legal_in_over, ball_in_over = over_no + 1, 0, 0
        ball_in_over += 1
        bowler = f"b{over_no % 5}"
        runs_bat, boundary, extras, wicket = 0, False, Extras(), None
        match kind:
            case "runs":
                runs_bat = n
            case "four" | "six":
                runs_bat, boundary = n, True
            case "wide":
                extras = Extras(wides=n)
            case "noball":
                runs_bat, boundary, extras = n, n in (4, 6), Extras(noballs=1)
            case "noball_bye":
                extras = Extras(noballs=1, byes=n)
            case "bye":
                extras = Extras(byes=n)
            case "legbye":
                extras = Extras(legbyes=n)
            case "penalty":
                extras = Extras(penalty=n)
            case "bowled":
                wicket = Wicket(WicketKind.BOWLED, striker)
            case "caught":
                wicket = Wicket(WicketKind.CAUGHT, striker, ("f",))
            case "run_out_striker":
                runs_bat, wicket = n, Wicket(WicketKind.RUN_OUT, striker, ("f",))
            case "run_out_non_striker":
                runs_bat, wicket = n, Wicket(WicketKind.RUN_OUT, non_striker, ("f",))
            case "stumped_wide":
                extras, wicket = Extras(wides=1), Wicket(WicketKind.STUMPED, striker, ("k",))
            case "retired_hurt":
                wicket = Wicket(WicketKind.RETIRED_HURT, striker)

        ball = Ball(
            seq, 1, over_no, ball_in_over, bowler, striker, non_striker,
            runs_bat=runs_bat, extras=extras, is_boundary=boundary, wicket=wicket,
        )  # fmt: skip
        balls.append(ball)
        if ball.faced_by_striker:
            faced[striker] += 1
        legal += int(ball.is_legal)
        legal_in_over += int(ball.is_legal)

        if ball.runs_run % 2 == 1:
            striker, non_striker = non_striker, striker
        if ball.is_legal and legal_in_over == 6:
            striker, non_striker = non_striker, striker
        if wicket is not None:
            wickets += int(wicket.kind.counts_as_wicket)
            if next_batter > 11:  # retired-hurt used up the last spare batter
                break
            newcomer = f"p{next_batter}"
            next_batter += 1
            if wicket.player_out_id == striker:
                striker = newcomer
            else:
                non_striker = newcomer
    return Generated(balls, faced)


def replay(balls: list[Ball]) -> InningsState:
    state = InningsState(
        innings_no=1, batting_team_id="A", bowling_team_id="B", max_legal_balls=MAX_BALLS
    )
    for ball in balls:
        state = apply(state, ball)
    return state


innings_strategy = st.lists(OUTCOMES, min_size=1, max_size=160).map(build_innings)

PROPERTY_SETTINGS = settings(
    max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow]
)


@PROPERTY_SETTINGS
@given(innings_strategy)
def test_total_equals_bat_runs_plus_extras(gen: Generated) -> None:
    state = replay(gen.balls)
    assert state.runs == sum(b.runs for b in state.batters) + state.extras.total
    assert state.runs == sum(b.total_runs for b in gen.balls)


@PROPERTY_SETTINGS
@given(innings_strategy)
def test_every_completed_over_has_six_legal_balls(gen: Generated) -> None:
    state = replay(gen.balls)
    for over in state.overs[:-1]:
        assert over.legal_balls == 6
    assert state.overs[-1].legal_balls <= 6
    assert sum(o.legal_balls for o in state.overs) == state.legal_balls
    assert sum(o.runs for o in state.overs) == state.runs


@PROPERTY_SETTINGS
@given(innings_strategy)
def test_batter_balls_faced_never_include_wides(gen: Generated) -> None:
    state = replay(gen.balls)
    for batter in state.batters:
        assert batter.balls == gen.faced[batter.player_id]
    assert sum(b.balls for b in state.batters) == sum(1 for b in gen.balls if not b.extras.wides)


@PROPERTY_SETTINGS
@given(innings_strategy)
def test_bowling_figures_match_legal_balls_and_runs(gen: Generated) -> None:
    state = replay(gen.balls)
    assert sum(b.legal_balls for b in state.bowlers) == state.legal_balls
    not_charged = state.extras.byes + state.extras.legbyes + state.extras.penalty
    assert sum(b.runs for b in state.bowlers) + not_charged == state.runs
    assert sum(b.wickets for b in state.bowlers) <= state.wickets
    for bowler in state.bowlers:
        assert bowler.maidens <= bowler.legal_balls // 6
        assert bowler.dots <= bowler.legal_balls


@PROPERTY_SETTINGS
@given(innings_strategy)
def test_wickets_partnerships_and_fall_of_wickets_agree(gen: Generated) -> None:
    state = replay(gen.balls)
    assert state.wickets == len(state.fall_of_wickets)
    assert state.wickets == sum(b.is_out for b in state.batters)
    assert [f.wicket_number for f in state.fall_of_wickets] == list(range(1, state.wickets + 1))
    assert all(a.runs <= b.runs for a, b in pairwise(state.fall_of_wickets))
    assert sum(p.runs for p in state.partnerships) == state.runs
    assert sum(p.balls for p in state.partnerships) == sum(b.balls for b in state.batters)
    assert sum(1 for p in state.partnerships if p.is_unbroken) <= 1


@PROPERTY_SETTINGS
@given(innings_strategy)
def test_replay_is_deterministic(gen: Generated) -> None:
    assert replay(gen.balls) == replay(gen.balls)
