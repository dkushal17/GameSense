"""Optional player profiles for a match: role, batting hand, bowling style (B10, ADR 0010).

``backend/data/players/<match>.yaml``, keyed by the Cricsheet player name.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.domain.models.match import LineupEntry, TeamSheet
from cricinsights.domain.models.player import BattingHand, Player, PlayerRole

_ALLOWED = {"full_name", "role", "bats", "bowls", "captain", "keeper"}


class PlayersFormatError(ValueError):
    """The profile file does not fit the match."""


def role_of(text: str) -> PlayerRole:
    """ESPNcricinfo-style playing role -> the domain's broad role."""
    lowered = text.lower()
    if "wicketkeeper" in lowered:
        return PlayerRole.WICKETKEEPER
    if "allrounder" in lowered or "all-rounder" in lowered:
        return PlayerRole.ALL_ROUNDER
    if "batter" in lowered or "batsman" in lowered:
        return PlayerRole.BATTER
    if "bowler" in lowered:
        return PlayerRole.BOWLER
    raise PlayersFormatError(f"unknown role {text!r}")


def _profiled(entry: LineupEntry, profile: dict[str, Any]) -> LineupEntry:
    name = entry.player.name
    unknown = set(profile) - _ALLOWED
    if unknown:
        raise PlayersFormatError(f"{name}: unknown fields {sorted(unknown)}")
    hand: BattingHand | None = entry.player.batting_hand
    if "bats" in profile:
        try:
            given = BattingHand(str(profile["bats"]))
        except ValueError as error:
            raise PlayersFormatError(f"{name}: bats must be left or right") from error
        if hand is not None and hand is not given:
            raise PlayersFormatError(
                f"{name}: bats {given.value} here but {hand.value} in the commentary file"
            )
        hand = given
    role_text = profile.get("role")
    player: Player = replace(
        entry.player,
        batting_hand=hand,
        bowling_style=str(profile["bowls"]) if "bowls" in profile else entry.player.bowling_style,
        role=role_of(str(role_text)) if role_text else entry.player.role,
        role_detail=str(role_text) if role_text else entry.player.role_detail,
        full_name=str(profile["full_name"]) if "full_name" in profile else None,
    )
    return replace(
        entry,
        player=player,
        is_captain=bool(profile.get("captain", entry.is_captain)),
        is_keeper=bool(profile.get("keeper", entry.is_keeper)),
    )


def apply_profiles(record: MatchRecord, data: dict[str, Any]) -> MatchRecord:
    profiles: dict[str, dict[str, Any]] = data.get("players") or {}
    sheets = (record.match.home, record.match.away)
    known = {e.player.name for s in sheets for e in s.players}
    missing = sorted(set(profiles) - known)
    if missing:
        raise PlayersFormatError(f"no player named {', '.join(missing)} in this match")

    def sheet(s: TeamSheet) -> TeamSheet:
        return replace(
            s,
            players=tuple(
                _profiled(e, profiles[e.player.name]) if e.player.name in profiles else e
                for e in s.players
            ),
        )

    match = replace(record.match, home=sheet(record.match.home), away=sheet(record.match.away))
    return replace(record, match=match)


def load_player_profiles(path: Path, record: MatchRecord) -> MatchRecord:
    """The record with profiles applied; unchanged when there is no file."""
    if not path.exists():
        return record
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    try:
        return apply_profiles(record, data)
    except PlayersFormatError as error:
        raise PlayersFormatError(f"{path.name}: {error}") from error
