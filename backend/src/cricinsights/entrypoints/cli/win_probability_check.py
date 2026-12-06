"""Score the win probability formula on Cricsheet matches (PT.21).

Brier score = mean of (predicted chance of the side batting first - actual result)^2 over
every reading after a legal ball. 0.25 is the always-50% baseline; lower is better.

Usage:  python -m cricinsights.entrypoints.cli.win_probability_check [folder]
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from cricinsights.application.timeline import load_timeline
from cricinsights.application.win_series import win_points
from cricinsights.bootstrap import build_container
from cricinsights.config import Settings
from cricinsights.domain.win_probability.model import FormatParams
from cricinsights.entrypoints.cli.pressure_bands import DEFAULT_FOLDER, MATCH_FILES

BASELINE_BRIER = 0.25
PERCENT = 100


@dataclass(frozen=True, slots=True)
class MatchScore:
    name: str
    first_team_won: bool
    final_pct: float
    squared_errors: tuple[float, ...]


def score_matches(
    folder: Path = DEFAULT_FOLDER, params: FormatParams | None = None
) -> list[MatchScore]:
    """One entry per decided match (ties and no-results are skipped)."""
    scores = []
    for path in sorted(folder.glob(MATCH_FILES)):
        c = build_container(Settings(match_file=path))
        for event in c.replay_events:
            c.ingest(event)
        loaded = load_timeline(c.catalog, c.store, c.record.match.id, c.max_legal_balls)
        assert loaded is not None
        record, timeline = loaded
        if len(timeline.states) < 2 or timeline.states[1].target is None:
            continue
        chase = timeline.states[1]
        assert chase.target is not None
        if chase.runs == chase.target - 1 and chase.legal_balls == chase.max_legal_balls:
            continue  # tie
        first_won = chase.runs < chase.target
        p = params or c.get_win_probability.config_params(record.match.format.value)
        points = win_points(record, timeline, p)[1:]  # skip the fixed pre-match 50%
        outcome = 1.0 if first_won else 0.0
        errors = tuple((pt.first_team_pct / PERCENT - outcome) ** 2 for pt in points)
        scores.append(MatchScore(path.stem, first_won, points[-1].first_team_pct, errors))
    return scores


def brier(scores: list[MatchScore]) -> float:
    errors = [e for s in scores for e in s.squared_errors]
    return sum(errors) / len(errors)


def main(argv: list[str]) -> int:
    folder = Path(argv[1]) if len(argv) > 1 else DEFAULT_FOLDER
    scores = score_matches(folder)
    for s in scores:
        verdict = "ok" if (s.final_pct > 50) == s.first_team_won else "WRONG"
        won = f"{s.first_team_won!s:<5}"
        print(f"  {s.name}  first side won: {won}  final {s.final_pct:5.1f}%  {verdict}")
    score = f"Brier {brier(scores):.4f} (always-50% baseline {BASELINE_BRIER})"
    print(f"{len(scores)} decided matches, {score}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
