"""Partnerships (B5): runs, balls, rate and each batter's share, for split bars."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.values.run_rate import RunRate

_ONE_PLACE = Decimal("0.1")


@dataclass(frozen=True, slots=True)
class PartnershipBatter:
    player_id: str
    runs: int
    balls: int
    share_pct: Decimal  # share of the pair's runs off the bat; the two shares sum to 100


@dataclass(frozen=True, slots=True)
class PartnershipView:
    wicket_number: int
    runs: int
    balls: int
    run_rate: RunRate
    extras: int
    batter_a: PartnershipBatter
    batter_b: PartnershipBatter
    is_unbroken: bool


def build_partnerships(state: InningsState) -> tuple[PartnershipView, ...]:
    views = []
    for p in state.partnerships:
        a_share, b_share = _shares(p.batter_a_runs, p.batter_b_runs)
        views.append(
            PartnershipView(
                wicket_number=p.wicket_number,
                runs=p.runs,
                balls=p.balls,
                run_rate=RunRate.of(p.runs, p.balls),
                extras=p.extras,
                batter_a=PartnershipBatter(
                    p.batter_a_id, p.batter_a_runs, p.batter_a_balls, a_share
                ),
                batter_b=PartnershipBatter(
                    p.batter_b_id, p.batter_b_runs, p.batter_b_balls, b_share
                ),
                is_unbroken=p.is_unbroken,
            )
        )
    return tuple(views)


def _shares(a_runs: int, b_runs: int) -> tuple[Decimal, Decimal]:
    """Percent split of runs off the bat. An even split when neither batter has scored."""
    total = a_runs + b_runs
    if total == 0:
        half = Decimal(50).quantize(_ONE_PLACE)
        return half, half
    a = (Decimal(a_runs * 100) / Decimal(total)).quantize(_ONE_PLACE, rounding=ROUND_HALF_UP)
    return a, Decimal(100).quantize(_ONE_PLACE) - a
