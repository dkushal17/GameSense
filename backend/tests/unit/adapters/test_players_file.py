"""PT.43: optional player profiles (ADR 0010)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from cricinsights.adapters.feeds.replay.commentary_file import load_commentary
from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file
from cricinsights.adapters.feeds.replay.players_file import (
    PlayersFormatError,
    apply_profiles,
    load_player_profiles,
    role_of,
)
from cricinsights.adapters.parsing.commentary_parser import CommentaryParser, load_phrase_map
from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.config import REPO_ROOT, Settings, load_field_zones
from cricinsights.domain.models.match import LineupEntry
from cricinsights.domain.models.player import BattingHand, PlayerRole

MATCH = load_match_file(Settings().match_file)
SHIPPED = REPO_ROOT / "backend" / "data" / "players" / f"{Settings().match_file.stem}.yaml"


def entry(record: MatchRecord, name: str) -> LineupEntry:
    sheets = (record.match.home, record.match.away)
    return next(e for s in sheets for e in s.players if e.player.name == name)


def test_profiles_enrich_players() -> None:
    record = apply_profiles(
        MATCH.record,
        {
            "players": {
                "V Kohli": {
                    "full_name": "Virat Kohli",
                    "role": "Top-order batter",
                    "bats": "right",
                    "bowls": "Right-arm medium",
                },
                "JM Sharma": {"role": "Wicketkeeper batter", "bats": "right", "keeper": True},
                "RM Patidar": {"captain": True},
            }
        },
    )
    kohli = entry(record, "V Kohli").player
    assert (kohli.full_name, kohli.role, kohli.role_detail) == (
        "Virat Kohli",
        PlayerRole.BATTER,
        "Top-order batter",
    )
    assert (kohli.batting_hand, kohli.bowling_style) == (BattingHand.RIGHT, "Right-arm medium")
    jitesh = entry(record, "JM Sharma")
    assert jitesh.is_keeper and jitesh.player.role is PlayerRole.WICKETKEEPER
    assert jitesh.player.bowling_style is None
    assert entry(record, "RM Patidar").is_captain
    untouched = entry(record, "Shubman Gill")
    assert untouched == entry(MATCH.record, "Shubman Gill")


@pytest.mark.parametrize(
    ("text", "role"),
    [
        ("Top-order batter", PlayerRole.BATTER),
        ("Wicketkeeper batter", PlayerRole.WICKETKEEPER),
        ("Bowling allrounder", PlayerRole.ALL_ROUNDER),
        ("Bowler", PlayerRole.BOWLER),
    ],
)
def test_roles(text: str, role: PlayerRole) -> None:
    assert role_of(text) is role


@pytest.mark.parametrize(
    ("players", "error"),
    [
        ({"Nobody": {"bats": "left"}}, "no player named Nobody"),
        ({"V Kohli": {"bats": "both"}}, "bats must be left or right"),
        ({"V Kohli": {"role": "Coach"}}, "unknown role 'Coach'"),
        ({"V Kohli": {"height": 175}}, "unknown fields"),
    ],
)
def test_bad_profiles_fail_fast(players: dict[str, object], error: str) -> None:
    with pytest.raises(PlayersFormatError, match=error):
        apply_profiles(MATCH.record, {"players": players})


def test_hand_must_agree_with_the_commentary_file(tmp_path: Path) -> None:
    zones = load_field_zones(REPO_ROOT / "config")
    parser = CommentaryParser(load_phrase_map(REPO_ROOT / "config", zones), zones)
    commentary = tmp_path / "c.txt"
    commentary.write_text("left_handed: V Kohli\n", encoding="utf-8")
    record, _ = load_commentary(commentary, MATCH.record, MATCH.events, parser)
    profiles = tmp_path / "p.yaml"
    profiles.write_text(yaml.safe_dump({"players": {"V Kohli": {"bats": "right"}}}), "utf-8")
    with pytest.raises(PlayersFormatError, match=r"p\.yaml: V Kohli: bats right here but left"):
        load_player_profiles(profiles, record)


def test_missing_file_changes_nothing(tmp_path: Path) -> None:
    assert load_player_profiles(tmp_path / "none.yaml", MATCH.record) is MATCH.record


def test_the_shipped_profiles_fit_the_match_and_the_commentary() -> None:
    """backend/data/players/<match>.yaml is what the app reads: all 24 players, and the
    same batting hands as the shipped commentary file."""
    zones = load_field_zones(REPO_ROOT / "config")
    parser = CommentaryParser(load_phrase_map(REPO_ROOT / "config", zones), zones)
    commentary = REPO_ROOT / "backend" / "data" / "commentary" / f"{Settings().match_file.stem}.txt"
    record, _ = load_commentary(commentary, MATCH.record, MATCH.events, parser)
    record = load_player_profiles(SHIPPED, record)
    sheets = (record.match.home, record.match.away)
    players = [e for s in sheets for e in s.players]
    assert len(players) == 24
    assert all(e.player.role is not None and e.player.batting_hand for e in players)
    left = {e.player.name for e in players if e.player.batting_hand is BattingHand.LEFT}
    assert {"N Sindhu", "JR Hazlewood", "K Rabada", "B Sai Sudharsan"} <= left
    assert len(left) == 10
    assert sum(e.is_captain for e in players) == 2
    assert {e.player.name for e in players if e.is_keeper} == {"JM Sharma", "JC Buttler"}
