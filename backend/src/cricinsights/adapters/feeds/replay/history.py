"""Earlier Cricsheet match files of the same competition and season (B10, ADR 0010)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cricinsights.adapters.feeds.replay.cricsheet_loader import CricsheetFormatError, parse_match
from cricinsights.application.dto.earlier_matches import EarlierMatches


def _info(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    info = data.get("info") if isinstance(data, dict) else None
    return info if isinstance(info, dict) else None


def competition_label(info: dict[str, Any]) -> str:
    name = str(info.get("event", {}).get("name", "")).strip()
    season = str(info.get("season", "")).strip()
    return " ".join(part for part in (name, season) if part) or "Earlier matches"


def load_earlier_matches(directory: Path, current_file: Path) -> EarlierMatches:
    """Match files in ``directory`` from the current match's competition and season,
    played before it. Other files (other events, formats, or not match files) are skipped."""
    current = _info(current_file)
    if current is None:
        raise CricsheetFormatError(f"{current_file}: not a Cricsheet match file")
    label = competition_label(current)
    start = str(current["dates"][0])
    found = []
    if directory.is_dir():
        for path in sorted(directory.glob("*.json")):
            info = _info(path)
            if info is None or path.resolve() == current_file.resolve():
                continue
            if competition_label(info) != label or str(info["dates"][0]) >= start:
                continue
            try:
                loaded = parse_match(json.loads(path.read_text(encoding="utf-8")), path.stem)
            except CricsheetFormatError:
                continue
            found.append((loaded.record, loaded.events))
    return EarlierMatches(label, tuple(found))
