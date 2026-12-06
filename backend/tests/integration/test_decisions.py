"""PA.21: GET /api/v1/matches/{id}/decisions on the real final (A1, ADR 0013)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from cricinsights.bootstrap import build_container
from cricinsights.config import Settings
from cricinsights.entrypoints.api.main import create_app

COMMENTARY = Path(__file__).parents[2] / "data" / "commentary"


@pytest.fixture
def api() -> Iterator[tuple[TestClient, str]]:
    with TestClient(create_app(build_container(Settings(commentary_dir=COMMENTARY)))) as client:
        yield client, client.get("/api/v1/matches").json()[0]["id"]


def decisions(
    client: TestClient, match_id: str, seq: int | None = None, ball: int | None = None
) -> Any:
    params = {k: v for k, v in (("seq", seq), ("ball", ball)) if v is not None}
    response = client.get(f"/api/v1/matches/{match_id}/decisions", params=params)
    assert response.status_code == 200
    return response.json()


def replay(client: TestClient, match_id: str, action: str, times: int = 1) -> None:
    for _ in range(times):
        client.post(f"/api/v1/matches/{match_id}/replay", json={"action": action})


def test_before_the_first_ball_only_the_toss_is_explained(api: tuple[TestClient, str]) -> None:
    client, match_id = api
    out = decisions(client, match_id, ball=0)
    assert out["last_seq"] == 0
    assert [d["kind"] for d in out["index"]] == ["toss_decision"]
    assert out["decisions"][0]["role"] == "captain"
    assert len(out["zones"]) > 0
    # A ball not yet bowled has no explanation.
    assert decisions(client, match_id, ball=1)["decisions"] == []
    assert out["min_historical_sample"] == 30
    assert out["boundary"]["illustrative"] is True


def test_decisions_stop_at_the_replay_position(api: tuple[TestClient, str]) -> None:
    client, match_id = api
    replay(client, match_id, "step", 12)
    out = decisions(client, match_id)
    assert out["last_seq"] == 12
    assert out["decisions"] == []  # details only with ?ball=
    assert max(d["seq"] for d in out["index"]) <= 12
    # Asking for a later ball never goes past the replay.
    assert decisions(client, match_id, seq=200)["last_seq"] == 12
    # Looking back shows only what was known then.
    back = decisions(client, match_id, seq=5)
    assert back["last_seq"] == 5 and all(d["seq"] <= 5 for d in back["index"])
    assert decisions(client, match_id, seq=5, ball=8)["decisions"] == []


def test_an_earlier_ball_reads_the_same_after_the_match_ends(api: tuple[TestClient, str]) -> None:
    """Later balls, performances and the result never change an earlier explanation."""
    client, match_id = api
    replay(client, match_id, "step", 30)
    early = decisions(client, match_id, seq=30)
    early_balls = [decisions(client, match_id, seq=30, ball=b)["decisions"] for b in (0, 7, 30)]
    replay(client, match_id, "finish")
    late = decisions(client, match_id, seq=30)
    assert early["index"] == late["index"]
    assert early_balls == [
        decisions(client, match_id, seq=30, ball=b)["decisions"] for b in (0, 7, 30)
    ]


def test_full_match_covers_all_three_roles_with_real_evidence(api: tuple[TestClient, str]) -> None:
    client, match_id = api
    replay(client, match_id, "finish")
    out = decisions(client, match_id)
    index = out["index"]
    assert out["last_seq"] == 233
    assert {d["role"] for d in index} == {"batter", "bowler", "captain"}
    # Details for every captain decision and every 8th ball.
    balls = sorted({d["seq"] for d in index if d["role"] == "captain"} | set(range(1, 234, 8)))
    ds = [d for b in balls for d in decisions(client, match_id, ball=b)["decisions"]]
    assert {d["role"] for d in ds} == {"batter", "bowler", "captain"}
    teams = client.get(f"/api/v1/matches/{match_id}").json()["info"]["teams"]
    names = {p["name"] for t in teams for p in t["players"]}
    names |= {t["impact_player"]["player"]["name"] for t in teams if t.get("impact_player")}
    teams_names = {t["team"]["name"] for t in teams}
    assert {d["actor_name"] for d in ds} <= names | teams_names | {
        f"{n} captain" for n in teams_names
    }

    factors = [f for d in ds for f in d["factors"]]
    # Historical factors meet n >= 30 or say the evidence is insufficient; the
    # player ids line up with the feature tables (some reach the threshold).
    hist = [f for f in factors if f["is_historical"]]
    assert any(f["sample_size"] and f["sample_size"] >= 30 for f in hist)
    for f in hist:
        if f["stance"] in ("supports_decision", "opposes_decision"):
            assert (
                f["sample_size"] is not None and f["sample_size"] >= f["min_sample_required"] == 30
            )
    # Observed facts need no sample.
    assert all(f["sample_size"] is None for f in factors if f["key"] == "boundary_dimensions")
    # Nobody's intention is claimed without a verified statement.
    assert all(d["verified_intent_statement"] is None for d in ds)


def test_context_matches_the_field_view(api: tuple[TestClient, str]) -> None:
    client, match_id = api
    replay(client, match_id, "finish")
    ds = [d for b in range(1, 234, 5) for d in decisions(client, match_id, ball=b)["decisions"]]
    placed = [d for d in ds if d["role"] == "batter" and d["context"]["zone_id"]]
    assert placed
    zones = {
        b["seq"]: b["zone"]
        for innings in (1, 2)
        for b in client.get(
            f"/api/v1/matches/{match_id}/fieldview", params={"innings": innings}
        ).json()["balls"]
    }
    for d in placed:
        assert zones.get(d["seq"]) == d["context"]["zone_id"]
        assert d["context"]["zone_boundary_m"] in (75, 68, 71)
    quota = {d["context"]["bowler_quota_overs"] for d in ds if d["role"] == "bowler"}
    assert quota == {4}


def test_unknown_match_is_404(api: tuple[TestClient, str]) -> None:
    client, _ = api
    assert (
        client.get("/api/v1/matches/00000000-0000-0000-0000-000000000000/decisions").status_code
        == 404
    )
