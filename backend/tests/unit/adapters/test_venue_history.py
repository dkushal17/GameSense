"""PA.7: venue history and venue file adapters (A0, ADR 0012)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from cricinsights.adapters.feeds.replay.cricsheet_loader import person_id_for
from cricinsights.adapters.feeds.replay.venue_history import (
    VenueHistoryError,
    load_bowling_styles,
    load_venue_history,
    load_venue_info,
    parse_venue_match,
)
from cricinsights.domain.models.ball import WicketKind

DATA = Path(__file__).parents[3] / "data"


def delivery(bowler: str = "P", bat: int = 0, **extra: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "batter": "X",
        "bowler": bowler,
        "non_striker": "Y",
        "runs": {"batter": bat, "extras": 0, "total": bat},
    }
    d.update(extra)
    return d


def raw(
    innings: list[dict[str, Any]], outcome: dict[str, Any], venue: str = "Ground, City"
) -> dict[str, Any]:
    return {
        "info": {
            "dates": ["2015-04-21"],
            "season": "2015",
            "venue": venue,
            "overs": 20,
            "teams": ["A", "B"],
            "outcome": outcome,
            "registry": {
                "people": {"P": "aaaa0001", "S": "aaaa0002", "X": "aaaa0003", "Y": "aaaa0004"}
            },
        },
        "innings": innings,
    }


def test_parse_skips_super_overs_and_reads_a_tie() -> None:
    data = raw(
        [
            {"team": "A", "overs": [{"over": 0, "deliveries": [delivery(bat=4)]}]},
            {"team": "B", "overs": [{"over": 0, "deliveries": [delivery("S", bat=4)]}]},
            {
                "team": "B",
                "super_over": True,
                "overs": [{"over": 0, "deliveries": [delivery(bat=6)]}],
            },
        ],
        {"result": "tie", "eliminator": "B"},
    )
    m = parse_venue_match(data, "829741")
    assert len(m.innings) == 2
    assert m.tie and m.winner == "B" and not m.won_by_runs and not m.won_by_wickets
    assert m.innings[1].balls[0].bowler_id == person_id_for("aaaa0002")
    assert m.played_on == date(2015, 4, 21)


def test_parse_reads_extras_boundaries_and_wickets() -> None:
    balls = [
        delivery(bat=4),
        delivery(bat=4, runs={"batter": 4, "extras": 0, "total": 4, "non_boundary": True}),
        delivery(extras={"wides": 1}),
        delivery(extras={"legbyes": 2}),
        delivery(wickets=[{"kind": "caught", "player_out": "X"}]),
    ]
    data = raw(
        [{"team": "A", "overs": [{"over": 3, "deliveries": balls}]}],
        {"winner": "A", "by": {"runs": 5}},
    )
    b = parse_venue_match(data, "m").innings[0].balls
    assert [x.is_boundary for x in b] == [True, False, False, False, False]
    assert (b[2].wides, b[3].legbyes, b[4].wicket, b[0].over) == (1, 2, WicketKind.CAUGHT, 3)


def test_parse_marks_a_rain_cut_target_as_reduced() -> None:
    data = raw(
        [
            {"team": "A", "overs": []},
            {"team": "B", "target": {"overs": 15, "runs": 171}, "overs": []},
        ],
        {"winner": "B", "by": {"wickets": 5}, "method": "D/L"},
    )
    m = parse_venue_match(data, "m")
    assert m.reduced and m.method == "D/L" and m.won_by_wickets
    assert not m.counts_for_scores


def test_parse_rejects_an_unregistered_bowler() -> None:
    data = raw(
        [{"team": "A", "overs": [{"over": 0, "deliveries": [delivery("Nobody")]}]}],
        {"winner": "A", "by": {"runs": 1}},
    )
    with pytest.raises(VenueHistoryError):
        parse_venue_match(data, "m")


def test_load_keeps_only_the_named_ground_and_skips_other_json(tmp_path: Path) -> None:
    (tmp_path / "1.json").write_text(
        json.dumps(raw([], {"winner": "A", "by": {"runs": 1}})), encoding="utf-8"
    )
    (tmp_path / "2.json").write_text(
        json.dumps(raw([], {"winner": "A", "by": {"runs": 1}}, venue="Elsewhere")), encoding="utf-8"
    )
    (tmp_path / "manifest.json").write_text(json.dumps([1, 2]), encoding="utf-8")
    assert [m.match_id for m in load_venue_history(tmp_path, {"Ground, City"})] == ["1"]
    assert load_venue_history(tmp_path / "missing", {"Ground, City"}) == ()


def test_bowling_styles_by_player_id(tmp_path: Path) -> None:
    path = tmp_path / "styles.yaml"
    path.write_text(
        'bowlers:\n  "00001234": {name: A, bowls: Legbreak}\n  "aaaa0002": {name: B}\n',
        encoding="utf-8",
    )
    assert load_bowling_styles(path) == {person_id_for("00001234"): "Legbreak"}
    assert load_bowling_styles(tmp_path / "missing.yaml") == {}


def test_the_real_styles_file_has_every_bowler_at_the_ground() -> None:
    styles = load_bowling_styles(DATA / "players" / "bowling_styles.yaml")
    matches = load_venue_history(
        DATA / "history" / "narendra-modi-stadium",
        {"Narendra Modi Stadium, Ahmedabad", "Sardar Patel Stadium, Motera, Ahmedabad"},
    )
    bowlers = {b.bowler_id for m in matches for i in m.innings for b in i.balls}
    assert len(matches) == 52
    assert bowlers <= set(styles)


def test_venue_file(tmp_path: Path) -> None:
    info = load_venue_info(DATA / "venues" / "1535465.yaml")
    assert info is not None
    assert info.name == "Narendra Modi Stadium" and info.photo is not None
    assert info.history_folder == "narendra-modi-stadium" and len(info.history_names) == 2
    assert load_venue_info(tmp_path / "none.yaml") is None
    (tmp_path / "bad.yaml").write_text("name: X\n", encoding="utf-8")
    with pytest.raises(VenueHistoryError):
        load_venue_info(tmp_path / "bad.yaml")
