"""PT.15: Pressure Index against 15 hand-computed scenarios (default profile = pressure_v1 spec).

Weights D .25, B .25, R .35, W .15; caps dots 6, drought 18, rrr_gap 6, par_gap 4,
wickets 3 in 30 balls; T20 par 8.0. Each expected PI is worked out in the comment.
"""

from __future__ import annotations

from fractions import Fraction

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from cricinsights.config import REPO_ROOT, load_pressure_config
from cricinsights.domain.models.ball import Ball, Extras, Wicket, WicketKind
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.pressure.pressure_index import (
    PressureConfig,
    PressureReading,
    innings_pressure,
)
from cricinsights.domain.scoring.state_reducer import apply

CONFIG = load_pressure_config(REPO_ROOT / "config")
PAR = CONFIG.par_rate("T20")


IPL = CONFIG.for_series("Indian Premier League, Final")


def play(
    codes: str,
    target: int | None = None,
    max_legal: int = 120,
    config: PressureConfig = CONFIG,
) -> list[PressureReading]:
    """Codes: 0-6 runs (4/6 boundaries), W bowled, R retired hurt, w wide, s wide+stumped,
    n no-ball hit for four, l one leg bye."""
    state = InningsState(
        innings_no=2 if target else 1,
        batting_team_id="A",
        bowling_team_id="B",
        max_legal_balls=max_legal,
        target=target,
    )
    striker, non_striker, next_in = "p1", "p2", 3
    pairs: list[tuple[Ball, InningsState]] = []
    legal = over = in_over = 0
    for seq, code in enumerate(codes, start=1):
        if legal == max_legal or (target is not None and state.runs >= target):
            break  # innings over
        if legal and legal % 6 == 0 and in_over:
            over, in_over = over + 1, 0
            striker, non_striker = non_striker, striker
        in_over += 1
        runs, boundary, extras, wicket = 0, False, Extras(), None
        if code.isdigit():
            runs, boundary = int(code), code in "46"
        elif code == "W":
            wicket = Wicket(WicketKind.BOWLED, striker)
        elif code == "R":
            wicket = Wicket(WicketKind.RETIRED_HURT, striker)
        elif code == "w":
            extras = Extras(wides=1)
        elif code == "s":
            extras, wicket = Extras(wides=1), Wicket(WicketKind.STUMPED, striker, ("k",))
        elif code == "n":
            runs, boundary, extras = 4, True, Extras(noballs=1)
        elif code == "l":
            extras = Extras(legbyes=1)
        ball = Ball(
            seq, state.innings_no, over, in_over, "b1", striker, non_striker,
            runs_bat=runs, extras=extras, is_boundary=boundary, wicket=wicket,
        )  # fmt: skip
        state = apply(state, ball)
        pairs.append((ball, state))
        legal += int(ball.is_legal)
        if ball.runs_run % 2 == 1:
            striker, non_striker = non_striker, striker
        if wicket is not None:
            striker = f"p{next_in}" if wicket.player_out_id == striker else striker
            next_in += 1
    return list(innings_pressure(pairs, config, config.par_rate("T20")))


def last(codes: str, target: int | None = None, max_legal: int = 120) -> PressureReading:
    return play(codes, target, max_legal)[-1]


# 1. Batting first, one dot: D 1/6, B 1/18, R clamp((8-0)/4)=1 -> .0417+.0139+.35 = .4056
def test_01_first_ball_dot_batting_first() -> None:
    r = last("0")
    assert (r.pi, r.band) == (41, "Building")
    assert (r.dots, r.drought, r.rate, r.wickets) == (
        Fraction(1, 6),
        Fraction(1, 18),
        Fraction(1),
        Fraction(0),
    )


# 2. Boundary first ball: D 0, B 0, CRR 24 > par -> R 0 -> 0
def test_02_boundary_resets_everything() -> None:
    r = last("4")
    assert (r.pi, r.band, r.balls_since_boundary) == (0, "Low", 0)


# 3. Six dots: D 1, B 6/18, R 1 -> .25+.0833+.35 = .6833
def test_03_dot_streak_hits_cap() -> None:
    assert (last("000000").pi, last("000000").band) == (68, "High")


# 4. Six dots, a wide, a dot: streak 7 (wide keeps it), B 7/18, CRR 6/7 -> R 1 -> .6972
def test_04_wide_does_not_reset_dot_streak() -> None:
    readings = play("000000w0")
    assert len(readings) == 7  # no reading for the wide
    r = readings[-1]
    assert (r.dot_streak, r.balls_since_boundary, r.pi) == (7, 7, 70)


# 5. Three dots, no-ball hit for four, a dot: streak 4, drought 1, 5 runs off 4 balls:
#    CRR 7.5, R .125 -> .1667+.0139+.0438 = .2243
def test_05_no_ball_boundary_ends_drought_but_keeps_dot_streak() -> None:
    r = last("000n0")
    assert (r.dot_streak, r.balls_since_boundary) == (4, 1)
    assert r.current_rate == Fraction(15, 2)
    assert r.rate == Fraction(1, 8)
    assert r.pi == 22


# 6. Dot, leg bye, dot: the leg bye scores, so streak restarts at 1; drought 3; CRR 2 ->
#    R 1 -> .0417+.0417+.35 = .4333
def test_06_leg_bye_breaks_dot_streak() -> None:
    r = last("0l0")
    assert (r.dot_streak, r.balls_since_boundary, r.pi) == (1, 3, 43)


# 7. Three wickets in three balls: D .5, B 3/18, R 1, W 1 -> .125+.0417+.35+.15 = .6667
def test_07_wicket_cluster() -> None:
    r = last("WWW")
    assert (r.recent_wickets, r.wickets, r.pi, r.band) == (3, Fraction(1), 67, "High")


