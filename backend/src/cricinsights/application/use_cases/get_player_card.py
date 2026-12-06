"""Player Card (B10, ADR 0010): this match so far, and totals from earlier matches."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from cricinsights.application.dto.earlier_matches import EarlierMatches
from cricinsights.application.dto.read_models import (
    BattingTotalsOut,
    BowlingTotalsOut,
    PlayerBattingOut,
    PlayerBowlingOut,
    PlayerCardOut,
    PlayerHistoryOut,
)
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import team_out
from cricinsights.application.timeline import build_timeline, load_timeline
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.models.player import PlayerRole
from cricinsights.domain.players.stats import (
    BattingLine,
    BowlingLine,
    Milestones,
    batting_totals,
    bowling_totals,
)
from cricinsights.domain.scoring.scorecard import dismissal_text, strike_rate
from cricinsights.domain.values.overs import Overs

ROLE_LABELS = {
    PlayerRole.BATTER: "Batter",
    PlayerRole.BOWLER: "Bowler",
    PlayerRole.ALL_ROUNDER: "All-rounder",
    PlayerRole.WICKETKEEPER: "Wicketkeeper",
}


def _text(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


@dataclass
class _Lines:
    matches: int = 0
    batting: list[BattingLine] = field(default_factory=list)
    bowling: list[BowlingLine] = field(default_factory=list)


def _add_innings(lines: dict[str, _Lines], state: InningsState) -> None:
    for b in state.batters:
        lines[b.player_id].batting.append(BattingLine(b.runs, b.balls, b.fours, b.sixes, b.is_out))
    for w in state.bowlers:
        lines[w.player_id].bowling.append(BowlingLine(w.legal_balls, w.runs, w.wickets, w.maidens))


class GetPlayerCard:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        earlier: Callable[[], EarlierMatches],
        milestones: Milestones,
    ) -> None:
        """``earlier`` is read on the first request only (it parses many match files)."""
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._milestones = milestones
        self._load_earlier = earlier
        self._history_cache: tuple[str, int, dict[str, _Lines]] | None = None

    def _earlier(self) -> tuple[str, int, dict[str, _Lines]]:
        if self._history_cache is None:
            earlier = self._load_earlier()
            lines: dict[str, _Lines] = defaultdict(_Lines)
            for record, events in earlier.matches:
                for sheet in (record.match.home, record.match.away):
                    for entry in sheet.players:
                        lines[entry.player.id].matches += 1
                for state in build_timeline(record, events, self._max_legal_balls).states:
                    _add_innings(lines, state)
            self._history_cache = (earlier.label, len(earlier.matches), lines)
        return self._history_cache

    def __call__(self, player_id: str, match_id: str) -> PlayerCardOut | None:
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        found = next(
            (
                (sheet, entry)
                for sheet in (record.match.home, record.match.away)
                for entry in sheet.players
                if entry.player.id == player_id
            ),
            None,
        )
        if found is None:
            return None
        sheet, entry = found
        names = record.names
        hand = entry.player.batting_hand
        return PlayerCardOut(
            id=player_id,
            name=entry.player.name,
            team=team_out(sheet),
            batting_hand=None if hand is None else hand.value,
            full_name=entry.player.full_name,
            role=entry.player.role_detail
            or (None if entry.player.role is None else ROLE_LABELS[entry.player.role]),
            bowling_style=entry.player.bowling_style,
            is_captain=entry.is_captain,
            is_keeper=entry.is_keeper,
            batting=[
                PlayerBattingOut(
                    innings_no=s.innings_no,
                    runs=b.runs,
                    balls=b.balls,
                    fours=b.fours,
                    sixes=b.sixes,
                    strike_rate=_text(strike_rate(b.runs, b.balls)),
                    dismissal=dismissal_text(b.dismissal, names),
                    is_out=b.is_out,
                )
                for s in timeline.states
                for b in s.batters
                if b.player_id == player_id
            ],
            bowling=[
                PlayerBowlingOut(
                    innings_no=s.innings_no,
                    overs=str(w.overs),
                    maidens=w.maidens,
                    runs=w.runs,
                    wickets=w.wickets,
                    economy=_text(w.economy.value),
                )
                for s in timeline.states
                for w in s.bowlers
                if w.player_id == player_id
            ],
            before=self._history(player_id),
        )

    def _history(self, player_id: str) -> PlayerHistoryOut:
        label, matches_in_data, by_player = self._earlier()
        lines = by_player.get(player_id, _Lines())
        return PlayerHistoryOut(
            label=label,
            matches=lines.matches,
            matches_in_data=matches_in_data,
            batting=self._batting(lines.batting),
            bowling=self._bowling(lines.bowling),
        )

    def _batting(self, lines: Iterable[BattingLine]) -> BattingTotalsOut | None:
        t = batting_totals(lines, self._milestones)
        if t.innings == 0:
            return None
        return BattingTotalsOut(
            innings=t.innings,
            not_outs=t.not_outs,
            runs=t.runs,
            balls=t.balls,
            highest=f"{t.highest}{'*' if t.highest_not_out else ''}",
            average=_text(t.average),
            strike_rate=_text(t.strike_rate),
            fours=t.fours,
            sixes=t.sixes,
            fifties=t.fifties,
            hundreds=t.hundreds,
        )

    @staticmethod
    def _bowling(lines: Iterable[BowlingLine]) -> BowlingTotalsOut | None:
        t = bowling_totals(lines)
        if t.innings == 0:
            return None
        return BowlingTotalsOut(
            innings=t.innings,
            overs=str(Overs(t.legal_balls)),
            maidens=t.maidens,
            runs=t.runs,
            wickets=t.wickets,
            economy=_text(t.economy),
            average=_text(t.average),
            best=t.best,
        )
