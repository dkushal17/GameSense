"""Full innings scorecard (B4): batting, bowling, extras, fall of wickets, yet to bat."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from cricinsights.domain.models.ball import WicketKind
from cricinsights.domain.models.innings import BatterInnings, Dismissal, InningsState
from cricinsights.domain.values.overs import Overs
from cricinsights.domain.values.run_rate import RunRate
from cricinsights.domain.values.score import Score

_TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class BattingRow:
    player_id: str
    name: str
    dismissal: str
    is_out: bool
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: Decimal | None


@dataclass(frozen=True, slots=True)
class BowlingRow:
    player_id: str
    name: str
    overs: Overs
    maidens: int
    runs: int
    wickets: int
    economy: RunRate
    dots: int
    wides: int
    noballs: int


@dataclass(frozen=True, slots=True)
class ExtrasRow:
    byes: int
    legbyes: int
    wides: int
    noballs: int
    penalty: int
    total: int


@dataclass(frozen=True, slots=True)
class FallOfWicketRow:
    wicket_number: int
    runs: int
    player_id: str
    name: str
    overs: Overs

    def __str__(self) -> str:
        return f"{self.runs}-{self.wicket_number} ({self.name}, {self.overs} ov)"


@dataclass(frozen=True, slots=True)
class Scorecard:
    innings_no: int
    batting_team_id: str
    bowling_team_id: str
    total: Score
    overs: Overs
    run_rate: RunRate
    batting: tuple[BattingRow, ...]
    yet_to_bat: tuple[str, ...]
    bowling: tuple[BowlingRow, ...]
    extras: ExtrasRow
    fall_of_wickets: tuple[FallOfWicketRow, ...]


def strike_rate(runs: int, balls: int) -> Decimal | None:
    """Runs per 100 balls faced, two decimals; ``None`` before the first ball faced."""
    if balls == 0:
        return None
    return (Decimal(runs * 100) / Decimal(balls)).quantize(_TWO_PLACES, rounding=ROUND_HALF_UP)


def dismissal_text(dismissal: Dismissal | None, names: Mapping[str, str]) -> str:
    """Scorecard notation: ``c Gill b Rashid``, ``run out (Buttler)``, ``not out`` ..."""
    if dismissal is None:
        return "not out"

    def name(player_id: str | None) -> str:
        return "" if player_id is None else names.get(player_id, player_id)

    bowler = name(dismissal.bowler_id)
    fielders = "/".join(name(f) for f in dismissal.fielder_ids)
    match dismissal.kind:
        case WicketKind.BOWLED:
            return f"b {bowler}"
        case WicketKind.CAUGHT:
            return f"c {fielders} b {bowler}" if fielders else f"c b {bowler}"
        case WicketKind.CAUGHT_AND_BOWLED:
            return f"c & b {bowler}"
        case WicketKind.LBW:
            return f"lbw b {bowler}"
        case WicketKind.STUMPED:
            return f"st {fielders} b {bowler}" if fielders else f"st b {bowler}"
        case WicketKind.HIT_WICKET:
            return f"hit wicket b {bowler}"
        case WicketKind.RUN_OUT:
            return f"run out ({fielders})" if fielders else "run out"
        case _:
            return str(dismissal.kind)


def build_scorecard(
    state: InningsState,
    batting_order: Sequence[str],
    names: Mapping[str, str],
) -> Scorecard:
    """Scorecard for one innings. ``batting_order`` is the batting side's XI in order."""

    def name(player_id: str) -> str:
        return names.get(player_id, player_id)

    batted = {b.player_id for b in state.batters}
    return Scorecard(
        innings_no=state.innings_no,
        batting_team_id=state.batting_team_id,
        bowling_team_id=state.bowling_team_id,
        total=state.score,
        overs=state.overs_bowled,
        run_rate=state.current_run_rate,
        batting=tuple(_batting_row(b, names) for b in state.batters),
        yet_to_bat=tuple(pid for pid in batting_order if pid not in batted),
        bowling=tuple(
            BowlingRow(
                player_id=b.player_id,
                name=name(b.player_id),
                overs=b.overs,
                maidens=b.maidens,
                runs=b.runs,
                wickets=b.wickets,
                economy=b.economy,
                dots=b.dots,
                wides=b.wides,
                noballs=b.noballs,
            )
            for b in state.bowlers
        ),
        extras=ExtrasRow(
            byes=state.extras.byes,
            legbyes=state.extras.legbyes,
            wides=state.extras.wides,
            noballs=state.extras.noballs,
            penalty=state.extras.penalty,
            total=state.extras.total,
        ),
        fall_of_wickets=tuple(
            FallOfWicketRow(
                f.wicket_number, f.runs, f.player_out_id, name(f.player_out_id), f.overs
            )
            for f in state.fall_of_wickets
        ),
    )


def _batting_row(batter: BatterInnings, names: Mapping[str, str]) -> BattingRow:
    return BattingRow(
        player_id=batter.player_id,
        name=names.get(batter.player_id, batter.player_id),
        dismissal=dismissal_text(batter.dismissal, names),
        is_out=batter.is_out,
        runs=batter.runs,
        balls=batter.balls,
        fours=batter.fours,
        sixes=batter.sixes,
        strike_rate=strike_rate(batter.runs, batter.balls),
    )
