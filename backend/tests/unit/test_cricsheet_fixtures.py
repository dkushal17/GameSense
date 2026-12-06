"""Smoke check: the Cricsheet T20 fixtures exist and parse (P0.7)."""

import json
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "cricsheet"


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_manifest_lists_at_least_20_matches() -> None:
    manifest = _load(FIXTURES / "manifest.json")
    assert len(manifest["matches"]) >= 20


def test_every_manifest_match_parses_as_completed_t20() -> None:
    manifest = _load(FIXTURES / "manifest.json")
    for entry in manifest["matches"]:
        match = _load(FIXTURES / entry["file"])
        info = match["info"]
        assert info["overs"] == 20
        assert "winner" in info["outcome"]
        assert len(match["innings"]) == 2
        for innings, expected in zip(match["innings"], entry["innings"], strict=True):
            assert innings["team"] == expected["team"]
            deliveries = [d for over in innings["overs"] for d in over["deliveries"]]
            assert sum(d["runs"]["total"] for d in deliveries) == expected["runs"]
