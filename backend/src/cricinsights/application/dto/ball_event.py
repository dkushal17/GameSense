"""Canonical ``BallEvent`` (PRD/TRD §4.5, ADR 0003).

Every feed adapter maps provider data into this shape; nothing downstream reads
provider-specific fields. Validation reuses the domain cricket rules, so an event
that could not happen on a field is rejected here.
"""

from __future__ import annotations

from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from cricinsights.domain.errors import DomainError
from cricinsights.domain.models.ball import (
    Ball,
    Extras,
    ExtrasType,
    Placement,
    PlacementDepth,
    PlacementSource,
    Wicket,
    WicketKind,
)

ExtrasTypeName = Literal["none", "wide", "noball", "bye", "legbye", "penalty"]
WicketKindName = Literal[
    "bowled",
    "caught",
    "caught and bowled",
    "lbw",
    "stumped",
    "hit wicket",
    "run out",
    "obstructing the field",
    "handled the ball",
    "hit the ball twice",
    "timed out",
    "retired out",
    "retired hurt",
    "retired not out",
]

_FROZEN = ConfigDict(frozen=True, extra="forbid")


class ExtrasDetail(BaseModel):
    """Extras runs on one delivery, by type (ADR 0003)."""

    model_config = _FROZEN

    wides: int = Field(default=0, ge=0)
    noballs: int = Field(default=0, ge=0)
    byes: int = Field(default=0, ge=0)
    legbyes: int = Field(default=0, ge=0)
    penalty: int = Field(default=0, ge=0)


class WicketDTO(BaseModel):
    model_config = _FROZEN

    kind: WicketKindName
    player_out_id: UUID
    fielder_ids: tuple[UUID, ...] = ()


class PlacementDTO(BaseModel):
    model_config = _FROZEN

    zone: int | None = Field(default=None, ge=1)
    depth: Literal["inner", "outer"] | None = None
    x: float | None = Field(default=None, ge=0.0, le=1.0)
    y: float | None = Field(default=None, ge=0.0, le=1.0)
    source: Literal["provider", "parsed"]


class DeliveryDTO(BaseModel):
    """Line/length/speed. Only filled by providers that have it (used from Advanced T2)."""

    model_config = _FROZEN

    line: str | None = None
    length: str | None = None
    speed_kmh: float | None = Field(default=None, gt=0)
    type: str | None = None


class BallEvent(BaseModel):
    model_config = _FROZEN

    event_id: UUID
    provider: str = Field(min_length=1)
    provider_event_id: str = Field(min_length=1)
    version: int = Field(ge=1)
    match_id: UUID
    innings_no: int = Field(ge=1, le=4)
    seq: int = Field(ge=1)
    over_no: int = Field(ge=0)
    ball_in_over: int = Field(ge=1)
    legal_ball: bool
    bowler_id: UUID
    striker_id: UUID
    non_striker_id: UUID
    runs_bat: int = Field(ge=0)
    extras_type: ExtrasTypeName
    extras_runs: int = Field(ge=0)
    extras_detail: ExtrasDetail | None = None
    is_boundary: bool
    wicket: WicketDTO | None = None
    placement: PlacementDTO | None = None
    delivery: DeliveryDTO | None = None
    commentary: str | None = None
    occurred_at: AwareDatetime
    received_at: AwareDatetime

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        extras = self.extras()
        if extras.total != self.extras_runs:
            raise ValueError("extras_detail total must equal extras_runs")
        if extras.primary_type is not ExtrasType(self.extras_type):
            raise ValueError("extras_type does not match extras_detail")
        if self.legal_ball != extras.is_legal_delivery:
            raise ValueError("legal_ball must be false exactly for wides and no-balls")
        try:
            self.to_domain()
        except DomainError as exc:
            raise ValueError(str(exc)) from exc
        return self

    def extras(self) -> Extras:
        """The full extras split, derived from ``extras_type`` when no detail is sent."""
        try:
            if self.extras_detail is not None:
                return Extras(**self.extras_detail.model_dump())
            return _single_type_extras(ExtrasType(self.extras_type), self.extras_runs)
        except DomainError as exc:
            raise ValueError(str(exc)) from exc

    def to_domain(self) -> Ball:
        """The delivery as a domain ``Ball`` (ids become strings)."""
        wicket = None
        if self.wicket is not None:
            wicket = Wicket(
                kind=WicketKind(self.wicket.kind),
                player_out_id=str(self.wicket.player_out_id),
                fielder_ids=tuple(str(f) for f in self.wicket.fielder_ids),
            )
        placement = None
        if self.placement is not None:
            p = self.placement
            placement = Placement(
                source=PlacementSource(p.source),
                zone=p.zone,
                depth=None if p.depth is None else PlacementDepth(p.depth),
                x=p.x,
                y=p.y,
            )
        return Ball(
            seq=self.seq,
            innings_no=self.innings_no,
            over_no=self.over_no,
            ball_in_over=self.ball_in_over,
            bowler_id=str(self.bowler_id),
            striker_id=str(self.striker_id),
            non_striker_id=str(self.non_striker_id),
            runs_bat=self.runs_bat,
            extras=self.extras(),
            is_boundary=self.is_boundary,
            wicket=wicket,
            placement=placement,
            commentary=self.commentary,
        )


def _single_type_extras(kind: ExtrasType, runs: int) -> Extras:
    if kind is ExtrasType.NONE:
        if runs:
            raise ValueError("extras_runs must be 0 when extras_type is 'none'")
        return Extras()
    if runs == 0:
        raise ValueError(f"extras_type {kind} needs extras_runs > 0")
    field = {
        ExtrasType.WIDE: "wides",
        ExtrasType.NOBALL: "noballs",
        ExtrasType.BYE: "byes",
        ExtrasType.LEGBYE: "legbyes",
        ExtrasType.PENALTY: "penalty",
    }[kind]
    return Extras(**{field: runs})
