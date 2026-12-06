"""Rebuild a match from its event log with the pure reducer (deterministic, ADR 0002/0004).

Shared by the read use cases. Produces the final state of every innings that has
started and one feed item per delivery (with an end-of-over summary where an over ends).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from uuid import UUID

from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import BallOut, OverEndOut
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.domain.models.ball import Ball
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.scoring.scorecard import dismissal_text
from cricinsights.domain.scoring.state_reducer import apply
from cricinsights.domain.values.overs import BALLS_PER_OVER


@dataclass(frozen=True, slots=True)
class Timeline:
    states: tuple[InningsState, ...]
    balls: tuple[BallOut, ...]
    last_seq: int
    # Every effective delivery with the innings state right after it (Pressure Index fold).
    deliveries: tuple[tuple[Ball, InningsState], ...] = ()


def effective_events(events: Iterable[BallEvent]) -> list[BallEvent]:
    """Latest version of each delivery, placed (and numbered) where it was first seen.

    A correction keeps the ``seq`` of the delivery it replaces, so the innings replays
    in the order the balls were bowled.
    """
    first_seq: dict[tuple[str, str], int] = {}
    latest: dict[tuple[str, str], BallEvent] = {}
    for e in events:
        key = (e.provider, e.provider_event_id)
        first_seq.setdefault(key, e.seq)
        if key not in latest or e.version > latest[key].version:
            latest[key] = e
    ordered = sorted(latest.items(), key=lambda item: first_seq[item[0]])
    return [
        e if e.seq == first_seq[key] else e.model_copy(update={"seq": first_seq[key]})
        for key, e in ordered
    ]


def build_timeline(
    record: MatchRecord, events: Iterable[BallEvent], max_legal_balls: int
) -> Timeline:
    names = record.names
    states: list[InningsState] = []
    items: list[BallOut] = []
    deliveries: list[tuple[Ball, InningsState]] = []
    stored = list(events)
    last_seq = max((e.seq for e in stored), default=0)
    for event in effective_events(stored):
        if not states or states[-1].innings_no != event.innings_no:
            states.append(_start_innings(record, event.innings_no, states, max_legal_balls))
        ball = event.to_domain()
        state = apply(states[-1], ball)
        states[-1] = state
        deliveries.append((ball, state))
        items.append(_ball_item(event.seq, ball, state, names))
    return Timeline(tuple(states), tuple(items), last_seq, tuple(deliveries))


def _start_innings(
    record: MatchRecord, innings_no: int, previous: list[InningsState], max_legal_balls: int
) -> InningsState:
    plan = record.plan_for(innings_no)
    if plan is None:
        raise ValueError(f"match {record.match.id} has no innings {innings_no}")
    target = plan.target
    if target is None and innings_no == 2 and previous:
        target = previous[0].runs + 1
    return InningsState(
        innings_no=innings_no,
        batting_team_id=plan.batting_team_id,
        bowling_team_id=plan.bowling_team_id,
        max_legal_balls=max_legal_balls,
        target=target,
    )


def _ball_item(seq: int, ball: Ball, state: InningsState, names: Mapping[str, str]) -> BallOut:
    over = state.overs[-1]
    over_done = ball.is_legal and over.legal_balls == BALLS_PER_OVER
    ball_number = over.legal_balls if ball.is_legal else over.legal_balls + 1
    counted_wicket = ball.wicket is not None and ball.wicket.kind.counts_as_wicket
    return BallOut(
        seq=seq,
        innings_no=ball.innings_no,
        over_no=ball.over_no,
        label=f"{ball.over_no}.{min(ball_number, BALLS_PER_OVER)}",
        bowler=names.get(ball.bowler_id, ball.bowler_id),
        batter=names.get(ball.striker_id, ball.striker_id),
        bowler_id=ball.bowler_id,
        batter_id=ball.striker_id,
        chip=state.this_over[-1],
        runs=ball.total_runs,
        is_four=ball.is_boundary and ball.runs_bat == 4,
        is_six=ball.is_boundary and ball.runs_bat == 6,
        is_wicket=counted_wicket,
        is_extra=ball.extras.total > 0,
        text=commentary(ball, state, names),
        score=str(state.score),
        end_of_over=_over_end(state, names) if over_done else None,
        placed=ball.placement is not None,
    )


def commentary(ball: Ball, state: InningsState, names: Mapping[str, str]) -> str:
    """Generated text when the feed has none: ``Rashid Khan to V Kohli, FOUR``."""
    if ball.commentary:
        return ball.commentary
    e = ball.extras
    if e.wides:
        outcome = "wide" if e.wides == 1 else f"{e.wides} wides"
    elif e.noballs:
        ran = ball.runs_bat + e.byes + e.legbyes
        outcome = "no ball" if ran == 0 else f"no ball, {_runs_text(ball)}"
    elif e.byes:
        outcome = f"{e.byes} bye{'s' if e.byes > 1 else ''}"
    elif e.legbyes:
        outcome = f"{e.legbyes} leg bye{'s' if e.legbyes > 1 else ''}"
    else:
        outcome = _runs_text(ball)
    if e.penalty:
        outcome += f", {e.penalty} penalty runs"
    bowler = names.get(ball.bowler_id, ball.bowler_id)
    batter = names.get(ball.striker_id, ball.striker_id)
    text = f"{bowler} to {batter}, {outcome}"
    if ball.wicket is not None:
        out_id = ball.wicket.player_out_id
        out_batter = state.batter(out_id)
        how = dismissal_text(out_batter.dismissal if out_batter else None, names)
        out_name = names.get(out_id, out_id)
        if ball.wicket.kind.counts_as_wicket:
            text += f". OUT! {out_name} {how}"
        else:
            text += f". {out_name} {how}"
    return text


def _runs_text(ball: Ball) -> str:
    runs = ball.runs_bat + ball.extras.byes + ball.extras.legbyes
    if ball.is_boundary:
        return "FOUR" if ball.runs_bat == 4 else "SIX"
    if runs == 0:
        return "no run"
    return f"{runs} run{'s' if runs > 1 else ''}"


def _over_end(state: InningsState, names: Mapping[str, str]) -> OverEndOut:
    over = state.overs[-1]
    at_crease = [
        b
        for pid in (state.striker_id, state.non_striker_id)
        if pid is not None and (b := state.batter(pid)) is not None
    ]
    batters = " · ".join(
        f"{names.get(b.player_id, b.player_id)} {b.runs} ({b.balls})" for b in at_crease
    )
    bowler_text = ""
    if over.bowler_ids:
        last = state.bowler(over.bowler_ids[-1])
        if last is not None:
            bowler_text = (
                f"{names.get(last.player_id, last.player_id)} "
                f"{last.overs}-{last.maidens}-{last.runs}-{last.wickets}"
            )
    return OverEndOut(
        over=over.over_no + 1,
        runs=over.runs,
        wickets=over.wickets,
        score=str(state.score),
        batters=batters,
        bowler=bowler_text,
    )


def load_timeline(
    catalog: MatchCatalogPort, store: EventStorePort, match_id: str, max_legal_balls: int
) -> tuple[MatchRecord, Timeline] | None:
    """The match record and its rebuilt timeline, or ``None`` for an unknown match id."""
    record = catalog.get(match_id)
    if record is None:
        return None
    events = store.list(UUID(record.match.id))
    return record, build_timeline(record, events, max_legal_balls)
