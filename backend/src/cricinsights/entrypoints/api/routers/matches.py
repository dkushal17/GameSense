"""REST routes under ``/api/v1``: matches, read models (B1-B12) and replay controls."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from cricinsights.application.dto.read_models import (
    BallsOut,
    ChartsOut,
    DecisionsOut,
    DewImpactOut,
    FieldViewOut,
    InningsReportOut,
    MatchDetailOut,
    MatchSummaryOut,
    PlayerCardOut,
    PressureOut,
    ScorecardOut,
    VenueOut,
    WinProbabilityOut,
)
from cricinsights.application.use_cases.get_fieldview import FieldFilters, OutcomeFilter
from cricinsights.application.use_cases.get_innings_report import (
    InningsNotFoundError,
    ReportNotReadyError,
)
from cricinsights.bootstrap import Container
from cricinsights.entrypoints.api.replay import ReplayController, ReplayError
from cricinsights.entrypoints.api.schemas.replay import ReplayCommand, ReplayStatusOut
from cricinsights.entrypoints.api.ws.messages import HeartbeatMessage, WsMessage

router = APIRouter(prefix="/api/v1", tags=["matches"])


def container(request: Request) -> Container:
    c: Container = request.app.state.container
    return c


def replay_controller(request: Request) -> ReplayController:
    r: ReplayController = request.app.state.replay
    return r


ContainerDep = Annotated[Container, Depends(container)]
ReplayDep = Annotated[ReplayController, Depends(replay_controller)]


def _found[T](value: T | None) -> T:
    if value is None:
        raise HTTPException(status_code=404, detail="match not found")
    return value


@router.get("/matches", response_model=list[MatchSummaryOut])
async def list_matches(c: ContainerDep) -> list[MatchSummaryOut]:
    return c.get_matches()


@router.get("/matches/{match_id}", response_model=MatchDetailOut)
async def get_match(match_id: str, c: ContainerDep) -> MatchDetailOut:
    return _found(c.get_match(match_id))


@router.get("/matches/{match_id}/scorecard", response_model=ScorecardOut)
async def get_scorecard(match_id: str, c: ContainerDep) -> ScorecardOut:
    return _found(c.get_scorecard(match_id))


@router.get("/matches/{match_id}/balls", response_model=BallsOut)
async def get_balls(
    match_id: str,
    c: ContainerDep,
    since_seq: Annotated[int, Query(ge=0)] = 0,
    innings: Annotated[int | None, Query(ge=1, le=4)] = None,
) -> BallsOut:
    return _found(c.get_balls(match_id, since_seq=since_seq, innings_no=innings))


@router.get("/matches/{match_id}/charts", response_model=ChartsOut)
async def get_charts(match_id: str, c: ContainerDep) -> ChartsOut:
    return _found(c.get_charts(match_id))


@router.get("/matches/{match_id}/fieldview", response_model=FieldViewOut)
async def get_fieldview(
    match_id: str,
    c: ContainerDep,
    innings: Annotated[int | None, Query(ge=1, le=4)] = None,
    batter: str | None = None,
    bowler: str | None = None,
    phase: str | None = None,
    outcome: OutcomeFilter = "all",
    from_over: Annotated[int | None, Query(ge=1)] = None,
    to_over: Annotated[int | None, Query(ge=1)] = None,
) -> FieldViewOut:
    """Where each ball went (B7), parsed from match commentary (ADR 0009).

    Defaults to the latest innings; ``phase`` is a name from ``config/phases.yaml``.
    """
    filters = FieldFilters(innings, batter, bowler, phase, outcome, from_over, to_over)
    if phase is not None and phase not in c.get_fieldview.phase_names:
        raise HTTPException(status_code=422, detail=f"unknown phase {phase!r}")
    view = _found(c.get_fieldview(match_id, filters))
    if innings is not None and innings not in view.innings:
        raise HTTPException(status_code=404, detail="innings not found")
    return view


@router.get("/matches/{match_id}/pressure", response_model=PressureOut)
async def get_pressure(
    match_id: str,
    c: ContainerDep,
    innings: Annotated[int | None, Query(ge=1, le=4)] = None,
) -> PressureOut:
    """Pressure Index per legal ball (B8). ``innings`` keeps one innings (404 if not started)."""
    pressure = _found(c.get_pressure(match_id, innings_no=innings))
    if innings is not None and not pressure.innings:
        raise HTTPException(status_code=404, detail="innings not found")
    return pressure


@router.get(
    "/matches/{match_id}/report",
    response_model=InningsReportOut,
    responses={409: {"description": "The innings has not finished yet"}},
)
async def get_report(
    match_id: str,
    c: ContainerDep,
    innings: Annotated[int | None, Query(ge=1, le=4)] = None,
) -> InningsReportOut:
    """Post-innings report (A4, ADR 0011); without ``innings``, the latest finished one."""
    try:
        return _found(c.get_report(match_id, innings_no=innings))
    except InningsNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ReportNotReadyError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.get("/matches/{match_id}/venue", response_model=VenueOut)
async def get_venue(match_id: str, c: ContainerDep) -> VenueOut:
    """Venue overview (A0, ADR 0012): facts and the ground's record before this match."""
    return _found(c.get_venue(match_id))


