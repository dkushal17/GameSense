"""PA.7: a ground's history before a match (A0, ADR 0012)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.models.ball import WicketKind
from cricinsights.domain.venue.history import (
    BowlerType,
    StyleRules,
    VenueBall,
    VenueInnings,
    VenueMatch,
    type_lines,
    venue_profile,
)

RULES = StyleRules(("fast", "medium"), ("spin", "break", "orthodox", "googly", "slow"), 120)
STYLES = {"pacer": "Right-arm fast-medium", "spinner": "Slow left-arm orthodox"}


def innings(
    team: str, runs: int, wickets: int = 0, bowler: str = "pacer", pp_runs: int | None = None
) -> VenueInnings:
    """``runs`` as singles, with ``pp_runs`` of them in the first 6 overs (36 balls)."""
    pp = runs if pp_runs is None else pp_runs
    balls = [VenueBall(over=i // 6, bowler_id=bowler, runs_bat=1) for i in range(pp)]
    balls += [VenueBall(over=6 + i // 6, bowler_id=bowler, runs_bat=1) for i in range(runs - pp)]
    balls += [
        VenueBall(over=19, bowler_id=bowler, wicket=WicketKind.BOWLED) for _ in range(wickets)
    ]
    return VenueInnings(team, tuple(balls))


def match(
    on: str,
    first: int,
    second: int,
    *,
    chased: bool,
    second_wickets: int = 3,
    **extra: object,
) -> VenueMatch:
    winner = "B" if chased else "A"
    defaults: dict[str, object] = {"won_by_runs": not chased, "won_by_wickets": chased}
    defaults.update(extra)
    return VenueMatch(
        match_id=on,
        played_on=date.fromisoformat(on),
        season=on[:4],
        venue_name="Ground",
        teams=("A", "B"),
        innings=(innings("A", first), innings("B", second, second_wickets)),
        winner=winner,
        **defaults,  # type: ignore[arg-type]
    )


def test_style_rules_classify_pace_first_and_unknown() -> None:
    assert RULES.type_of("Right-arm medium-fast") is BowlerType.PACE
    assert RULES.type_of("Legbreak googly") is BowlerType.SPIN
    assert RULES.type_of("Right-arm offbreak") is BowlerType.SPIN
    assert RULES.type_of("Slow left-arm orthodox") is BowlerType.SPIN
    assert RULES.type_of(None) is BowlerType.UNKNOWN
    assert RULES.type_of("Left-arm wrist-spin") is BowlerType.SPIN
    assert RULES.type_of("Underarm") is BowlerType.UNKNOWN


@pytest.mark.parametrize("bad", [((), ("spin",), 1), (("fast",), (), 1), (("fast",), ("spin",), 0)])
def test_style_rules_reject_bad_values(bad: tuple[tuple[str, ...], tuple[str, ...], int]) -> None:
    with pytest.raises(InvalidModelError):
        StyleRules(*bad)


def test_only_matches_before_the_cut_off_count() -> None:
    past = match("2024-04-01", 180, 170, chased=False)
    same_day = match("2026-05-31", 250, 251, chased=True)
    later = match("2026-06-02", 100, 101, chased=True)
    p = venue_profile([later, past, same_day], date(2026, 5, 31), STYLES, RULES)
    assert p.matches == 1
    assert p.first_innings_avg == Decimal("180.0")
    assert p.highest_chase is None
    assert (p.first_season, p.last_season) == ("2024", "2024")


def test_scores_results_and_highest_chase() -> None:
    ms = [
        match("2021-04-01", 180, 170, chased=False),
        match("2022-04-01", 160, 161, chased=True, second_wickets=4),
        match("2023-04-01", 200, 201, chased=True, second_wickets=6),
        match("2023-05-01", 200, 201, chased=True, second_wickets=2),  # same runs, fewer wickets
    ]
    p = venue_profile(ms, date(2026, 5, 31), STYLES, RULES)
    assert p.matches == p.score_matches == 4
    assert p.first_innings_avg == Decimal("185.0")
    assert p.second_innings_avg == Decimal("183.3")  # (170+161+201+201)/4 = 183.25
    assert (p.batting_first_wins, p.chasing_wins, p.batting_first_pct) == (1, 3, 25)
    assert p.highest_chase is not None
    assert (p.highest_chase.runs, p.highest_chase.wickets, p.highest_chase.match_id) == (
        201,
        2,
        "2023-05-01",
    )
    assert (p.highest_chase.team, p.highest_chase.opponent) == ("B", "A")


def test_rain_ties_and_no_results_stay_out_of_averages() -> None:
    normal = match("2021-04-01", 180, 170, chased=False)
    rain = match("2022-04-01", 120, 121, chased=True, method="D/L", reduced=True)
    tie = match("2023-04-01", 170, 170, chased=False, won_by_runs=False, tie=True)
    no_result = VenueMatch(
        "2024-04-01", date(2024, 4, 1), "2024", "Ground", ("A", "B"), (innings("A", 50),), None
    )
    p = venue_profile([normal, rain, tie, no_result], date(2026, 5, 31), STYLES, RULES)
    assert p.matches == 4
    assert (p.no_result, p.ties, p.rain_affected) == (1, 1, 1)
    assert p.score_matches == 2  # normal + tie (full length, decided by super over)
    assert p.first_innings_avg == Decimal("175.0")
    # The rain-cut chase is a win for the chasing side but never the "highest chase".
    assert (p.batting_first_wins, p.chasing_wins) == (1, 1)
    assert p.highest_chase is None


def test_powerplay_average_counts_overs_one_to_six_per_innings() -> None:
    m = VenueMatch(
        "m",
        date(2025, 4, 1),
        "2025",
        "Ground",
        ("A", "B"),
        (innings("A", 150, pp_runs=36), innings("B", 120, wickets=1, pp_runs=30)),
        "A",
        won_by_runs=True,
    )
    p = venue_profile([m], date(2026, 5, 31), STYLES, RULES)
    assert p.powerplay_avg == Decimal("33.0")
    assert p.powerplay_wickets_avg == Decimal("0.0")  # the wicket fell in over 20


def test_empty_history() -> None:
    p = venue_profile([], date(2026, 5, 31), STYLES, RULES)
    assert p.matches == 0
    assert p.first_innings_avg is None and p.powerplay_avg is None and p.batting_first_pct is None
    assert all(t.legal_balls == 0 and t.economy is None for t in p.by_type)


def test_type_lines_split_pace_spin_unknown() -> None:
    balls = (
        VenueBall(0, "pacer", runs_bat=4, is_boundary=True),
        VenueBall(0, "pacer", wides=1),  # not legal, conceded
        VenueBall(0, "pacer", legbyes=1),  # legal, a dot for the bowler
        VenueBall(0, "pacer", wicket=WicketKind.RUN_OUT),  # not the bowler's wicket
        VenueBall(1, "spinner", runs_bat=4),  # an all-run four: not a boundary
        VenueBall(1, "spinner", wicket=WicketKind.CAUGHT),
        VenueBall(2, "nobody", runs_bat=6, is_boundary=True),
    )
    m = VenueMatch(
        "m",
        date(2025, 4, 1),
        "2025",
        "G",
        ("A", "B"),
        (VenueInnings("A", balls),),
        "A",
        won_by_runs=True,
    )
    pace, spin, unknown = type_lines([m], lambda b: RULES.type_of(STYLES.get(b)))
    assert (
        pace.type,
        pace.legal_balls,
        pace.conceded,
        pace.wickets,
        pace.dots,
        pace.boundaries,
    ) == (
        BowlerType.PACE,
        3,
        5,
        0,
        2,
        1,
    )
    assert pace.economy == Decimal("10.00") and pace.strike_rate is None
    assert (spin.legal_balls, spin.conceded, spin.wickets, spin.dots, spin.boundaries) == (
        2,
        4,
        1,
        1,
        0,
    )
    assert spin.strike_rate == Decimal("2.0")
    assert (unknown.legal_balls, unknown.boundaries, unknown.bowlers) == (1, 1, 1)


def test_conditions_config_loads_and_fails_fast(tmp_path: object) -> None:
    from pathlib import Path

    from cricinsights.config import load_conditions_config
    from cricinsights.domain.errors import InvalidConfigError

    rules = load_conditions_config(Path(__file__).parents[5] / "config")
    assert rules.type_of("Right-arm fast") is BowlerType.PACE and rules.min_balls_for_rates == 120
    bad = Path(str(tmp_path)) / "conditions.yaml"
    bad.write_text("pace_words: []\nspin_words: [spin]\nmin_balls_for_rates: 1\n", encoding="utf-8")
    with pytest.raises(InvalidConfigError):
        load_conditions_config(bad.parent)
