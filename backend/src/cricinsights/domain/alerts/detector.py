"""Decide the alerts one delivery triggers (B9, ADR 0008).

Compares the innings state before and after the ball; thresholds and wording come from
``config/alerts.yaml``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from cricinsights.domain.errors import InvalidConfigError
from cricinsights.domain.models.ball import Ball
from cricinsights.domain.models.innings import BatterInnings, BowlerFigures, InningsState
from cricinsights.domain.pressure.pressure_index import PressureConfig, PressureReading
from cricinsights.domain.pressure.reasons import describe
from cricinsights.domain.scoring.scorecard import dismissal_text
from cricinsights.domain.values.score import Score

FOUR_RUNS = 4
SIX_RUNS = 6


class AlertKind(StrEnum):
    WICKET = "wicket"
    FOUR = "four"
    SIX = "six"
    FIFTY = "fifty"
    HUNDRED = "hundred"
    FIVE_FOR = "five_for"
    PRESSURE = "pressure"


@dataclass(frozen=True, slots=True)
class Alert:
    kind: AlertKind
    title: str
    text: str


@dataclass(frozen=True, slots=True)
class AlertTemplate:
    """``str.format`` templates; see ``config/alerts.yaml`` for the placeholders."""

    title: str
    text: str


@dataclass(frozen=True, slots=True)
class AlertConfig:
    version: str
    fifty: int
    hundred: int
    five_for: int
    pressure_bands: frozenset[str]
    templates: Mapping[AlertKind, AlertTemplate]

    def __post_init__(self) -> None:
        if not 0 < self.fifty < self.hundred:
            raise InvalidConfigError("alerts: need 0 < fifty < hundred")
        if self.five_for < 1:
            raise InvalidConfigError("alerts: five_for must be at least 1")
        missing = set(AlertKind) - set(self.templates)
        if missing:
            raise InvalidConfigError(f"alerts: no message for {sorted(missing)}")


def _batter(state: InningsState | None, player_id: str) -> BatterInnings | None:
    batters = state.batters if state is not None else ()
    return next((b for b in batters if b.player_id == player_id), None)


def _bowler(state: InningsState | None, player_id: str) -> BowlerFigures | None:
    bowlers = state.bowlers if state is not None else ()
    return next((b for b in bowlers if b.player_id == player_id), None)


def _crossed(before: int, after: int, threshold: int) -> bool:
    return before < threshold <= after


def ball_alerts(
    before: InningsState | None,
    ball: Ball,
    after: InningsState,
    names: Mapping[str, str],
    config: AlertConfig,
) -> tuple[Alert, ...]:
    """Wicket, four, six, fifty, hundred and five-for alerts for ``ball``.

    ``before`` is the innings state before the ball (``None`` for an innings' first ball).
    """

    def name(player_id: str) -> str:
        return names.get(player_id, player_id)

    striker_after = _batter(after, ball.striker_id)
    striker_before = _batter(before, ball.striker_id)
    bowler_after = _bowler(after, ball.bowler_id)
    bowler_before = _bowler(before, ball.bowler_id)
    runs_before = striker_before.runs if striker_before else 0
    runs_after = striker_after.runs if striker_after else 0
    fields: dict[str, object] = {
        "batter": name(ball.striker_id),
        "bowler": name(ball.bowler_id),
        "score": str(Score(after.runs, after.wickets)),
        "runs": runs_after,
        "balls": striker_after.balls if striker_after else 0,
    }

    kinds: list[tuple[AlertKind, dict[str, object]]] = []
    if ball.wicket is not None and ball.wicket.kind.counts_as_wicket:
        out = _batter(after, ball.wicket.player_out_id)
        kinds.append(
            (
                AlertKind.WICKET,
                fields
                | {
                    "batter": name(ball.wicket.player_out_id),
                    "runs": out.runs if out else 0,
                    "balls": out.balls if out else 0,
                    "how": dismissal_text(out.dismissal if out else None, names),
                },
            )
        )
    if ball.is_boundary and ball.runs_bat == FOUR_RUNS:
        kinds.append((AlertKind.FOUR, fields))
    if ball.is_boundary and ball.runs_bat == SIX_RUNS:
        kinds.append((AlertKind.SIX, fields))
    for kind, threshold in ((AlertKind.FIFTY, config.fifty), (AlertKind.HUNDRED, config.hundred)):
        if _crossed(runs_before, runs_after, threshold):
            kinds.append((kind, fields | {"milestone": threshold}))
    wickets_before = bowler_before.wickets if bowler_before else 0
    if bowler_after and _crossed(wickets_before, bowler_after.wickets, config.five_for):
        figures = f"{bowler_after.wickets}/{bowler_after.runs}"
        kinds.append(
            (AlertKind.FIVE_FOR, fields | {"wickets": bowler_after.wickets, "figures": figures})
        )
    return tuple(_render(kind, values, config) for kind, values in kinds)


def pressure_alert(
    previous_band: str | None,
    reading: PressureReading,
    pressure: PressureConfig,
    config: AlertConfig,
) -> Alert | None:
    """An alert when pressure *enters* an alert band (High, Extreme) from a lower band."""
    if reading.band not in config.pressure_bands:
        return None
    order = [b.name for b in pressure.bands.bands]
    if previous_band is not None and order.index(previous_band) >= order.index(reading.band):
        return None
    return _render(
        AlertKind.PRESSURE,
        {"band": reading.band, "pi": reading.pi, "reason": describe(reading, pressure)},
        config,
    )


def _render(kind: AlertKind, values: Mapping[str, object], config: AlertConfig) -> Alert:
    template = config.templates[kind]
    return Alert(kind, template.title.format(**values), template.text.format(**values))
