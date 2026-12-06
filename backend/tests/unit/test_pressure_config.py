"""PT.14: the shipped pressure config loads; broken weights or bands are rejected."""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest
import yaml

from cricinsights.config import REPO_ROOT, load_pressure_config
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.pressure.bands import Band, Bands

CONFIG_DIR = REPO_ROOT / "config"


def shipped() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((CONFIG_DIR / "pressure_v2.yaml").read_text("utf-8"))
    return data


def write(tmp_path: Path, data: dict[str, Any]) -> Path:
    (tmp_path / "pressure_v2.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return tmp_path


def test_shipped_config_matches_the_spec() -> None:
    config = load_pressure_config(CONFIG_DIR)
    assert config.version == "pressure_v2"
    assert config.profile == "default"
    w = config.weights
    assert (w.dots, w.drought, w.rate, w.wickets) == (
        Fraction(1, 4),
        Fraction(1, 4),
        Fraction(7, 20),
        Fraction(3, 20),
    )
    c = config.caps
    assert (c.dots, c.drought, c.rrr_gap, c.par_gap, c.wickets_window, c.wickets_cap) == (
        6,
        18,
        Fraction(6),
        Fraction(4),
        30,
        3,
    )
    assert [(b.name, b.low, b.high) for b in config.bands.bands] == [
        ("Low", 0, 30),
        ("Building", 31, 55),
        ("High", 56, 75),
        ("Extreme", 76, 100),
    ]
    assert config.par_rate("T20") == 8
    assert config.phrases.max_drivers == 2


def test_unknown_format_has_no_par_rate() -> None:
    with pytest.raises(InvalidConfigError, match="ODI"):
        load_pressure_config(CONFIG_DIR).par_rate("ODI")


@pytest.mark.parametrize(
    "weights",
    [
        {"D": 0.25, "B": 0.25, "R": 0.35, "W": 0.2},
        {"D": 0.3, "B": 0.3, "R": 0.3, "W": 0.0},
        {"D": -0.25, "B": 0.75, "R": 0.35, "W": 0.15},
    ],
)
def test_weights_must_sum_to_one_and_be_non_negative(
    tmp_path: Path, weights: dict[str, float]
) -> None:
    data = shipped() | {"weights": weights}
    with pytest.raises(InvalidConfigError, match="weights"):
        load_pressure_config(write(tmp_path, data))


@pytest.mark.parametrize(
    ("bands", "message"),
    [
        ([(0, 30), (32, 55), (56, 75), (76, 100)], "contiguous"),  # gap
        ([(0, 30), (30, 55), (56, 75), (76, 100)], "contiguous"),  # overlap
        ([(1, 30), (31, 55), (56, 75), (76, 100)], "start"),
        ([(0, 30), (31, 55), (56, 75), (76, 99)], "end"),
        ([(0, 30), (31, 20), (21, 100)], "min above max"),
    ],
)
def test_bands_must_cover_0_to_100_contiguously(
    tmp_path: Path, bands: list[tuple[int, int]], message: str
) -> None:
    data = shipped() | {
        "bands": [{"name": f"b{i}", "min": lo, "max": hi} for i, (lo, hi) in enumerate(bands)]
    }
    with pytest.raises(InvalidConfigError, match=message):
        load_pressure_config(write(tmp_path, data))


def test_band_lookup_clamps_and_needs_unique_names() -> None:
    bands = load_pressure_config(CONFIG_DIR).bands
    assert [bands.band_for(v).name for v in (-5, 0, 30, 31, 55, 56, 75, 76, 100, 140)] == [
        "Low",
        "Low",
        "Low",
        "Building",
        "Building",
        "High",
        "High",
        "Extreme",
        "Extreme",
        "Extreme",
    ]
    with pytest.raises(InvalidConfigError, match="unique"):
        Bands((Band("a", 0, 50), Band("a", 51, 100)))
    with pytest.raises(InvalidConfigError, match="at least one"):
        Bands(())


def test_caps_must_be_positive(tmp_path: Path) -> None:
    data = shipped()
    data["caps"]["drought"] = 0
    with pytest.raises(InvalidConfigError, match="caps"):
        load_pressure_config(write(tmp_path, data))


def test_reason_driver_count_must_be_positive(tmp_path: Path) -> None:
    data = shipped()
    data["reasons"]["max_drivers"] = 0
    with pytest.raises(InvalidConfigError, match="max_drivers"):
        load_pressure_config(write(tmp_path, data))


def test_ipl_profile_overrides_only_par_and_caps() -> None:
    config = load_pressure_config(CONFIG_DIR)
    ipl = config.for_series("Indian Premier League, Final")
    assert ipl.profile == "IPL"
    assert ipl.par_rate("T20") == Fraction("10.3")
    assert (ipl.caps.dots, ipl.caps.drought) == (3, 12)
    assert (ipl.caps.rrr_gap, ipl.caps.par_gap, ipl.caps.wickets_window, ipl.caps.wickets_cap) == (
        config.caps.rrr_gap,
        config.caps.par_gap,
        config.caps.wickets_window,
        config.caps.wickets_cap,
    )
    assert (ipl.weights, ipl.bands) == (config.weights, config.bands)
    assert config.for_series("Big Bash League") is config
    assert config.for_series(None) is config


def test_v1_spec_file_still_loads_as_the_default_profile() -> None:
    v1 = load_pressure_config(CONFIG_DIR, "pressure_v1.yaml")
    v2 = load_pressure_config(CONFIG_DIR)
    assert v1.profiles == ()
    assert (v1.weights, v1.caps, v1.bands, v1.par_run_rates) == (
        v2.weights,
        v2.caps,
        v2.bands,
        v2.par_run_rates,
    )


def test_profile_needs_a_prefix_and_positive_caps(tmp_path: Path) -> None:
    data = shipped()
    data["profiles"][0]["series_prefix"] = ""
    with pytest.raises(InvalidConfigError, match="series_prefix"):
        load_pressure_config(write(tmp_path, data))
    data = shipped()
    data["profiles"][0]["caps"]["dots"] = 0
    with pytest.raises(InvalidConfigError, match="caps"):
        load_pressure_config(write(tmp_path, data))
