"""PA.3: GET /api/v1/matches/{id}/report (A4, ADR 0011)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from cricinsights.bootstrap import Container, build_container
from cricinsights.config import Settings
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.entrypoints.api.main import create_app

FINAL = Path(__file__).parents[1] / "fixtures" / "cricsheet" / "1535465.json"
CONFIG = Path(__file__).parents[3] / "config"
COMMENTARY = Path(__file__).parents[2] / "data" / "commentary"  # placement for the zones


@pytest.fixture
def setup() -> Iterator[tuple[TestClient, Container, str]]:
    c = build_container(Settings(commentary_dir=COMMENTARY))
    with TestClient(create_app(c)) as client:
        yield client, c, client.get("/api/v1/matches").json()[0]["id"]


def report(client: TestClient, match_id: str, innings: int | None = None) -> Any:
    params = {"innings": innings} if innings else {}
    return client.get(f"/api/v1/matches/{match_id}/report", params=params)


def raw_innings() -> list[dict[str, int]]:
    """Totals and per-phase runs straight from the Cricsheet file."""
    data = json.loads(FINAL.read_text(encoding="utf-8"))
    out = []
    for inn in data["innings"]:
        phases = {"powerplay": 0, "middle": 0, "death": 0}
        runs = wickets = 0
        for over in inn["overs"]:
            name = "powerplay" if over["over"] < 6 else "middle" if over["over"] < 15 else "death"
            for d in over["deliveries"]:
                runs += d["runs"]["total"]
                phases[name] += d["runs"]["total"]
                wickets += len(d.get("wickets", []))
        out.append({"runs": runs, "wickets": wickets, **phases})
    return out


def test_report_waits_for_the_innings_to_finish(setup: tuple[TestClient, Container, str]) -> None:
    client, _, match_id = setup
    assert report(client, match_id).status_code == 409  # nothing bowled
    client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "step"})
    assert report(client, match_id, 1).status_code == 409  # 1st innings still on
    assert report(client, match_id, 3).status_code == 404  # a T20 has two innings
    assert report(client, "no-such-match").status_code == 404

    # Bowl the whole 1st innings and one ball of the 2nd.
    while client.get(f"/api/v1/matches/{match_id}").json()["header"]["innings_no"] == 1:
        client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "step"})
    first = report(client, match_id)
    assert first.status_code == 200
    assert (first.json()["innings_no"], first.json()["ready_innings"]) == (1, [1])
    assert report(client, match_id, 2).status_code == 409


def test_report_numbers_match_the_scorecard_and_the_data(
    setup: tuple[TestClient, Container, str],
) -> None:
    client, _, match_id = setup
    client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "finish"})
    scorecard = client.get(f"/api/v1/matches/{match_id}/scorecard").json()["innings"]
    for n, raw in enumerate(raw_innings(), start=1):
        data = report(client, match_id, n).json()
        card = scorecard[n - 1]
        s = data["summary"]
        assert (s["runs"], s["wickets"], s["overs"]) == (
            card["runs"],
            card["wickets"],
            card["overs"],
        )
        assert (s["runs"], s["wickets"]) == (raw["runs"], raw["wickets"])
        assert s["batting_team"] == card["batting_team"]
        phases = {p["name"]: p for p in data["phases"]}
        assert [p["name"] for p in data["phases"]] == ["powerplay", "middle", "death"]
        assert {k: phases[k]["runs"] for k in phases} == {k: raw[k] for k in phases}
        assert sum(p["wickets"] for p in data["phases"]) == card["wickets"]
        fours = sum(b["fours"] for b in card["batting"])
        assert sum(p["fours"] for p in data["phases"]) == fours

        # Top performers come from the scorecard, best first.
        runs = [b["runs"] for b in data["top_batters"]]
        assert runs == sorted(runs, reverse=True) and runs[0] == max(
            b["runs"] for b in card["batting"]
        )
        wickets = [b["wickets"] for b in data["top_bowlers"]]
        assert wickets[0] == max(b["wickets"] for b in card["bowling"])
        assert data["best_partnership"]["runs"] == max(p["runs"] for p in card["partnerships"])
        assert len(data["top_zones"]) == 3 and data["has_placement"]
        assert len(data["coming_later"]) == 3

        # Pressure: one point per legal ball, the peak is the highest.
        pressure = data["pressure"]
        legal = client.get(f"/api/v1/matches/{match_id}/pressure", params={"innings": n}).json()
        assert len(pressure["points"]) == len(legal["innings"][0]["points"])
        assert pressure["peak"]["pi"] == max(p["pi"] for p in pressure["points"])
        assert pressure["high_bands"] == ["High", "Extreme"]
        high = sum(p["band"] in ("High", "Extreme") for p in pressure["points"])
        assert pressure["high_pct"] == round(100 * high / len(pressure["points"]))

        # Turning points: five balls of this innings, in order, biggest swings.
        turns = data["turning_points"]
        assert len(turns) == 5
        assert [t["seq"] for t in turns] == sorted(t["seq"] for t in turns)
        assert all(t["change_pct"] == round(t["after_pct"] - t["before_pct"], 1) for t in turns)

    first = report(client, match_id, 1).json()
    second = report(client, match_id, 2).json()
    assert first["summary"]["outcome"] == f"Target {first['summary']['runs'] + 1}"
    assert second["summary"]["outcome"] == "Royal Challengers Bengaluru won by 5 wickets"
    assert report(client, match_id).json()["innings_no"] == 2  # latest ready by default
    # The winning six swung the chase most at the end.
    assert second["turning_points"][-1]["text"].startswith("Arshad Khan to Kohli, SIX")
    assert second["turning_points"][-1]["change_pct"] > 0


def test_no_placement_means_no_zones() -> None:
    c = build_container()  # tests run without the commentary file
    with TestClient(create_app(c)) as client:
        match_id = client.get("/api/v1/matches").json()[0]["id"]
        client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "finish"})
        data = report(client, match_id, 1).json()
    assert (data["has_placement"], data["top_zones"]) == (False, [])


def test_report_bands_must_be_pressure_bands(tmp_path: Path) -> None:
    for f in CONFIG.glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    text = (tmp_path / "report.yaml").read_text(encoding="utf-8")
    (tmp_path / "report.yaml").write_text(
        text.replace("[High, Extreme]", "[High, Scary]"), encoding="utf-8"
    )
    with pytest.raises(InvalidConfigError, match="Scary"):
        build_container(Settings(config_dir=tmp_path))
