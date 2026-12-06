"""Cricsheet JSON -> canonical BallEvent contract (PT.2)."""

import json
from pathlib import Path
from typing import Any

import pytest

from cricinsights.adapters.feeds.replay.cricsheet_loader import (
    CricsheetFormatError,
    load_match_file,
    parse_match,
)
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.scoring.state_reducer import apply

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "cricsheet"
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
T20_BALLS = 120


@pytest.mark.parametrize("entry", MANIFEST["matches"], ids=lambda e: e["file"])
def test_replayed_events_reproduce_official_totals(entry: dict[str, Any]) -> None:
    loaded = load_match_file(FIXTURES / entry["file"])
    record = loaded.record
    for plan, expected in zip(record.innings, entry["innings"], strict=True):
        state = InningsState(
            innings_no=plan.innings_no,
            batting_team_id=plan.batting_team_id,
            bowling_team_id=plan.bowling_team_id,
            max_legal_balls=T20_BALLS,
            target=plan.target,
        )
        for event in loaded.events:
            if event.innings_no == plan.innings_no:
                state = apply(state, event.to_domain())
        assert (state.runs, state.wickets, str(state.overs_bowled), state.extras.total) == (
            expected["runs"],
            expected["wickets"],
            expected["overs"],
            expected["extras"],
        )


def test_match_metadata() -> None:
    record = load_match_file(FIXTURES / "1535465.json").record
    match = record.match
    assert (match.home.team.name, match.home.team.short_name) == ("Gujarat Titans", "GT")
    assert match.away.team.short_name == "RCB"
    assert match.venue.city == "Ahmedabad"
    assert match.series_name == "Indian Premier League, Final"
    assert match.umpires == ("KN Ananthapadmanabhan", "Nitin Menon")
    assert match.toss is not None and match.toss.winner_team_id == match.away.team.id
    assert record.result == "Royal Challengers Bengaluru won by 5 wickets"
    assert not record.start_time_known
    assert len(match.home.players) == 12  # includes the impact-player substitute
    names = record.names
    subs = [
        (names[s.player_in_id], names[s.player_out_id], s.innings_no, s.over_no)
        for s in record.impact_subs
    ]
    assert subs == [("VR Iyer", "JA Duffy", 1, 14), ("M Prasidh Krishna", "R Tewatia", 2, 0)]
    assert [s.team_id for s in record.impact_subs] == [match.away.team.id, match.home.team.id]
    assert record.impact_subs[1].seq == 1 + max(
        e.seq for e in load_match_file(FIXTURES / "1535465.json").events if e.innings_no == 1
    )
    assert "V Kohli" in record.names.values()
    first, second = record.innings
    assert (first.batting_team_id, first.target) == (match.home.team.id, None)
    assert (second.batting_team_id, second.target) == (match.away.team.id, 156)


def test_events_are_ordered_and_deterministic() -> None:
    a = load_match_file(FIXTURES / "1535465.json").events
    b = load_match_file(FIXTURES / "1535465.json").events
    assert a == b
    assert [e.seq for e in a] == list(range(1, len(a) + 1))
    assert len({e.event_id for e in a}) == len(a)
    assert all(e.provider == "cricsheet" and e.version == 1 for e in a)


def test_wides_and_wickets_are_mapped() -> None:
    events = load_match_file(FIXTURES / "1535465.json").events
    wides = [e for e in events if e.extras_type == "wide"]
    wickets = [e for e in events if e.wicket is not None]
    assert wides and all(not e.legal_ball for e in wides)
    assert len(wickets) == 13  # 8 + 5
    caught = next(e for e in wickets if e.wicket is not None and e.wicket.kind == "caught")
    assert caught.wicket is not None and caught.wicket.fielder_ids


def _minimal(**info_overrides: Any) -> dict[str, Any]:
    info: dict[str, Any] = {
        "match_type": "T20",
        "teams": ["Alpha", "Beta Gamma"],
        "players": {"Alpha": ["A1", "A2", "A3"], "Beta Gamma": ["B1", "B2"]},
        "dates": ["2026-01-01"],
        "outcome": {"result": "no result"},
    }
    info.update(info_overrides)
    delivery = {
        "batter": "A1",
        "non_striker": "A2",
        "bowler": "B1",
        "runs": {"batter": 1, "extras": 0, "total": 1},
    }
    return {
        "info": info,
        "innings": [{"team": "Alpha", "overs": [{"over": 0, "deliveries": [delivery]}]}],
    }


def test_minimal_match_without_registry_or_toss() -> None:
    loaded = parse_match(_minimal(), match_key="x")
    assert loaded.record.match.home.team.short_name == "ALP"
    assert loaded.record.match.away.team.short_name == "BG"
    assert loaded.record.result == "No result"
    assert loaded.record.match.toss is None
    assert len(loaded.events) == 1


@pytest.mark.parametrize(
    ("outcome", "text"),
    [
        ({"winner": "Alpha", "by": {"runs": 1}}, "Alpha won by 1 run"),
        ({"winner": "Alpha", "by": {"wickets": 1}}, "Alpha won by 1 wicket"),
        ({"winner": "Alpha"}, "Alpha won"),
        ({"result": "tie"}, "Match tied"),
        ({}, None),
    ],
)
def test_result_text(outcome: dict[str, Any], text: str | None) -> None:
    assert parse_match(_minimal(outcome=outcome), match_key="x").record.result == text


def test_rejects_non_t20() -> None:
    with pytest.raises(CricsheetFormatError):
        parse_match(_minimal(match_type="ODI"), match_key="x")
