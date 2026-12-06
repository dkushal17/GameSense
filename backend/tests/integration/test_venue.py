"""Venue history and the match pitch report from GET /api/v1/matches/{id}/venue.

Every figure is recomputed here straight from the raw Cricsheet files, independently
of the domain code, and only matches played before the final (2026-05-31) may count.
"""

from __future__ import annotations

import json
import shutil
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from cricinsights.adapters.feeds.replay.venue_history import VenueHistoryError
from cricinsights.bootstrap import build_container
from cricinsights.config import Settings, load_pitch_defaults
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.entrypoints.api.main import create_app

DATA = Path(__file__).parents[2] / "data"
HISTORY = DATA / "history" / "narendra-modi-stadium"
FINAL = Path(__file__).parents[1] / "fixtures" / "cricsheet" / "1535465.json"
CUT_OFF = "2026-05-31"
PACE = ("fast", "medium")


def get(settings: Settings | None = None) -> Any:
    with TestClient(create_app(build_container(settings))) as client:
        match_id = client.get("/api/v1/matches").json()[0]["id"]
        response = client.get(f"/api/v1/matches/{match_id}/venue")
        assert response.status_code == 200
        return response.json()


@pytest.fixture(scope="module")
def venue() -> Any:
    return get()


def r1(total: int, count: int) -> float:
    return float((Decimal(total) / count).quantize(Decimal("0.1"), ROUND_HALF_UP))


def raw_matches() -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(HISTORY.glob("*.json"))]


def total(inn: dict[str, Any], last_over: int = 99) -> int:
    return sum(
        d["runs"]["total"] for o in inn["overs"] if o["over"] < last_over for d in o["deliveries"]
    )


def wickets(inn: dict[str, Any]) -> int:
    return sum(len(d.get("wickets", [])) for o in inn["overs"] for d in o["deliveries"])


def test_every_history_file_is_before_the_final_and_at_this_ground() -> None:
    ms = raw_matches()
    assert len(ms) == 52
    assert all(m["info"]["dates"][0] < CUT_OFF for m in ms)
    assert {m["info"]["venue"] for m in ms} == {
        "Narendra Modi Stadium, Ahmedabad",
        "Sardar Patel Stadium, Motera, Ahmedabad",
    }


def test_facts_photo_and_sources(venue: Any) -> None:
    assert (venue["name"], venue["city"], venue["country"]) == (
        "Narendra Modi Stadium",
        "Ahmedabad",
        "India",
    )
    assert venue["photo"]["path"] == "/venues/narendra-modi-stadium.jpg"
    assert (
        Path(__file__).parents[3] / "frontend" / "public" / "venues" / "narendra-modi-stadium.jpg"
    ).exists()
    assert venue["photo"]["licence"] == "CC BY-SA 4.0" and venue["photo"]["credit"]
    assert venue["facts_source"]["url"].startswith("https://en.wikipedia.org/")
    h = venue["history"]
    assert h["source"]["licence"] == "ODC-By 1.0"
    assert h["before"] == CUT_OFF


def test_results_and_scores_match_the_raw_files(venue: Any) -> None:
    h = venue["history"]
    ms = raw_matches()
    outcomes = [m["info"]["outcome"] for m in ms]
    assert h["matches"] == len(ms) == 52
    assert (h["first_season"], h["last_season"]) == ("2009/10", "2026")
    assert h["ties"] == sum(1 for o in outcomes if o.get("result") == "tie") == 1
    assert h["rain_affected"] == sum(1 for o in outcomes if "method" in o) == 1
    assert h["no_result"] == sum(1 for o in outcomes if o.get("result") == "no result") == 0
    assert h["batting_first_wins"] == sum(1 for o in outcomes if "runs" in o.get("by", {}))
    assert h["chasing_wins"] == sum(1 for o in outcomes if "wickets" in o.get("by", {}))
    assert h["batting_first_wins"] + h["chasing_wins"] == 51  # all but the tie
    decided = h["batting_first_wins"] + h["chasing_wins"]
    assert h["batting_first_pct"] == round(100 * h["batting_first_wins"] / decided)

    scored = [m for m in ms if "method" not in m["info"]["outcome"]]
    regular = [[i for i in m["innings"] if not i.get("super_over")] for m in scored]
    assert h["score_matches"] == len(scored) == 51
    assert h["first_innings_avg"] == r1(sum(total(i[0]) for i in regular), len(regular))
    assert h["second_innings_avg"] == r1(sum(total(i[1]) for i in regular), len(regular))
    pp = [total(inn, 6) for i in regular for inn in i]
    assert h["powerplay_avg"] == r1(sum(pp), len(pp))


