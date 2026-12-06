"""PT.33: /fieldview with a commentary file (ADR 0009)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from cricinsights.bootstrap import build_container
from cricinsights.config import Settings
from cricinsights.entrypoints.api.main import create_app

COMMENTARY = """left_handed: B Sai Sudharsan
[innings 1]
0.1 | x | defended back to the bowler
0.3 | x | FOUR, driven through extra cover
0.4 | x | FOUR, cut hard past point
0.5 | wide | down the leg side, past fine leg
1.1 | x | no run, pushed to mid-on
1.3 | x | FOUR, flicked to fine leg
"""


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings()
    (tmp_path / f"{settings.match_file.stem}.txt").write_text(COMMENTARY, encoding="utf-8")
    with TestClient(create_app(build_container(Settings(commentary_dir=tmp_path)))) as c:
        yield c


def view(client: TestClient, match_id: str, **params: Any) -> dict[str, Any]:
    response = client.get(f"/api/v1/matches/{match_id}/fieldview", params=params)
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


@pytest.fixture
def match_id(client: TestClient) -> str:
    mid = str(client.get("/api/v1/matches").json()[0]["id"])
    client.post(f"/api/v1/matches/{mid}/replay", json={"action": "finish"})
    return mid


def test_placed_shots_and_zone_totals(client: TestClient, match_id: str) -> None:
    body = view(client, match_id, innings=1)
    assert body["has_placement"] and body["innings"] == [1, 2] and body["innings_no"] == 1
    placed = {b["label"]: b for b in body["balls"] if b["placed"]}
    assert set(placed) == {"0.1", "0.3", "0.4", "1.1", "1.3"}  # the wide is not a shot
    four = placed["0.3"]
    assert (four["outcome"], four["zone_name"], four["approximate"], four["distance"]) == (
        "four",
        "Extra cover",
        True,
        1.0,
    )
    assert four["left_handed"]  # Sai Sudharsan: his extra cover is drawn on the leg side
    zones = {z["id"]: z for z in body["zones"]}
    assert zones[four["ground_zone"]]["name_left"] == "Extra cover"
    assert 270 < four["angle"] < 360
    assert placed["0.1"]["distance"] < body["inner_ring"]

    assert body["total_balls"] == len(body["balls"])
    assert body["placed_balls"] == len(placed)
    totals = body["zone_totals"]
    assert sum(t["runs"] for t in totals) == sum(b["runs"] for b in placed.values())
    assert sum(t["balls"] for t in totals) == len(placed)
    assert round(sum(t["runs_pct"] for t in totals), 6) == 100.0
    assert body["unplaced_runs"] == sum(b["runs"] for b in body["balls"] if not b["placed"])
    assert all(b["seq"] != 5 for b in body["balls"])  # wides are not faced


def test_each_filter(client: TestClient, match_id: str) -> None:
    whole = view(client, match_id, innings=1)
    batter = whole["batters"][0]
    assert {
        b["batter_id"] for b in view(client, match_id, innings=1, batter=batter["id"])["balls"]
    } == {batter["id"]}
    bowler = whole["bowlers"][0]["id"]
    assert {b["bowler_id"] for b in view(client, match_id, innings=1, bowler=bowler)["balls"]} == {
        bowler
    }
    powerplay = view(client, match_id, innings=1, phase="powerplay")["balls"]
    assert powerplay and max(b["over_no"] for b in powerplay) == 5
    death = view(client, match_id, innings=1, phase="death")["balls"]
    assert min(b["over_no"] for b in death) == 15
    overs = view(client, match_id, innings=1, from_over=2, to_over=3)["balls"]
    assert {b["over_no"] for b in overs} == {1, 2}
    for outcome, kinds in [
        ("boundaries", {"four", "six"}),
        ("fours", {"four"}),
        ("sixes", {"six"}),
        ("wickets", {"wicket"}),
        ("dots", {"dot"}),
        ("runs", {"runs"}),
    ]:
        got = {b["outcome"] for b in view(client, match_id, innings=1, outcome=outcome)["balls"]}
        assert got == kinds, outcome
    assert view(client, match_id)["innings_no"] == 2  # latest innings by default


@pytest.mark.parametrize(
    ("params", "status"),
    [({"phase": "middle overs"}, 422), ({"outcome": "maidens"}, 422), ({"innings": 3}, 404)],
)
def test_bad_filters(
    client: TestClient, match_id: str, params: dict[str, Any], status: int
) -> None:
    assert client.get(f"/api/v1/matches/{match_id}/fieldview", params=params).status_code == status


def test_feed_shows_the_real_commentary(client: TestClient, match_id: str) -> None:
    balls = client.get(f"/api/v1/matches/{match_id}/balls").json()["balls"]
    assert balls[2]["text"] == "FOUR, driven through extra cover"
    assert [b["label"] for b in balls if b["placed"]] == ["0.1", "0.3", "0.4", "1.1", "1.3"]


def test_follows_the_live_replay(client: TestClient) -> None:
    mid = str(client.get("/api/v1/matches").json()[0]["id"])
    before = view(client, mid)
    assert before["innings_no"] is None and before["has_placement"]  # known before ball one
    for _ in range(3):
        client.post(f"/api/v1/matches/{mid}/replay", json={"action": "step"})
    body = view(client, mid)
    assert body["last_seq"] == 3
    assert [b["label"] for b in body["balls"] if b["placed"]] == ["0.1", "0.3"]


def test_without_commentary_nothing_is_placed(tmp_path: Path) -> None:
    with TestClient(create_app(build_container(Settings(commentary_dir=tmp_path)))) as c:
        mid = str(c.get("/api/v1/matches").json()[0]["id"])
        c.post(f"/api/v1/matches/{mid}/replay", json={"action": "finish"})
        body = view(c, mid)
    assert not body["has_placement"] and body["placed_balls"] == 0 and body["total_balls"] > 0


def test_boundary_dimensions_on_fieldview() -> None:
    commentary_dir = Path(__file__).parents[2] / "data" / "commentary"
    with TestClient(create_app(build_container(Settings(commentary_dir=commentary_dir)))) as c:
        mid = str(c.get("/api/v1/matches").json()[0]["id"])
        c.post(f"/api/v1/matches/{mid}/replay", json={"action": "finish"})
        body = view(c, mid, innings=1)

    boundary = body["boundary"]
    assert boundary is not None
    assert boundary["straight_m"] == 75
    assert boundary["behind_m"] == 68
    assert boundary["off_square_m"] == 71
    assert boundary["leg_square_m"] == 71
    assert boundary["inner_ring_m"] == 27.4
    assert boundary["pitch_length_m"] == 20.12
    assert boundary["illustrative"] is True
