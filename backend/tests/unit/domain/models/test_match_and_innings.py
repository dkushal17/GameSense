from datetime import UTC, datetime

import pytest

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.models.ball import WicketKind
from cricinsights.domain.models.innings import (
    BatterInnings,
    BowlerFigures,
    Dismissal,
    ExtrasTotals,
    InningsState,
    Partnership,
)
from cricinsights.domain.models.match import (
    LineupEntry,
    Match,
    MatchFormat,
    MatchStatus,
    Team,
    TeamSheet,
    Toss,
    TossDecision,
)
from cricinsights.domain.models.player import BattingHand, Player, PlayerRole
from cricinsights.domain.models.venue import Venue

START = datetime(2026, 5, 31, 14, 0, tzinfo=UTC)


def sheet(team_id: str, size: int = 11) -> TeamSheet:
    team = Team(team_id, f"Team {team_id}", team_id.upper())
    entries = tuple(
        LineupEntry(Player(f"{team_id}{i}", f"Player {team_id}{i}"), batting_order=i)
        for i in range(1, size + 1)
    )
    return TeamSheet(team, entries)


def make_match(**overrides: object) -> Match:
    fields: dict[str, object] = {
        "id": "m1",
        "format": MatchFormat.T20,
        "home": sheet("a"),
        "away": sheet("b"),
        "venue": Venue("v1", "Narendra Modi Stadium", "Ahmedabad"),
        "start_time": START,
        "status": MatchStatus.LIVE,
        "toss": Toss("b", TossDecision.FIELD),
    }
    fields.update(overrides)
    return Match(**fields)  # type: ignore[arg-type]


# --- Player / Venue / Team ---------------------------------------------------


def test_player_construction() -> None:
    p = Player("p1", "V Kohli", BattingHand.RIGHT, "right-arm medium", PlayerRole.BATTER)
    assert p.batting_hand is BattingHand.RIGHT


@pytest.mark.parametrize("args", [("", "Name"), ("p1", "  ")])
def test_player_requires_id_and_name(args: tuple[str, str]) -> None:
    with pytest.raises(InvalidModelError):
        Player(*args)


def test_venue_and_team_require_names() -> None:
    with pytest.raises(InvalidModelError):
        Venue("v1", "")
    with pytest.raises(InvalidModelError):
        Team("t1", "Team", " ")


# --- Lineups and matches ----------------------------------------------------


def test_batting_order_is_sorted() -> None:
    team = Team("a", "A", "A")
    p1, p2 = Player("p1", "One"), Player("p2", "Two")
    s = TeamSheet(team, (LineupEntry(p2, 2), LineupEntry(p1, 1)))
    assert s.batting_order() == (p1, p2)


def test_lineup_invariants() -> None:
    team = Team("a", "A", "A")
    p1, p2 = Player("p1", "One"), Player("p2", "Two")
    with pytest.raises(InvalidModelError):
        TeamSheet(team, (LineupEntry(p1, 1), LineupEntry(p1, 2)))
    with pytest.raises(InvalidModelError):
        TeamSheet(team, (LineupEntry(p1, 1), LineupEntry(p2, 1)))
    with pytest.raises(InvalidModelError):
        TeamSheet(team, (LineupEntry(p1, 1, is_captain=True), LineupEntry(p2, 2, is_captain=True)))
    with pytest.raises(InvalidModelError):
        LineupEntry(p1, 0)


def test_match_construction_and_lookups() -> None:
    match = make_match()
    assert match.team_ids == ("a", "b")
    assert match.sheet_for("b").team.id == "b"
    assert match.opponent_of("a").team.id == "b"
    assert match.opponent_of("b").team.id == "a"
    with pytest.raises(InvalidModelError):
        match.sheet_for("zzz")


@pytest.mark.parametrize(
    "overrides",
    [
        {"away": sheet("a")},
        {"toss": Toss("zzz", TossDecision.BAT)},
        {"start_time": datetime(2026, 5, 31, 14, 0)},  # noqa: DTZ001 - naive on purpose
    ],
)
def test_match_invariants(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidModelError):
        make_match(**overrides)


# --- Innings state -----------------------------------------------------------


def make_state(**overrides: object) -> InningsState:
    fields: dict[str, object] = {
        "innings_no": 2,
        "batting_team_id": "a",
        "bowling_team_id": "b",
        "max_legal_balls": 120,
    }
    fields.update(overrides)
    return InningsState(**fields)  # type: ignore[arg-type]


def test_new_innings_state() -> None:
    state = make_state()
    assert str(state.score) == "0/0"
    assert str(state.overs_bowled) == "0.0"
    assert str(state.current_run_rate) == "-"
    assert state.runs_needed is None
    assert state.required_run_rate is None
    assert state.current_partnership is None
    assert not state.is_complete


def test_chase_values() -> None:
    state = make_state(target=156, runs=100, legal_balls=90, wickets=3)
    assert state.runs_needed == 56
    assert state.balls_left == 30
    assert str(state.required_run_rate) == "11.20"
    assert str(state.current_run_rate) == "6.67"


@pytest.mark.parametrize(
    "overrides",
    [
        {"wickets": 10},
        {"legal_balls": 120},
        {"target": 150, "runs": 150},
    ],
)
def test_innings_completion(overrides: dict[str, object]) -> None:
    assert make_state(**overrides).is_complete


def test_lookups_and_stats() -> None:
    batter = BatterInnings(
        "a1", runs=50, balls=30, dismissal=Dismissal(WicketKind.CAUGHT, "b1", ("b2",))
    )
    hurt = BatterInnings("a2", dismissal=Dismissal(WicketKind.RETIRED_HURT))
    bowler = BowlerFigures("b1", legal_balls=24, runs=30)
    state = make_state(
        batters=(batter, hurt),
        bowlers=(bowler,),
        partnerships=(Partnership(1, "a1", "a2", is_unbroken=False),),
        extras=ExtrasTotals(byes=1, legbyes=2, wides=3, noballs=1, penalty=5),
    )
    assert state.batter("a1") is batter
    assert state.batter("zz") is None
    assert state.bowler("b1") is bowler
    assert state.bowler("zz") is None
    assert batter.is_out
    assert not hurt.is_out
    assert str(bowler.overs) == "4.0"
    assert str(bowler.economy) == "7.50"
    assert state.extras.total == 12
    assert state.current_partnership is None


@pytest.mark.parametrize(
    "overrides",
    [
        {"innings_no": 0},
        {"bowling_team_id": "a"},
        {"max_legal_balls": 0},
        {"target": 0},
        {"runs": -1},
        {"wickets": 11},
        {"batters": (BatterInnings("x"), BatterInnings("x"))},
        {"bowlers": (BowlerFigures("x"), BowlerFigures("x"))},
        {"striker_id": "x", "non_striker_id": "x"},
    ],
)
def test_innings_state_invariants(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidModelError):
        make_state(**overrides)