def test_highest_chase_matches_the_raw_files(venue: Any) -> None:
    best = max(
        (
            (total(m["innings"][1]), -wickets(m["innings"][1]), m)
            for m in raw_matches()
            if "wickets" in m["info"]["outcome"].get("by", {})
            and "method" not in m["info"]["outcome"]
        ),
        key=lambda t: (t[0], t[1]),
    )
    c = venue["history"]["highest_chase"]
    assert (c["runs"], c["wickets"]) == (best[0], -best[1]) == (207, 5)
    assert (c["team"], c["date"]) == (best[2]["innings"][1]["team"], best[2]["info"]["dates"][0])


def test_pace_and_spin_match_the_raw_files(venue: Any) -> None:
    styles = yaml.safe_load((DATA / "players" / "bowling_styles.yaml").read_text(encoding="utf-8"))[
        "bowlers"
    ]
    lines = {t: {"legal": 0, "conceded": 0, "wickets": 0} for t in ("pace", "spin")}
    not_bowler = {
        "run out",
        "retired hurt",
        "retired out",
        "retired not out",
        "obstructing the field",
    }
    for m in raw_matches():
        people = m["info"]["registry"]["people"]
        for inn in m["innings"]:
            if inn.get("super_over"):
                continue
            for o in inn["overs"]:
                for d in o["deliveries"]:
                    style = styles[people[d["bowler"]]]["bowls"].lower()
                    line = lines["pace" if any(w in style for w in PACE) else "spin"]
                    e = d.get("extras", {})
                    line["legal"] += not e.get("wides") and not e.get("noballs")
                    line["conceded"] += (
                        d["runs"]["batter"] + e.get("wides", 0) + e.get("noballs", 0)
                    )
                    line["wickets"] += sum(
                        1 for w in d.get("wickets", []) if w["kind"] not in not_bowler
                    )
    out = {t["type"]: t for t in venue["history"]["by_type"]}
    for kind, raw in lines.items():
        assert (out[kind]["legal_balls"], out[kind]["conceded"], out[kind]["wickets"]) == (
            raw["legal"],
            raw["conceded"],
            raw["wickets"],
        )
        assert out[kind]["economy"] == f"{Decimal(raw['conceded'] * 6) / raw['legal']:.2f}"
        assert not out[kind]["small_sample"]
    assert out["unknown"]["legal_balls"] == 0
    assert venue["history"]["styles_known_pct"] == 100


def test_files_from_the_final_or_later_never_count(tmp_path: Path, venue: Any) -> None:
    """The final itself and a later match sit in the folder; neither may leak in."""
    folder = tmp_path / "history" / "narendra-modi-stadium"
    shutil.copytree(HISTORY, folder)
    shutil.copy(FINAL, folder / "1535465.json")
    later = json.loads(FINAL.read_text(encoding="utf-8"))
    later["info"]["dates"] = ["2026-06-07"]
    (folder / "9999999.json").write_text(json.dumps(later), encoding="utf-8")
    leaked = get(Settings(venue_history_root=tmp_path / "history"))
    assert leaked["history"] == venue["history"]


