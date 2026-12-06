"""Players."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from cricinsights.domain.errors import InvalidModelError


class BattingHand(StrEnum):
    RIGHT = "right"
    LEFT = "left"


class PlayerRole(StrEnum):
    BATTER = "batter"
    BOWLER = "bowler"
    ALL_ROUNDER = "all_rounder"
    WICKETKEEPER = "wicketkeeper"


@dataclass(frozen=True, slots=True)
class Player:
    id: str
    name: str
    batting_hand: BattingHand | None = None
    bowling_style: str | None = None
    role: PlayerRole | None = None
    role_detail: str | None = None  # e.g. "Top-order batter"
    full_name: str | None = None

    def __post_init__(self) -> None:
        if not self.id or not self.name.strip():
            raise InvalidModelError("player needs an id and a name")
