"""PT.21 Done Gate: the formula beats the 50/50 baseline on the 20 fixture matches."""

from __future__ import annotations

import pytest

from cricinsights.entrypoints.cli.win_probability_check import (
    BASELINE_BRIER,
    brier,
    main,
    score_matches,
)


def test_beats_the_coin_flip_and_ends_on_the_winner() -> None:
    scores = score_matches()
    assert len(scores) == 20
    assert brier(scores) < BASELINE_BRIER
    for s in scores:
        assert s.final_pct == (100.0 if s.first_team_won else 0.0), s.name


def test_cli_prints_the_score(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["win_probability_check"]) == 0
    assert "20 decided matches, Brier 0.18" in capsys.readouterr().out
