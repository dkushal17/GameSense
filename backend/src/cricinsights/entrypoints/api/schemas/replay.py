"""Replay control request/response models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

ReplayAction = Literal["play", "pause", "step", "reset", "finish", "speed"]
ReplayStateName = Literal["idle", "playing", "paused", "finished"]


class ReplayCommand(BaseModel):
    action: ReplayAction
    speed: float | None = None


class ReplayStatusOut(BaseModel):
    state: ReplayStateName
    speed: float
    position: int
    total: int
    seconds_per_ball: float
