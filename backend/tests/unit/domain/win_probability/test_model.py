"""PT.20: win probability formula, hand-computed with fixed test parameters.

Params: runs/ball 1.5, wicket exponent 0.5, spread 3 * sqrt(balls) + 2.
E(b, w) = b * 1.5 * sqrt(w / 10); E_full = E(120, 10) = 180; sigma(120) = 34.863.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from cricinsights.config import REPO_ROOT, load_win_probability_config
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.win_probability.model import (
    FormatParams,
    batting_side_chance,
    expected_runs,
)

P = FormatParams(runs_per_ball=1.5, wicket_exponent=0.5, spread_per_sqrt_ball=3, spread_floor=2)


def state(runs: int, wickets: int, legal: int, target: int | None = None) -> InningsState:
    return InningsState(
        innings_no=2 if target else 1,
        batting_team_id="A",
        bowling_team_id="B",
        max_legal_balls=120,
        target=target,
        runs=runs,
        wickets=wickets,
        legal_balls=legal,
    )


def test_before_the_first_ball_is_even() -> None:
    # projected 180 vs E_full 180, +0.5 tie run: Phi(0.5 / 49.30) = 0.504
    assert batting_side_chance(state(0, 0, 0), P) == pytest.approx(0.5040, abs=1e-4)


def test_batting_first_mid_innings() -> None:
    # 90/1 after 10 overs: E(60, 9) = 85.38 -> projected 175.38; sigma hypot(25.24, 34.86)
    # z = (175.38 + 0.5 - 180) / 43.04 = -0.0957 -> 0.462
    assert batting_side_chance(state(90, 1, 60), P) == pytest.approx(0.4619, abs=1e-4)


def test_innings_break_big_total() -> None:
    # 200 after 20 overs: z = 20.5 / hypot(2, 34.86) = 0.587 -> 0.721
    assert batting_side_chance(state(200, 4, 120), P) == pytest.approx(0.7214, abs=1e-4)


def test_mid_chase() -> None:
    # need 51 off 30 with 7 in hand: E = 30 * 1.5 * sqrt(.7) = 37.65; sigma 18.43
    # z = (37.65 - 50.5) / 18.43 = -0.697 -> 0.243
    assert batting_side_chance(state(100, 3, 90, target=151), P) == pytest.approx(0.2428, abs=1e-4)


def test_death_over_chase() -> None:
    # need 10 off 6 with 2 in hand: E = 4.02; sigma 9.35; z = -0.586 -> 0.279
    assert batting_side_chance(state(141, 8, 114, target=151), P) == pytest.approx(0.2791, abs=1e-4)


def test_finished_chases() -> None:
    assert batting_side_chance(state(151, 5, 100, target=151), P) == 1.0  # target reached
    assert batting_side_chance(state(140, 5, 120, target=151), P) == 0.0  # out of balls
    assert batting_side_chance(state(140, 10, 90, target=151), P) == 0.0  # all out
    assert batting_side_chance(state(150, 6, 120, target=151), P) == 0.5  # scores level: tie


def test_expected_runs_edges() -> None:
    assert expected_runs(0, 10, P) == 0.0
    assert expected_runs(60, 0, P) == 0.0
    assert expected_runs(120, 10, P) == pytest.approx(180)


def test_shipped_config_and_validation(tmp_path: Path) -> None:
    config = load_win_probability_config(REPO_ROOT / "config")
    assert config.version == "win_probability_v1"
    assert config.params("T20").runs_per_ball > 0
    with pytest.raises(InvalidConfigError, match="ODI"):
        config.params("ODI")
    with pytest.raises(InvalidConfigError, match="positive"):
        FormatParams(runs_per_ball=0, wicket_exponent=1, spread_per_sqrt_ball=1, spread_floor=1)


# --- properties ------------------------------------------------------------------------

chases = st.tuples(st.integers(0, 250), st.integers(0, 9), st.integers(0, 119), st.integers(1, 260))


@given(chases)
def test_chance_is_a_probability(case: tuple[int, int, int, int]) -> None:
    runs, wickets, legal, target = case
    for s in (state(runs, wickets, legal), state(min(runs, target - 1), wickets, legal, target)):
        assert 0.0 <= batting_side_chance(s, P) <= 1.0


@given(chases)
def test_needing_more_runs_never_helps(case: tuple[int, int, int, int]) -> None:
    runs, wickets, legal, target = case
    runs = min(runs, target - 1)
    easier = batting_side_chance(state(runs, wickets, legal, target), P)
    harder = batting_side_chance(state(runs, wickets, legal, target + 5), P)
    assert harder <= easier


@given(chases)
def test_more_wickets_in_hand_never_hurts(case: tuple[int, int, int, int]) -> None:
    runs, wickets, legal, target = case
    runs = min(runs, target - 1)
    fewer_down = batting_side_chance(state(runs, max(wickets - 1, 0), legal, target), P)
    assert fewer_down >= batting_side_chance(state(runs, wickets, legal, target), P)
    first_fewer = batting_side_chance(state(runs, max(wickets - 1, 0), legal), P)
    assert first_fewer >= batting_side_chance(state(runs, wickets, legal), P)
