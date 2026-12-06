"""``apply(state, ball) -> state``: the single function that turns a delivery into new state.

Pure and deterministic: replaying the same balls from the same starting state always
produces an identical ``InningsState``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace

from cricinsights.domain.errors import InvalidStateError
from cricinsights.domain.models.ball import Ball, Wicket
from cricinsights.domain.models.innings import (
    BatterInnings,
    BowlerFigures,
    Dismissal,
    ExtrasTotals,
    FallOfWicket,
    InningsState,
    OverSummary,
    Partnership,
)
from cricinsights.domain.values.overs import BALLS_PER_OVER, Overs
from cricinsights.domain.values.score import MAX_WICKETS


def apply(state: InningsState, ball: Ball) -> InningsState:
    """Return the innings state after ``ball``. ``state`` itself is never changed."""
    _check_can_apply(state, ball)

    batters = _bring_batters_in(state.batters, ball)
    batters = _update_striker(batters, ball)
    bowlers = _update_bowler(state.bowlers, ball)
    partnerships = _update_partnership(state.partnerships, batters, ball, state.wickets)
    overs, over_completed = _update_overs(state.overs, ball)
    this_over = _update_this_over(state, ball)

    runs = state.runs + ball.total_runs
    legal_balls = state.legal_balls + int(ball.is_legal)
    wickets = state.wickets
    fall_of_wickets = state.fall_of_wickets

    if over_completed:
        bowlers = _credit_maiden(bowlers, overs[-1])

    if ball.wicket is not None:
        batters = _dismiss(batters, ball, ball.wicket)
        partnerships = _close_partnership(partnerships)
        if ball.wicket.kind.counts_as_wicket:
            wickets += 1
            fall_of_wickets = (
                *fall_of_wickets,
                FallOfWicket(
                    wicket_number=wickets,
                    runs=runs,
                    player_out_id=ball.wicket.player_out_id,
                    overs=Overs(legal_balls),
                    seq=ball.seq,
                ),
            )

    striker_id, non_striker_id = _next_ends(ball, over_completed)

    return replace(
        state,
        runs=runs,
        wickets=wickets,
        legal_balls=legal_balls,
        extras=_add_extras(state.extras, ball),
        batters=batters,
        bowlers=bowlers,
        fall_of_wickets=fall_of_wickets,
        partnerships=partnerships,
        overs=overs,
        striker_id=striker_id,
        non_striker_id=non_striker_id,
        bowler_id=ball.bowler_id,
        this_over=this_over,
        last_seq=ball.seq,
    )


def over_chip(ball: Ball) -> str:
    """Label for the "This over" strip: ``•``, ``1``-``6``, ``W``, ``wd``, ``nb``, ``lb``, ``b``."""
    extras = ball.extras
    if ball.wicket is not None and ball.wicket.kind.counts_as_wicket:
        return "W"
    if extras.wides:
        return "wd" if extras.wides == 1 else f"{extras.wides}wd"
    if extras.noballs:
        ran = ball.runs_bat + extras.byes + extras.legbyes
        return "nb" if ran == 0 else f"{ran}nb"
    if extras.byes:
        return f"{extras.byes}b"
    if extras.legbyes:
        return f"{extras.legbyes}lb"
    if ball.runs_bat == 0 and extras.penalty == 0:
        return "•"
    return str(ball.total_runs)


# --- validation ------------------------------------------------------------------


def _check_can_apply(state: InningsState, ball: Ball) -> None:
    if ball.innings_no != state.innings_no:
        raise InvalidStateError(
            f"ball is for innings {ball.innings_no}, state is innings {state.innings_no}"
        )
    if ball.seq <= state.last_seq:
        raise InvalidStateError(f"seq {ball.seq} is not after last applied seq {state.last_seq}")
    if state.wickets == MAX_WICKETS:
        raise InvalidStateError("the batting side is all out")
    if state.target is not None and state.runs >= state.target:
        raise InvalidStateError("the target has already been reached")
    # No check on balls remaining: umpires occasionally miscount an over (5 or 7 balls),
    # and the record of what was actually bowled must still be applied.
    for player_id in (ball.striker_id, ball.non_striker_id):
        batter = state.batter(player_id)
        if batter is not None and batter.is_out:
            raise InvalidStateError(f"batter {player_id} is already out")
    if ball.bowler_id in {b.player_id for b in state.batters}:
        raise InvalidStateError(f"{ball.bowler_id} is batting and cannot bowl")


# --- batters ---------------------------------------------------------------------


def _bring_batters_in(batters: tuple[BatterInnings, ...], ball: Ball) -> tuple[BatterInnings, ...]:
    """Add new batters in arrival order; a retired-hurt batter returning resumes their innings."""
    result = list(batters)
    for player_id in (ball.striker_id, ball.non_striker_id):
        index = _index_of(result, player_id)
        if index is None:
            result.append(BatterInnings(player_id))
        elif result[index].dismissal is not None:
            result[index] = replace(result[index], dismissal=None)
    return tuple(result)


def _update_striker(batters: tuple[BatterInnings, ...], ball: Ball) -> tuple[BatterInnings, ...]:
    def update(b: BatterInnings) -> BatterInnings:
        return replace(
            b,
            runs=b.runs + ball.runs_bat,
            balls=b.balls + int(ball.faced_by_striker),
            fours=b.fours + int(ball.is_boundary and ball.runs_bat == 4),
            sixes=b.sixes + int(ball.is_boundary and ball.runs_bat == 6),
        )

    return _replace_where(batters, ball.striker_id, update)


def _dismiss(
    batters: tuple[BatterInnings, ...], ball: Ball, wicket: Wicket
) -> tuple[BatterInnings, ...]:
    dismissal = Dismissal(
        kind=wicket.kind,
        bowler_id=ball.bowler_id if wicket.kind.credited_to_bowler else None,
        fielder_ids=wicket.fielder_ids,
    )
    return _replace_where(batters, wicket.player_out_id, lambda b: replace(b, dismissal=dismissal))


def _next_ends(ball: Ball, over_completed: bool) -> tuple[str | None, str | None]:
    """Who faces next: swap on an odd number of runs run, swap again at the end of an over."""
    striker: str | None = ball.striker_id
    non_striker: str | None = ball.non_striker_id
    if ball.runs_run % 2 == 1:
        striker, non_striker = non_striker, striker
    if over_completed:
        striker, non_striker = non_striker, striker
    if ball.wicket is not None:
        out = ball.wicket.player_out_id
        striker = None if striker == out else striker
        non_striker = None if non_striker == out else non_striker
    return striker, non_striker


# --- bowlers ---------------------------------------------------------------------


def _update_bowler(bowlers: tuple[BowlerFigures, ...], ball: Ball) -> tuple[BowlerFigures, ...]:
    if _index_of(bowlers, ball.bowler_id) is None:
        bowlers = (*bowlers, BowlerFigures(ball.bowler_id))
    credited = ball.wicket is not None and ball.wicket.kind.credited_to_bowler

    def update(b: BowlerFigures) -> BowlerFigures:
        return replace(
            b,
            legal_balls=b.legal_balls + int(ball.is_legal),
            runs=b.runs + ball.bowler_runs,
            wickets=b.wickets + int(credited),
            dots=b.dots + int(ball.is_legal and ball.bowler_runs == 0),
            wides=b.wides + int(ball.extras.wides > 0),
            noballs=b.noballs + int(ball.extras.noballs > 0),
        )

    return _replace_where(bowlers, ball.bowler_id, update)


def _credit_maiden(
    bowlers: tuple[BowlerFigures, ...], over: OverSummary
) -> tuple[BowlerFigures, ...]:
    """A maiden: one bowler bowls the whole over and concedes nothing (byes don't count)."""
    if len(over.bowler_ids) != 1 or over.bowler_runs != 0:
        return bowlers
    return _replace_where(bowlers, over.bowler_ids[0], lambda b: replace(b, maidens=b.maidens + 1))


# --- partnerships ------------------------------------------------------------------


def _update_partnership(
    partnerships: tuple[Partnership, ...],
    batters: tuple[BatterInnings, ...],
    ball: Ball,
    wickets_before: int,
) -> tuple[Partnership, ...]:
    pair = {ball.striker_id, ball.non_striker_id}
    current = partnerships[-1] if partnerships and partnerships[-1].is_unbroken else None
    if current is None or {current.batter_a_id, current.batter_b_id} != pair:
        if current is not None:
            partnerships = _close_partnership(partnerships)
        first, second = sorted(pair, key=lambda pid: _arrival(batters, pid))
        partnerships = (*partnerships, Partnership(wickets_before + 1, first, second))
        current = partnerships[-1]

    faced = int(ball.faced_by_striker)
    if current.batter_a_id == ball.striker_id:
        current = replace(
            current,
            batter_a_runs=current.batter_a_runs + ball.runs_bat,
            batter_a_balls=current.batter_a_balls + faced,
        )
    else:
        current = replace(
            current,
            batter_b_runs=current.batter_b_runs + ball.runs_bat,
            batter_b_balls=current.batter_b_balls + faced,
        )
    current = replace(
        current,
        runs=current.runs + ball.total_runs,
        extras=current.extras + ball.extras.total,
    )
    return (*partnerships[:-1], current)


def _close_partnership(partnerships: tuple[Partnership, ...]) -> tuple[Partnership, ...]:
    if not partnerships or not partnerships[-1].is_unbroken:
        return partnerships
    return (*partnerships[:-1], replace(partnerships[-1], is_unbroken=False))


# --- overs and extras ---------------------------------------------------------------


def _update_overs(
    overs: tuple[OverSummary, ...], ball: Ball
) -> tuple[tuple[OverSummary, ...], bool]:
    """Add the ball to its over. Returns the overs and whether this ball completed the over."""
    if overs and overs[-1].over_no == ball.over_no:
        previous, current = overs[:-1], overs[-1]
    elif overs and overs[-1].over_no > ball.over_no:
        raise InvalidStateError(f"over {ball.over_no} arrived after over {overs[-1].over_no}")
    else:
        previous, current = overs, OverSummary(ball.over_no)

    bowler_ids = current.bowler_ids
    if ball.bowler_id not in bowler_ids:
        bowler_ids = (*bowler_ids, ball.bowler_id)
    counted_wicket = ball.wicket is not None and ball.wicket.kind.counts_as_wicket
    current = replace(
        current,
        runs=current.runs + ball.total_runs,
        wickets=current.wickets + int(counted_wicket),
        legal_balls=current.legal_balls + int(ball.is_legal),
        bowler_runs=current.bowler_runs + ball.bowler_runs,
        bowler_ids=bowler_ids,
    )
    completed = ball.is_legal and current.legal_balls == BALLS_PER_OVER
    return (*previous, current), completed


def _update_this_over(state: InningsState, ball: Ball) -> tuple[str, ...]:
    same_over = bool(state.overs) and state.overs[-1].over_no == ball.over_no
    chips = state.this_over if same_over else ()
    return (*chips, over_chip(ball))


def _add_extras(totals: ExtrasTotals, ball: Ball) -> ExtrasTotals:
    e = ball.extras
    return ExtrasTotals(
        byes=totals.byes + e.byes,
        legbyes=totals.legbyes + e.legbyes,
        wides=totals.wides + e.wides,
        noballs=totals.noballs + e.noballs,
        penalty=totals.penalty + e.penalty,
    )


# --- tuple helpers -------------------------------------------------------------------


def _index_of(items: Sequence[BatterInnings | BowlerFigures], player_id: str) -> int | None:
    return next((i for i, item in enumerate(items) if item.player_id == player_id), None)


def _arrival(batters: tuple[BatterInnings, ...], player_id: str) -> int:
    index = _index_of(batters, player_id)
    return len(batters) if index is None else index


def _replace_where[T: (BatterInnings, BowlerFigures)](
    items: tuple[T, ...], player_id: str, update: Callable[[T], T]
) -> tuple[T, ...]:
    return tuple(update(item) if item.player_id == player_id else item for item in items)
