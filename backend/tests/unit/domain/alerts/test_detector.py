"""PT.26: which alerts each delivery triggers (config/alerts.yaml)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from cricinsights.config import (
    REPO_ROOT,
    load_alert_config,
    load_pressure_config,
)
from cricinsights.domain.alerts.detector import (
    Alert,
    AlertConfig,
    AlertKind,
    AlertTemplate,
    ball_alerts,
    pressure_alert,
)
from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.models.ball import Ball, Wicket, WicketKind
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.pressure.pressure_index import PressureReading, innings_pressure
from cricinsights.domain.scoring.state_reducer import apply

CONFIG = load_alert_config(REPO_ROOT / "config")
PRESSURE = load_pressure_config(REPO_ROOT / "config")
NAMES = {"p1": "Kohli", "p2": "Salt", "p3": "Patidar", "b1": "Rashid", "f1": "Gill"}


def play(codes: str) -> list[tuple[Alert, ...]]:
    """Codes: 0/2/4/6 runs to p1 (4, 6 are boundaries); W = striker caught f1 b b1.

    The striker never changes ends (only even runs); b1 bowls everything.
    """
    state = InningsState(1, "A", "B", max_legal_balls=120)
    before: InningsState | None = None
    striker, next_in = "p1", 3
    out: list[tuple[Alert, ...]] = []
    for seq, code in enumerate(codes, start=1):
        wicket = Wicket(WicketKind.CAUGHT, striker, ("f1",)) if code == "W" else None
        runs = int(code) if code.isdigit() else 0
        ball = Ball(
            seq, 1, (seq - 1) // 6, (seq - 1) % 6 + 1, "b1", striker, "p2",
            runs_bat=runs, is_boundary=code in "46", wicket=wicket,
        )  # fmt: skip
        state = apply(state, ball)
        out.append(ball_alerts(before, ball, state, NAMES, CONFIG))
        before = state
        if wicket is not None:
            striker, next_in = f"p{next_in}", next_in + 1
    return out


def kinds(alerts: tuple[Alert, ...]) -> list[AlertKind]:
    return [a.kind for a in alerts]


def test_ordinary_balls_raise_no_alerts() -> None:
    assert all(a == () for a in play("0202"))


def test_four_and_six_alert_with_score() -> None:
    four, six = play("46")
    assert kinds(four) == [AlertKind.FOUR] and kinds(six) == [AlertKind.SIX]
    assert four[0].title == "Four"
    assert four[0].text == "Kohli hits Rashid for four. Score 4/0"
    assert six[0].text == "Kohli hits Rashid for six. Score 10/0"


def test_wicket_alert_names_dismissal_and_figures() -> None:
    alerts = play("40W")[-1]
    assert kinds(alerts) == [AlertKind.WICKET]
    assert alerts[0].title == "Wicket!"
    assert alerts[0].text == "Kohli c Gill b Rashid 4 (3). Score 4/1"


def test_fifty_fires_only_on_the_ball_that_crosses_it() -> None:
    # 12 fours = 48, then a 2 reaches exactly 50, then another four (54) must not re-fire.
    alerts = play("4" * 12 + "24")
    assert [kinds(a) for a in alerts[:12]] == [[AlertKind.FOUR]] * 12
    assert kinds(alerts[12]) == [AlertKind.FIFTY]
    assert alerts[12][0].title == "Fifty for Kohli"
    assert alerts[12][0].text == "Kohli reaches 50 off 13 balls"
    assert kinds(alerts[13]) == [AlertKind.FOUR]


def test_six_that_crosses_fifty_raises_both() -> None:
    alerts = play("4" * 12 + "6")  # 48 -> 54
    assert kinds(alerts[-1]) == [AlertKind.SIX, AlertKind.FIFTY]


def test_hundred() -> None:
    alerts = play("6" * 16 + "4")  # 96 -> 100; fifty fell on the 9th six (48 -> 54)
    assert kinds(alerts[8]) == [AlertKind.SIX, AlertKind.FIFTY]
    assert kinds(alerts[-1]) == [AlertKind.FOUR, AlertKind.HUNDRED]
    assert alerts[-1][1].text == "Kohli reaches 100 off 17 balls"


def test_five_for_only_on_the_fifth_wicket() -> None:
    alerts = play("WWWWWW")
    assert [kinds(a) for a in alerts[:4]] == [[AlertKind.WICKET]] * 4
    assert kinds(alerts[4]) == [AlertKind.WICKET, AlertKind.FIVE_FOR]
    assert alerts[4][1].title == "Five-for: Rashid"
    assert alerts[4][1].text == "Rashid has 5/0"
    assert kinds(alerts[5]) == [AlertKind.WICKET]


def test_run_out_of_non_striker_names_the_batter_out() -> None:
    state = InningsState(1, "A", "B", max_legal_balls=120)
    ball = Ball(
        1, 1, 0, 1, "b1", "p1", "p2", runs_bat=1, wicket=Wicket(WicketKind.RUN_OUT, "p2", ("f1",))
    )
    alerts = ball_alerts(None, ball, apply(state, ball), NAMES, CONFIG)
    assert alerts[0].text == "Salt run out (Gill) 0 (0). Score 1/1"


def test_retirement_is_not_a_wicket_alert() -> None:
    state = InningsState(1, "A", "B", max_legal_balls=120)
    ball = Ball(1, 1, 0, 1, "b1", "p1", "p2", wicket=Wicket(WicketKind.RETIRED_HURT, "p1"))
    assert ball_alerts(None, ball, apply(state, ball), NAMES, CONFIG) == ()


# --- pressure ----------------------------------------------------------------------


def reading(band: str) -> PressureReading:
    state = InningsState(1, "A", "B", max_legal_balls=120)
    ball = Ball(1, 1, 0, 1, "b1", "p1", "p2")
    first = innings_pressure([(ball, apply(state, ball))], PRESSURE, PRESSURE.par_rate("T20"))[0]
    return replace(first, band=band, pi=60 if band == "High" else 80)


@pytest.mark.parametrize(
    ("previous", "band", "fires"),
    [
        ("Building", "High", True),
        ("Low", "Extreme", True),
        ("High", "Extreme", True),
        (None, "High", True),
        ("High", "High", False),  # staying in High
        ("Extreme", "High", False),  # easing off is not a spike
        ("Low", "Building", False),  # Building is not an alert band
    ],
)
def test_pressure_alert_on_entering_high_or_extreme(
    previous: str | None, band: str, fires: bool
) -> None:
    alert = pressure_alert(previous, reading(band), PRESSURE, CONFIG)
    assert (alert is not None) is fires
    if alert is not None:
        assert alert.kind is AlertKind.PRESSURE
        assert alert.title == f"Pressure {band}"
        assert alert.text.startswith(f"Pressure {band}: ")


# --- config ------------------------------------------------------------------------


def test_config_loads_thresholds() -> None:
    assert (CONFIG.version, CONFIG.fifty, CONFIG.hundred, CONFIG.five_for) == (
        "alerts_v1",
        50,
        100,
        5,
    )
    assert CONFIG.pressure_bands == {"High", "Extreme"}
    assert set(CONFIG.templates) == set(AlertKind)


def _config(**overrides: object) -> AlertConfig:
    base: dict[str, object] = {
        "version": "t",
        "fifty": 50,
        "hundred": 100,
        "five_for": 5,
        "pressure_bands": frozenset({"High"}),
        "templates": {k: AlertTemplate("t", "t") for k in AlertKind},
    }
    return AlertConfig(**(base | overrides))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "overrides",
    [
        {"fifty": 0},
        {"fifty": 100, "hundred": 50},
        {"five_for": 0},
        {"templates": {AlertKind.FOUR: AlertTemplate("t", "t")}},
    ],
)
def test_invalid_config_is_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidConfigError):
        _config(**overrides)


def test_unknown_message_kind_is_rejected(tmp_path: Path) -> None:
    text = (REPO_ROOT / "config" / "alerts.yaml").read_text(encoding="utf-8")
    (tmp_path / "alerts.yaml").write_text(
        text + '  hattrick: { title: "x", text: "y" }\n', encoding="utf-8"
    )
    with pytest.raises(InvalidConfigError, match="hattrick"):
        load_alert_config(tmp_path)
