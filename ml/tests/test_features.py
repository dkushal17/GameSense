"""Unit and artifact-validation tests for cricinsights_ml.features."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import date
from pathlib import Path
from typing import Any

from cricinsights_ml.features import (
    DEFAULT_DATA_SOURCE,
    PhaseSpec,
    TargetContext,
    TargetPlayer,
    build_feature_tables,
    iter_cricsheet_dir,
    iter_cricsheet_zip_bytes,
    load_target_context,
    main,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_PATH = REPO_ROOT / "ml" / "data" / "features_1535465.json"


def _synthetic_context(*, min_sample_size: int = 30) -> TargetContext:
    p1 = TargetPlayer(
        player_id="bat00001",
        name="A Batter",
        full_name="Alpha Batter",
        team="Team A",
        role="batter",
        bats="right",
        bowls=None,
        bowler_type="unknown",
    )
    p2 = TargetPlayer(
        player_id="bwl00001",
        name="B Pacer",
        full_name="Beta Pacer",
        team="Team B",
        role="bowler",
        bats="right",
        bowls="right-arm fast",
        bowler_type="pace",
    )
    p3 = TargetPlayer(
        player_id="bwl00002",
        name="C Spinner",
        full_name="Gamma Spinner",
        team="Team B",
        role="bowler",
        bats="left",
        bowls="slow left-arm orthodox",
        bowler_type="spin",
    )
    return TargetContext(
        match_id="1535465",
        cutoff_date=date(2026, 5, 31),
        min_sample_size=min_sample_size,
        phases=(
            PhaseSpec("powerplay", 1, 6),
            PhaseSpec("middle", 7, 15),
            PhaseSpec("death", 16, 20),
        ),
        pace_words=("fast", "medium"),
        spin_words=("spin", "orthodox", "break"),
        venue_names=frozenset({"Narendra Modi Stadium, Ahmedabad"}),
        bowling_styles_by_id={
            "bwl00001": "right-arm fast",
            "bwl00002": "slow left-arm orthodox",
        },
        target_players={"bat00001": p1, "bwl00001": p2, "bwl00002": p3},
        data_source=DEFAULT_DATA_SOURCE,
    )


def _delivery(
    *,
    batter: str = "A Batter",
    bowler: str = "B Pacer",
    non_striker: str = "Partner",
    bat_runs: int = 0,
    total_runs: int | None = None,
    extras: dict[str, int] | None = None,
    wickets: list[dict[str, Any]] | None = None,
    non_boundary: bool = False,
) -> dict[str, Any]:
    runs: dict[str, Any] = {
        "batter": bat_runs,
        "extras": (total_runs - bat_runs) if total_runs is not None else 0,
        "total": total_runs if total_runs is not None else bat_runs,
    }
    if non_boundary:
        runs["non_boundary"] = True
    obj: dict[str, Any] = {
        "batter": batter,
        "bowler": bowler,
        "non_striker": non_striker,
        "runs": runs,
    }
    if extras:
        obj["extras"] = extras
    if wickets:
        obj["wickets"] = wickets
    return obj


def _make_match(
    *,
    played_on: str,
    venue: str = "Narendra Modi Stadium, Ahmedabad",
    outcome: dict[str, Any] | None = None,
    innings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "info": {
            "dates": [played_on],
            "season": "2026",
            "venue": venue,
            "overs": 20,
            "outcome": outcome or {"winner": "Team A", "by": {"runs": 10}},
            "registry": {
                "people": {
                    "A Batter": "bat00001",
                    "B Pacer": "bwl00001",
                    "C Spinner": "bwl00002",
                }
            },
        },
        "innings": innings or [],
    }


def test_cutoff_date_target_match_and_super_over_filtering() -> None:
    ctx = _synthetic_context()
    matches = [
        # Pre-cutoff match -> included (only legal 4 runs counted)
        (
            "m1",
            _make_match(
                played_on="2026-05-29",
                innings=[
                    {
                        "team": "Team A",
                        "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=4)]}],
                    },
                    {
                        "team": "Team B",
                        "super_over": True,
                        "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=6)]}],
                    },
                ],
            ),
        ),
        # Cutoff boundary itself -> strictly excluded
        (
            "m_cutoff",
            _make_match(
                played_on="2026-05-31",
                innings=[
                    {
                        "team": "Team A",
                        "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=6)]}],
                    }
                ],
            ),
        ),
        # Post-cutoff -> excluded
        (
            "m_after",
            _make_match(
                played_on="2026-06-03",
                innings=[
                    {
                        "team": "Team A",
                        "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=6)]}],
                    }
                ],
            ),
        ),
        # Same ID as target match -> always excluded regardless of date
        (
            "1535465",
            _make_match(
                played_on="2025-05-01",
                innings=[
                    {
                        "team": "Team A",
                        "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=6)]}],
                    }
                ],
            ),
        ),
    ]

    result = build_feature_tables(matches, ctx)

    assert result["matches_scanned"] == 4
    assert result["matches_included"] == 1
    assert result["date_range"] == {"first_date": "2026-05-29", "last_date": "2026-05-29"}
    bat_stats = result["batter_scoring_patterns"]["bat00001"]["overall"]
    assert bat_stats["balls_faced"] == 1
    assert bat_stats["runs"] == 4  # Super over + excluded matches ignored


def test_metrics_math_extras_wickets_and_sample_threshold() -> None:
    ctx = _synthetic_context(min_sample_size=30)

    # 29 balls in powerplay vs B Pacer + 1 wide (not a ball faced) + 1 legbye (bowler dot)
    pp_deliveries = [
        _delivery(bat_runs=4),  # 1: four (4 runs)
        _delivery(bat_runs=6),  # 2: six (6 runs)
        _delivery(bat_runs=1),  # 3: rotation (1 run)
        _delivery(bat_runs=0, total_runs=1, extras={"legbyes": 1}),  # 4: dot to bat + bowler dot
        _delivery(
            bat_runs=0, total_runs=1, extras={"wides": 1}
        ),  # wide: excluded from batter balls_faced
    ]
    # Add 24 more legal dots to reach 28 balls, then 1 run-out (not bowler wicket) -> 29 balls
    pp_deliveries.extend(_delivery(bat_runs=0) for _ in range(24))
    pp_deliveries.append(
        _delivery(
            bat_runs=0,
            wickets=[{"player_out": "A Batter", "kind": "run out"}],
        )
    )

    m_29 = _make_match(
        played_on="2025-04-01",
        innings=[{"team": "Team A", "overs": [{"over": 0, "deliveries": pp_deliveries}]}],
    )
    res_29 = build_feature_tables([("m29", m_29)], ctx)
    pair_29 = res_29["batter_vs_bowler"]["bat00001__vs__bwl00001"]
    assert pair_29["sample_size"] == 29
    assert pair_29["sample_unit"] == "balls_faced"
    assert pair_29["meets_min_sample"] is False
    assert pair_29["runs"] == 11
    assert pair_29["dismissals"] == 0  # run out excluded from bowler matchup dismissal
    assert pair_29["fours"] == 1
    assert pair_29["sixes"] == 1
    assert pair_29["rotation_balls"] == 1
    assert pair_29["dot_balls"] == 26  # 1 legbye + 24 dots + 1 run-out dot

    overall_29 = res_29["batter_scoring_patterns"]["bat00001"]["overall"]
    assert overall_29["dismissals"] == 1  # batter overall DOES count run out
    assert overall_29["innings_batted"] == 1

    bowl_29 = res_29["bowler_phase_effectiveness"]["bwl00001"]["phases"]["powerplay"]
    assert bowl_29["legal_balls"] == 29
    assert bowl_29["sample_size"] == 29
    assert bowl_29["meets_min_sample"] is False
    assert bowl_29["wides"] == 1
    assert bowl_29["runs_conceded"] == 12  # 11 bat runs + 1 wide (legbye excluded)
    assert bowl_29["dot_balls"] == 26  # legbye counted as bowler dot
    assert bowl_29["wickets"] == 0

    # Add a 30th legal ball (bowled) in another match -> flips meets_min_sample to True
    m_30 = _make_match(
        played_on="2025-04-02",
        innings=[
            {
                "team": "Team A",
                "overs": [
                    {
                        "over": 0,
                        "deliveries": [
                            _delivery(
                                bat_runs=0,
                                wickets=[{"player_out": "A Batter", "kind": "bowled"}],
                            )
                        ],
                    }
                ],
            }
        ],
    )
    res_30 = build_feature_tables([("m29", m_29), ("m30", m_30)], ctx)
    pair_30 = res_30["batter_vs_bowler"]["bat00001__vs__bwl00001"]
    assert pair_30["sample_size"] == 30
    assert pair_30["meets_min_sample"] is True
    assert pair_30["dismissals"] == 1
    assert res_30["bowler_phase_effectiveness"]["bwl00001"]["phases"]["powerplay"]["wickets"] == 1


def test_venue_tie_reduced_and_unavailable_dimensions() -> None:
    ctx = _synthetic_context()
    tie_match = _make_match(
        played_on="2025-04-10",
        outcome={"eliminator": "Team A", "result": "tie"},
        innings=[
            {"team": "Team A", "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=1)]}]},
            {
                "team": "Team B",
                "overs": [{"over": 6, "deliveries": [_delivery(bowler="C Spinner", bat_runs=2)]}],
            },
        ],
    )
    reduced_match = _make_match(
        played_on="2025-04-12",
        outcome={"winner": "Team B", "by": {"wickets": 6}, "method": "D/L"},
        innings=[
            {"team": "Team A", "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=4)]}]},
            {
                "team": "Team B",
                "target": {"overs": 15, "runs": 120},
                "overs": [{"over": 0, "deliveries": [_delivery(bat_runs=6)]}],
            },
        ],
    )
    result = build_feature_tables([("t1", tie_match), ("r1", reduced_match)], ctx)
    venue = result["venue_performance"]
    assert venue["matches"]["total"] == 2
    assert venue["matches"]["ties"] == 1
    assert venue["matches"]["no_results"] == 0
    assert venue["matches"]["rain_affected"] == 1
    assert venue["matches"]["chasing_wins"] == 1
    assert venue["innings_scores"]["sample_size"] == 0  # tie skipped + reduced skipped

    unavailable = result["unavailable_dimensions"]
    for key in ("shot_effectiveness_by_direction", "delivery_line_length_effectiveness"):
        assert unavailable[key]["available"] is False
        assert unavailable[key]["sample_size"] == 0
        assert unavailable[key]["meets_min_sample"] is False
        assert unavailable[key]["reason"]


def test_offline_dir_zip_and_cli_execution(tmp_path: Path) -> None:
    sample_match = _make_match(
        played_on="2025-05-10",
        innings=[
            {
                "team": "Royal Challengers Bengaluru",
                "overs": [
                    {
                        "over": 0,
                        "deliveries": [
                            _delivery(
                                batter="V Kohli",
                                bowler="Rashid Khan",
                                bat_runs=4,
                            )
                        ],
                    }
                ],
            }
        ],
    )
    sample_match["info"]["registry"]["people"] = {
        "V Kohli": "ba607b88",
        "Rashid Khan": "5f547c8b",
    }

    in_dir = tmp_path / "jsons"
    in_dir.mkdir()
    (in_dir / "999999.json").write_text(json.dumps(sample_match), encoding="utf-8")

    # Test iterators
    assert [m[0] for m in iter_cricsheet_dir(in_dir)] == ["999999"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("999999.json", json.dumps(sample_match))
        zf.writestr("README.txt", "ignore non-json")
    assert [m[0] for m in iter_cricsheet_zip_bytes(buf.getvalue())] == ["999999"]

    # Test real CLI with repo config + offline fixture directory
    out_file = tmp_path / "out.json"
    exit_code = main(
        [
            "--repo-root",
            str(REPO_ROOT),
            "--match-id",
            "1535465",
            "--cutoff-date",
            "2026-05-31",
            "--input-dir",
            str(in_dir),
            "--output",
            str(out_file),
        ]
    )
    assert exit_code == 0
    written = json.loads(out_file.read_text(encoding="utf-8"))
    assert written["matches_included"] == 1
    assert written["batter_vs_bowler"]["ba607b88__vs__5f547c8b"]["runs"] == 4


def _assert_metric_blocks(node: Any, min_n: int) -> None:
    if isinstance(node, dict):
        if "sample_size" in node:
            assert isinstance(node["sample_size"], int)
            assert node["sample_unit"]
            assert node["data_source"] == DEFAULT_DATA_SOURCE
            assert node["meets_min_sample"] is (node["sample_size"] >= min_n)
        for val in node.values():
            _assert_metric_blocks(val, min_n)
    elif isinstance(node, list):
        for item in node:
            _assert_metric_blocks(item, min_n)


def test_generated_ipl_2026_feature_tables_artifact() -> None:
    ctx = load_target_context(repo_root=REPO_ROOT, match_id="1535465")
    assert ctx.min_sample_size == 30
    assert len(ctx.target_players) == 24

    assert ARTIFACT_PATH.is_file(), f"Missing generated feature table: {ARTIFACT_PATH}"
    data = json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))

    assert data["schema_version"] == "a1_features_v1"
    assert data["match_id"] == "1535465"
    assert data["cutoff_date"] == "2026-05-31"
    assert data["min_sample_size"] == 30
    assert data["date_range"]["last_date"] < "2026-05-31"
    assert len(data["players"]) == 24
    assert len(data["batter_vs_bowler"]) > 0
    assert any(v["meets_min_sample"] for v in data["batter_vs_bowler"].values())

    matches = data["venue_performance"]["matches"]
    assert (
        matches["batting_first_wins"]
        + matches["chasing_wins"]
        + matches["ties"]
        + matches["no_results"]
        == matches["total"]
    )

    _assert_metric_blocks(data, min_n=30)

    unavail = data["unavailable_dimensions"]
    assert unavail["shot_effectiveness_by_direction"]["available"] is False
    assert unavail["shot_effectiveness_by_direction"]["sample_size"] == 0
    assert unavail["delivery_line_length_effectiveness"]["available"] is False
    assert unavail["delivery_line_length_effectiveness"]["sample_size"] == 0
