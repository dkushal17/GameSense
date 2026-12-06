"""Pressure Index band distribution across Cricsheet matches (sanity check, PT.19).

Usage:  python -m cricinsights.entrypoints.cli.pressure_bands [folder-with-cricsheet-json]
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from cricinsights.bootstrap import build_container
from cricinsights.config import REPO_ROOT, Settings

DEFAULT_FOLDER = REPO_ROOT / "backend" / "tests" / "fixtures" / "cricsheet"
MATCH_FILES = "1*.json"  # Cricsheet match ids; skips manifest.json


def band_counts(folder: Path = DEFAULT_FOLDER) -> tuple[Counter[str], list[str], int]:
    """Readings per band over every legal ball of every match, band order, match count."""
    counts: Counter[str] = Counter()
    order: list[str] = []
    files = sorted(folder.glob(MATCH_FILES))
    for path in files:
        c = build_container(Settings(match_file=path))
        for event in c.replay_events:
            c.ingest(event)
        pressure = c.get_pressure(c.record.match.id)
        assert pressure is not None
        order = [b.name for b in pressure.bands]
        counts.update(p.band for innings in pressure.innings for p in innings.points)
    return counts, order, len(files)


def main(argv: list[str]) -> int:
    folder = Path(argv[1]) if len(argv) > 1 else DEFAULT_FOLDER
    counts, order, matches = band_counts(folder)
    total = sum(counts.values())
    print(f"{matches} matches, {total} legal balls")
    for band in order:
        share = counts[band] / total if total else 0.0
        print(f"  {band:<9} {counts[band]:>6}  {share:6.1%}  {'#' * round(share * 50)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
