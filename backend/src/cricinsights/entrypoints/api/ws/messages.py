"""Messages sent on ``/ws/matches/{id}``. Discriminated by ``type``."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from cricinsights.application.dto.read_models import BallOut, MatchDetailOut, PressurePointOut
from cricinsights.entrypoints.api.schemas.replay import ReplayStatusOut


class SnapshotMessage(BaseModel):
    """Full authoritative state: sent on connect, after a reset and after a correction."""

    type: Literal["snapshot"] = "snapshot"
    last_seq: int
    match: MatchDetailOut
    balls: list[BallOut]
    replay: ReplayStatusOut


class CorrectionMessage(BaseModel):
    """Full authoritative state sent when a delivery is amended (``version > 1``)."""

    type: Literal["correction"] = "correction"
    last_seq: int
    match: MatchDetailOut
    balls: list[BallOut]
    replay: ReplayStatusOut


class BallMessage(BaseModel):
    type: Literal["ball"] = "ball"
    seq: int
    ball: BallOut
    match: MatchDetailOut
    replay: ReplayStatusOut


class PressureMessage(BaseModel):
    """Sent right after the ``ball`` message of each legal delivery (B8)."""

    type: Literal["pressure"] = "pressure"
    seq: int
    point: PressurePointOut


class ReplayMessage(BaseModel):
    type: Literal["replay"] = "replay"
    replay: ReplayStatusOut


class HeartbeatMessage(BaseModel):
    type: Literal["heartbeat"] = "heartbeat"
    last_seq: int


WsMessage = Annotated[
    SnapshotMessage
    | CorrectionMessage
    | BallMessage
    | PressureMessage
    | ReplayMessage
    | HeartbeatMessage,
    Field(discriminator="type"),
]