def test_no_venue_file_is_a_404(tmp_path: Path) -> None:
    c = build_container(Settings(venues_dir=tmp_path))
    with TestClient(create_app(c)) as client:
        match_id = client.get("/api/v1/matches").json()[0]["id"]
        assert client.get(f"/api/v1/matches/{match_id}/venue").status_code == 404
        assert client.get("/api/v1/matches/nope/venue").status_code == 404


def test_missing_history_folder_gives_zero_matches(tmp_path: Path) -> None:
    h = get(Settings(venue_history_root=tmp_path))["history"]
    assert h["matches"] == 0 and h["first_innings_avg"] is None and h["highest_chase"] is None


def test_pre_match_pitch_report_is_available_before_the_first_ball() -> None:
    with TestClient(create_app(build_container())) as client:
        match_id = client.get("/api/v1/matches").json()[0]["id"]
        match = f"/api/v1/matches/{match_id}"
        assert client.get(f"{match}/replay").json()["position"] == 0
        response = client.get(f"{match}/venue")
        assert response.status_code == 200
        report = response.json()["pitch_report"]
        assert report["number"] == 6
        assert report["soil"] == "Mixed red and black soil"
        assert report["appearance"] == "Flat and even"
        assert report["grass_cover"] == "Light, sparse grass (rolled flat)"
        assert report["moisture"] == "Low surface moisture, dry underneath"
        assert report["is_hypothetical"] is False
        assert report["hypothetical_fields"] == ["grass_cover", "moisture"]
        assert report["reported_at"] == "2026-05-31T18:52:00+05:30"
        assert report["reporters"] == "Ian Bishop and Aaron Finch"
        assert report["source"]["url"].startswith("https://www.ndtvprofit.com/")
        assert report["quote_source"]["url"].startswith("https://m.cricbuzz.com/")
        assert "slightly on the slower side" in report["quote"]
        notes = report["team_notes"]
        assert [(n["team"]["short_name"], n["role"]) for n in notes] == [
            ("GT", "batting_first"),
            ("RCB", "chasing"),
        ]
        assert "rotating strike" in notes[0]["text"]
        assert "hard lengths" in notes[1]["text"]

        stepped = client.post(f"{match}/replay", json={"action": "step"})
        assert stepped.status_code == 200 and stepped.json()["position"] == 1
        assert client.get(f"{match}/venue").json()["pitch_report"] == report


def test_venue_file_without_pitch_report_uses_hypothetical_defaults(tmp_path: Path) -> None:
    filename = "1535465.yaml"
    data = yaml.safe_load((DATA / "venues" / filename).read_text(encoding="utf-8"))
    del data["pitch_report"]
    (tmp_path / filename).write_text(yaml.safe_dump(data), encoding="utf-8")
    report = get(Settings(venues_dir=tmp_path))["pitch_report"]
    assert report is not None
    assert report["is_hypothetical"] is True
    assert set(report["hypothetical_fields"]) == {
        "number",
        "soil",
        "appearance",
        "grass_cover",
        "moisture",
        "expected_pace",
        "expected_spin",
    }
    assert report["source"]["url"] == ""
    assert len(report["team_notes"]) == 2


def test_bad_pitch_defaults_config_fails_fast(tmp_path: Path) -> None:
    (tmp_path / "conditions.yaml").write_text("pitch_defaults: { number: 0 }\n", encoding="utf-8")
    with pytest.raises(InvalidConfigError, match="pitch_defaults"):
        load_pitch_defaults(tmp_path)


def test_pitch_report_time_requires_a_time_zone(tmp_path: Path) -> None:
    filename = "1535465.yaml"
    data = yaml.safe_load((DATA / "venues" / filename).read_text(encoding="utf-8"))
    data["pitch_report"]["reported_at"] = "2026-05-31T18:52:00"
    (tmp_path / filename).write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(VenueHistoryError, match="pitch report timestamp needs a time zone"):
        build_container(Settings(venues_dir=tmp_path))
