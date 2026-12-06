"""Whole-match win probability series (B12) from a rebuilt timeline. Pure."""

from __future__ import annotations

from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import WinPointOut
from cricinsights.application.timeline import Timeline
from cricinsights.domain.values.overs import Overs
from cricinsights.domain.win_probability.model import FormatParams, batting_side_chance

PERCENT = 100
PCT_DIGITS = 1


def first_batting_ids(record: MatchRecord) -> tuple[str, str]:
    """(side batting first, side bowling first)."""
    plan = record.plan_for(1)
    if plan is None:
        raise ValueError(f"match {record.match.id} has no first innings")
    return plan.batting_team_id, plan.bowling_team_id


def win_points(record: MatchRecord, timeline: Timeline, params: FormatParams) -> list[WinPointOut]:
    """Pre-match 50%, then one point after every legal ball and after the last delivery
    of each innings (a winning wide or no-ball still settles the match)."""
    first_id, _ = first_batting_ids(record)
    points = [WinPointOut(seq=0, innings_no=1, match_ball=0, overs="0.0", first_team_pct=50.0)]
    deliveries = timeline.deliveries
    offset = 0  # legal balls in completed innings, so the x axis runs across the match
    for i, (ball, state) in enumerate(deliveries):
        innings_ends = (
            i + 1 == len(deliveries) or deliveries[i + 1][0].innings_no != ball.innings_no
        )
        if ball.is_legal or innings_ends:
            chance = batting_side_chance(state, params)
            first = chance if state.batting_team_id == first_id else 1 - chance
            points.append(
                WinPointOut(
                    seq=ball.seq,
                    innings_no=state.innings_no,
                    match_ball=offset + state.legal_balls,
                    overs=str(Overs(state.legal_balls)),
                    first_team_pct=round(first * PERCENT, PCT_DIGITS),
                )
            )
        if innings_ends:
            offset += state.legal_balls
    return points
