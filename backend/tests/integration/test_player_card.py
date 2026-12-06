"""PT.40: GET /api/v1/players/{id} (B10, ADR 0010)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file
from cricinsights.adapters.feeds.replay.history import load_earlier_matches
from cricinsights.bootstrap import Container, build_container
from cricinsights.config import Settings, load_player_card_config
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.entrypoints.api.main import create_app

FIXTURES = Path(__file__).parents[1] / "fixtures" / "cricsheet"


@pytest.fixture
def setup() -> Iterator[tuple[TestClient, Container, str]]:
    c = build_container()
    with TestClient(create_app(c)) as client:
        yield client, c, client.get("/api/v1/matches").json()[0]["id"]


def player_id(c: Container, name: str) -> str:
    sheets = (c.record.match.home, c.record.match.away)
    return next(e.player.id for s in sheets for e in s.players if e.player.name == name)


def card(client: TestClient, pid: str, match_id: str) -> dict[str, Any]:
    response = client.get(f"/api/v1/players/{pid}", params={"match_id": match_id})
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


def raw_earlier(name: str) -> tuple[int, int, int, int]:
    """Straight from the JSON: (matches, runs off the bat, wickets, earlier IPL 2026 files)."""
    matches = runs = wickets = files = 0
    for path in FIXTURES.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        info = data.get("info")
        if not info or info["dates"][0] >= "2026-05-31":
            continue
        files += 1
        matches += any(name in players for players in info["players"].values())
        for inn in data["innings"]:
            for over in inn["overs"]:
                for d in over["deliveries"]:
                    runs += d["runs"]["batter"] if d["batter"] == name else 0
                    kinds = {w["kind"] for w in d.get("wickets", [])} - {
                        "run out",
                        "retired hurt",
                        "retired out",
                        "obstructing the field",
                    }
                    wickets += len(kinds) if d["bowler"] == name else 0
    return matches, runs, wickets, files


def test_batter_card_matches_the_data(setup: tuple[TestClient, Container, str]) -> None:
    client, c, match_id = setup
    pid = player_id(c, "V Kohli")
    before = card(client, pid, match_id)
    assert (before["batting"], before["bowling"]) == ([], [])  # nothing bowled yet
    assert before["team"]["short_name"] == "RCB"
    assert before["role"] is None and before["bowling_style"] is None

    client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "finish"})
    data = card(client, pid, match_id)
    (bat,) = data["batting"]
    row = next(
        r
        for i in client.get(f"/api/v1/matches/{match_id}/scorecard").json()["innings"]
        for r in i["batting"]
        if r["id"] == pid
    )
    assert (bat["runs"], bat["balls"], bat["dismissal"]) == (row["runs"], row["balls"], "not out")
    assert (bat["runs"], bat["balls"], bat["strike_rate"]) == (75, 42, "178.57")

    matches, runs, _, files = raw_earlier("V Kohli")
    hist = data["before"]
    assert (hist["label"], hist["matches_in_data"]) == ("Indian Premier League 2026", files)
    assert (hist["matches"], hist["batting"]["runs"]) == (matches, runs)
    assert hist["batting"]["highest"] == "105*" and hist["batting"]["hundreds"] == 1
    assert hist["bowling"] is None


def test_bowler_card_follows_the_replay(setup: tuple[TestClient, Container, str]) -> None:
    client, c, match_id = setup
    pid = player_id(c, "JA Duffy")  # opened the bowling
    for _ in range(9):  # the first over: 6 legal balls and 3 wides
        client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "step"})
    (over,) = card(client, pid, match_id)["bowling"]
    assert (over["innings_no"], over["overs"], over["wickets"]) == (1, "1.0", 0)
    assert over["runs"] == 13

    _, _, wickets, _ = raw_earlier("JA Duffy")
    hist = card(client, pid, match_id)["before"]
    assert hist["bowling"]["wickets"] == wickets
    assert hist["bowling"]["best"] is not None


def test_feed_balls_carry_player_ids(setup: tuple[TestClient, Container, str]) -> None:
    client, c, match_id = setup
    client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "step"})
    (ball,) = client.get(f"/api/v1/matches/{match_id}/balls").json()["balls"]
    assert (ball["bowler"], ball["batter"]) == ("JA Duffy", "B Sai Sudharsan")
    assert ball["bowler_id"] == player_id(c, "JA Duffy")
    assert ball["batter_id"] == player_id(c, "B Sai Sudharsan")
    assert card(client, ball["batter_id"], match_id)["name"] == "B Sai Sudharsan"


def test_unknown_player_or_match(setup: tuple[TestClient, Container, str]) -> None:
    client, c, match_id = setup
    assert client.get("/api/v1/players/nobody", params={"match_id": match_id}).status_code == 404
    pid = player_id(c, "V Kohli")
    assert client.get(f"/api/v1/players/{pid}", params={"match_id": "x"}).status_code == 404
    assert client.get(f"/api/v1/players/{pid}").status_code == 422


def test_earlier_matches_are_same_competition_and_before(tmp_path: Path) -> None:
    current = FIXTURES / "1535465.json"
    earlier = load_earlier_matches(FIXTURES, current)
    assert earlier.label == "Indian Premier League 2026"
    assert len(earlier.matches) == 19
    final = load_match_file(current).record.match.start_time
    assert all(r.match.start_time < final for r, _ in earlier.matches)

    # A match of another season, a non-match JSON, and the current file are skipped.
    other = json.loads((FIXTURES / "1529298.json").read_text(encoding="utf-8"))
    other["info"]["season"] = "2025"
    (tmp_path / "other.json").write_text(json.dumps(other), encoding="utf-8")
    (tmp_path / "notes.json").write_text("[1, 2]", encoding="utf-8")
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    assert load_earlier_matches(tmp_path, current).matches == ()
    assert load_earlier_matches(tmp_path / "missing", current).matches == ()


def test_profile_file_fills_role_style_and_name(tmp_path: Path) -> None:
    profile = {
        "full_name": "Virat Kohli",
        "role": "Top-order batter",
        "bats": "right",
        "bowls": "Right-arm medium",
    }
    (tmp_path / "1535465.yaml").write_text(
        yaml.safe_dump({"players": {"V Kohli": profile}}), encoding="utf-8"
    )
    c = build_container(Settings(players_dir=tmp_path))
    with TestClient(create_app(c)) as client:
        match_id = client.get("/api/v1/matches").json()[0]["id"]
        data = card(client, player_id(c, "V Kohli"), match_id)
    assert (data["full_name"], data["role"], data["bowling_style"], data["batting_hand"]) == (
        "Virat Kohli",
        "Top-order batter",
        "Right-arm medium",
        "right",
    )


def test_no_earlier_matches_gives_empty_history(tmp_path: Path) -> None:
    c = build_container(Settings(history_dir=tmp_path))
    with TestClient(create_app(c)) as client:
        match_id = client.get("/api/v1/matches").json()[0]["id"]
        hist = card(client, player_id(c, "V Kohli"), match_id)["before"]
    assert (hist["matches"], hist["matches_in_data"], hist["batting"], hist["bowling"]) == (
        0,
        0,
        None,
        None,
    )


def test_player_card_config_fails_fast(tmp_path: Path) -> None:
    (tmp_path / "player_card.yaml").write_text(
        "version: x\nmilestones: { fifty: 100, hundred: 50 }\n", encoding="utf-8"
    )
    with pytest.raises(InvalidConfigError, match="player_card"):
        load_player_card_config(tmp_path)