# 8. Wicket on ball 1 then singles: at ball 30 it is still in the window (W 1/3; CRR 5.8,
#    R .55, B 1 -> .25+.1925+.05 = .4925); at ball 31 it drops out (CRR 180/31,
#    R 17/31 -> .25+.1919 = .4419)
def test_08_wicket_leaves_the_30_ball_window() -> None:
    readings = play("W" + "1" * 30)
    assert (readings[29].recent_wickets, readings[29].pi) == (1, 49)
    assert (readings[30].recent_wickets, readings[30].rate, readings[30].pi) == (
        0,
        Fraction(17, 31),
        44,
    )


# 9. Chase target 7: six then single reaches it -> R 0, RRR 0; B 1/18 -> .0139
def test_09_chase_target_reached() -> None:
    r = last("61", target=7)
    assert (r.rate, r.required_rate, r.pi) == (Fraction(0), Fraction(0), 1)


# 10. Chase 151 off 120: single first ball. RRR 900/119, CRR 6, R 31/119 ->
#     .0139+.0912 = .1051
def test_10_chase_moderate_gap() -> None:
    r = last("1", target=151)
    assert r.rate == Fraction(31, 119)
    assert r.rate_gap == Fraction(186, 119)
    assert (r.pi, r.band) == (11, "Low")


# 11. Chase, last ball is a dot with runs still needed: no balls left -> R 1, no RRR
def test_11_chase_lost_on_last_ball() -> None:
    r = last("0", target=5, max_legal=1)
    assert (r.rate, r.required_rate, r.pi) == (Fraction(1), None, 41)


# 12. Chase won with a four off the last ball -> everything 0
def test_12_chase_won_off_last_ball() -> None:
    assert last("4", target=4, max_legal=1).pi == 0


# 13. Three wickets then 15 dots: D 1, B 1, R 1, W 1 -> 100, upper clamp
def test_13_everything_capped_is_100() -> None:
    r = last("WWW" + "0" * 15)
    assert (r.pi, r.band) == (100, "Extreme")


# 14. Retired hurt is not a fallen wicket: same as a plain dot (case 1)
def test_14_retired_hurt_is_not_a_wicket() -> None:
    r = last("R")
    assert (r.recent_wickets, r.wicket_fell, r.pi) == (0, False, 41)


# 15. Stumped off a wide, then a dot: the wicket marks the next legal reading. 1 run off
#     1 ball: CRR 6, R .5, W 1/3, D 1/6, B 1/18 -> .0417+.0139+.175+.05 = .2806
def test_15_wicket_off_a_wide_marks_the_next_reading() -> None:
    readings = play("s00")
    first, second = readings
    assert (first.wicket_fell, first.recent_wickets, first.pi, first.band_changed) == (
        True,
        1,
        28,
        True,
    )
    assert (second.wicket_fell, second.band_changed) == (False, second.band != first.band)


# --- IPL profile (ADR 0006): par 10.3, dot cap 3, drought cap 18 -> 12 ---------------


# 16. Three dots batting first. IPL: D 3/3, B 3/12, R 1 -> .25+.0625+.35 = .6625 -> 66 High.
#     Default: D .5, B 3/18 -> .125+.0417+.35 = .5167 -> 52 Building.
def test_ipl_three_dots() -> None:
    assert (play("000", config=IPL)[-1].pi, play("000", config=IPL)[-1].band) == (66, "High")
    assert last("000").pi == 52


# 17. 9 off the first over batting first (CRR 9): IPL R (10.3-9)/4 = .325, B 6/12 ->
#     .125+.1138 = .2388 -> 24. Default: CRR 9 above par 8 -> R 0, B 6/18 -> .0833 -> 8.
def test_ipl_par_makes_a_run_a_ball_plus_start_count() -> None:
    r = play("121212", config=IPL)[-1]
    assert (r.rate, r.pi) == (Fraction(13, 40), 24)
    assert last("121212").pi == 8


def test_band_changed_flags_each_new_band_once() -> None:
    readings = play("000000" + "4" + "0" * 12)
    bands = [r.band for r in readings]
    expected = [i == 0 or bands[i] != bands[i - 1] for i in range(len(bands))]
    assert [r.band_changed for r in readings] == expected
    assert len(set(bands)) >= 3


# --- properties ------------------------------------------------------------------------

DELIVERY = st.sampled_from("0123446WRwsnl")


@st.composite
def innings_codes(draw: st.DrawFn) -> str:
    codes = draw(st.lists(DELIVERY, min_size=1, max_size=100))
    out, wickets = [], 0
    for code in codes:  # at most 9 dismissals so the innings never ends early
        if code in "WsR":
            if wickets == 9:
                continue
            wickets += 1
        out.append(code)
    return "".join(out)


@settings(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(innings_codes(), st.one_of(st.none(), st.integers(1, 250)))
def test_pi_and_components_stay_in_range(codes: str, target: int | None) -> None:
    readings = play(codes, target)
    legal_codes = [c for c in codes if c not in "wsn"]
    assert len(readings) <= len(legal_codes)  # one per legal ball, none for extras
    assert [r.overs.legal_balls for r in readings] == list(range(1, len(readings) + 1))
    w = CONFIG.weights
    for r in readings:
        assert 0 <= r.pi <= 100
        for component in (r.dots, r.drought, r.rate, r.wickets):
            assert 0 <= component <= 1
        total = w.dots * r.dots + w.drought * r.drought + w.rate * r.rate + w.wickets * r.wickets
        assert abs(r.pi - 100 * total) <= Fraction(1, 2)
        band = CONFIG.bands.band_for(r.pi)
        assert r.band == band.name and band.low <= r.pi <= band.high