@router.get("/matches/{match_id}/dew", response_model=DewImpactOut)
async def get_dew_impact(
    match_id: str,
    c: ContainerDep,
    seq: Annotated[int | None, Query(ge=0)] = None,
) -> DewImpactOut:
    """Replay-synchronized explainable dew-risk analysis (PA.11, A0)."""
    return _found(c.get_dew_impact(match_id, at_seq=seq))


@router.get("/matches/{match_id}/decisions", response_model=DecisionsOut)
async def get_decisions(
    match_id: str,
    c: ContainerDep,
    seq: Annotated[int | None, Query(ge=0)] = None,
    ball: Annotated[int | None, Query(ge=0)] = None,
    index: bool = True,
) -> DecisionsOut:
    """Retrospective tactical decisions (A1, ADR 0013) from balls replayed so far.

    ``seq`` looks back to an earlier ball; it never goes past the replay position.
    ``ball`` returns the full explanations for that ball (``0`` is the toss).
    ``index=false`` leaves out the brief list of every decision.
    """
    return _found(c.get_decisions(match_id, at_seq=seq, ball=ball, with_index=index))


@router.get("/players/{player_id}", response_model=PlayerCardOut, tags=["players"])
async def get_player_card(
    player_id: str, c: ContainerDep, match_id: Annotated[str, Query()]
) -> PlayerCardOut:
    """Player Card (B10): this match up to the replayed ball, and earlier matches (ADR 0010)."""
    card = c.get_player_card(player_id, match_id)
    if card is None:
        raise HTTPException(status_code=404, detail="player not found in this match")
    return card


@router.get("/matches/{match_id}/win-probability", response_model=WinProbabilityOut)
async def get_win_probability(match_id: str, c: ContainerDep) -> WinProbabilityOut:
    """Chance of the side batting first winning, pre-match and after every legal ball (B12)."""
    return _found(c.get_win_probability(match_id))


@router.get("/matches/{match_id}/replay", response_model=ReplayStatusOut, tags=["replay"])
async def replay_status(match_id: str, c: ContainerDep, r: ReplayDep) -> ReplayStatusOut:
    _found(c.catalog.get(match_id))
    return r.status()


@router.post("/matches/{match_id}/replay", response_model=ReplayStatusOut, tags=["replay"])
async def control_replay(
    match_id: str, command: ReplayCommand, c: ContainerDep, r: ReplayDep
) -> ReplayStatusOut:
    _found(c.catalog.get(match_id))
    try:
        match command.action:
            case "play":
                r.play()
            case "pause":
                await r.pause()
            case "step":
                r.step()
            case "finish":
                await r.finish()
            case "reset":
                await r.reset()
            case "speed":
                if command.speed is None:
                    raise ReplayError("speed is required for the 'speed' action")
                r.set_speed(command.speed)
    except ReplayError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return r.status()


@router.get(
    "/ws-messages",
    response_model=WsMessage,
    tags=["websocket"],
    summary="Schema of messages sent on /ws/matches/{match_id} (documentation only)",
)
async def ws_message_schema() -> HeartbeatMessage:
    return HeartbeatMessage(last_seq=0)
