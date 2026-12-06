"""PT.19 Done Gate: every band occurs meaningfully across the 20 IPL fixture matches (ADR 0006)."""

from __future__ import annotations

import pytest

from cricinsights.entrypoints.cli.pressure_bands import band_counts, main

MIN_SHARE = 0.02  # each band on at least 2% of legal balls
MAX_SHARE = 0.70  # and no band on more than 70%


def test_every_band_occurs_and_none_takes_everything() -> None:
    counts, order, matches = band_counts()
    assert matches == 20
    assert all(counts[band] > 0 for band in order)
    assert max(counts.values()) < sum(counts.values())


def test_all_four_bands_occur_meaningfully() -> None:
    counts, order, matches = band_counts()
    total = sum(counts.values())
    assert matches == 20
    assert order == ["Low", "Building", "High", "Extreme"]
    for band in order:
        assert MIN_SHARE <= counts[band] / total <= MAX_SHARE, (band, counts)


def test_cli_prints_the_distribution(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["pressure_bands"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("20 matches")
    assert all(band in out for band in ("Low", "Building", "High", "Extreme"))
