"""A ground's history before a match (A0, ADR 0012): results, scores, pace vs spin."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from cricinsights.domain.errors import InvalidModelError
from cricinsights.domain.models.ball import WicketKind
from cricinsights.domain.values.overs import BALLS_PER_OVER

_ONE_PLACE = Decimal("0.1")
_TWO_PLACES = Decimal("0.01")
POWERPLAY_OVERS = 6  # T20 overs 1-6 (config/phases.yaml); passed in where it matters


class BowlerType(StrEnum):
    PACE = "pace"
    SPIN = "spin"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class StyleRules:
    pace_words: tuple[str, ...]
    spin_words: tuple[str, ...]
    min_balls_for_rates: int

    def __post_init__(self) -> None:
        if not self.pace_words or not self.spin_words:
            raise InvalidModelError("pace_words and spin_words must not be empty")
        if self.min_balls_for_rates < 1:
            raise InvalidModelError("min_balls_for_rates must be at least 1")

    def type_of(self, style: str | None) -> BowlerType:
        if not style:
            return BowlerType.UNKNOWN
        lowered = style.lower()
        if any(w in lowered for w in self.pace_words):
            return BowlerType.PACE
        if any(w in lowered for w in self.spin_words):
            return BowlerType.SPIN
        return BowlerType.UNKNOWN


@dataclass(frozen=True, slots=True)
class VenueBall:
    over: int  # 0-based
    bowler_id: str
    runs_bat: int = 0
    wides: int = 0
    noballs: int = 0
    byes: int = 0
    legbyes: int = 0
    is_boundary: bool = False  # a 4 or 6 to the rope (an all-run four is not)
    wicket: WicketKind | None = None

    @property
    def runs(self) -> int:
        return self.runs_bat + self.wides + self.noballs + self.byes + self.legbyes

    @property
    def is_legal(self) -> bool:
        return not self.wides and not self.noballs

    @property
    def conceded(self) -> int:
        """Runs charged to the bowler (byes and leg byes are not)."""
        return self.runs_bat + self.wides + self.noballs

    @property
    def falls(self) -> bool:
        return self.wicket is not None and self.wicket.counts_as_wicket

    @property
    def bowler_wicket(self) -> bool:
        return self.wicket is not None and self.wicket.credited_to_bowler


@dataclass(frozen=True, slots=True)
class VenueInnings:
    team: str
    balls: tuple[VenueBall, ...]

    @property
    def runs(self) -> int:
        return sum(b.runs for b in self.balls)

    @property
    def wickets(self) -> int:
        return sum(b.falls for b in self.balls)

    def runs_in_first_overs(self, overs: int) -> tuple[int, int]:
        """(runs, wickets) in overs 1..``overs``."""
        early = [b for b in self.balls if b.over < overs]
        return sum(b.runs for b in early), sum(b.falls for b in early)


@dataclass(frozen=True, slots=True)
class VenueMatch:
    match_id: str
    played_on: date
    season: str
    venue_name: str
    teams: tuple[str, str]
    innings: tuple[VenueInnings, ...]  # super overs excluded
    winner: str | None  # None: no result
    won_by_runs: bool = False
    won_by_wickets: bool = False
    tie: bool = False  # decided by a super over (``winner`` is the eliminator)
    method: str | None = None  # e.g. "D/L"
    reduced: bool = False  # fewer overs than scheduled (rain)

    @property
    def counts_for_scores(self) -> bool:
        """Full-length, decided matches only: rain-cut and abandoned games skew averages."""
        return (
            self.winner is not None
            and not self.reduced
            and self.method is None
            and len(self.innings) == 2
        )


def _avg(total: int, count: int, places: Decimal = _ONE_PLACE) -> Decimal | None:
    if count == 0:
        return None
    return (Decimal(total) / Decimal(count)).quantize(places, rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class Chase:
    match_id: str
    played_on: date
    season: str
    team: str
    opponent: str
    runs: int
    wickets: int


@dataclass(frozen=True, slots=True)
class TypeLine:
    """One bowler type's record at the ground."""

    type: BowlerType
    legal_balls: int
    conceded: int
    wickets: int
    dots: int
    boundaries: int
    bowlers: int

    @property
    def economy(self) -> Decimal | None:
        return _avg(self.conceded * BALLS_PER_OVER, self.legal_balls, _TWO_PLACES)

    @property
    def strike_rate(self) -> Decimal | None:
        return _avg(self.legal_balls, self.wickets, _ONE_PLACE)


@dataclass(frozen=True, slots=True)
class VenueProfile:
    matches: int
    first_season: str | None
    last_season: str | None
    no_result: int
    ties: int
    rain_affected: int
    score_matches: int  # matches in the score averages
    first_innings_avg: Decimal | None
    second_innings_avg: Decimal | None
    highest_chase: Chase | None
    batting_first_wins: int
    chasing_wins: int
    powerplay_avg: Decimal | None  # per innings, overs 1-6
    powerplay_wickets_avg: Decimal | None
    by_type: tuple[TypeLine, ...] = field(default=())

    @property
    def decided(self) -> int:
        return self.batting_first_wins + self.chasing_wins

    @property
    def batting_first_pct(self) -> int | None:
        if self.decided == 0:
            return None
        return int(
            (Decimal(100 * self.batting_first_wins) / self.decided).quantize(
                Decimal("1"), ROUND_HALF_UP
            )
        )


def venue_profile(
    matches: Sequence[VenueMatch],
    before: date,
    styles: Mapping[str, str],
    rules: StyleRules,
    powerplay_overs: int = POWERPLAY_OVERS,
) -> VenueProfile:
    """The ground's record from matches played strictly before ``before``."""
    past = sorted((m for m in matches if m.played_on < before), key=lambda m: m.played_on)
    scored = [m for m in past if m.counts_for_scores]
    first_wins = sum(1 for m in past if m.winner and not m.tie and m.won_by_runs)
    chase_wins = sum(1 for m in past if m.winner and not m.tie and m.won_by_wickets)
    chases = [
        Chase(
            m.match_id,
            m.played_on,
            m.season,
            m.innings[1].team,
            m.innings[0].team,
            m.innings[1].runs,
            m.innings[1].wickets,
        )
        for m in scored
        if m.won_by_wickets and not m.tie
    ]
    best = max(chases, key=lambda c: (c.runs, -c.wickets, c.played_on), default=None)
    pp = [i.runs_in_first_overs(powerplay_overs) for m in scored for i in m.innings]
    return VenueProfile(
        matches=len(past),
        first_season=past[0].season if past else None,
        last_season=past[-1].season if past else None,
        no_result=sum(1 for m in past if m.winner is None),
        ties=sum(1 for m in past if m.tie),
        rain_affected=sum(
            1 for m in past if m.winner is not None and (m.reduced or m.method is not None)
        ),
        score_matches=len(scored),
        first_innings_avg=_avg(sum(m.innings[0].runs for m in scored), len(scored)),
        second_innings_avg=_avg(sum(m.innings[1].runs for m in scored), len(scored)),
        highest_chase=best,
        batting_first_wins=first_wins,
        chasing_wins=chase_wins,
        powerplay_avg=_avg(sum(r for r, _ in pp), len(pp)),
        powerplay_wickets_avg=_avg(sum(w for _, w in pp), len(pp)),
        by_type=type_lines(past, lambda bowler: rules.type_of(styles.get(bowler))),
    )


def type_lines(
    matches: Sequence[VenueMatch], type_of: Callable[[str], BowlerType]
) -> tuple[TypeLine, ...]:
    """Pace, spin and unknown records across all innings (super overs excluded)."""
    out: list[TypeLine] = []
    for kind in BowlerType:
        balls = [
            b for m in matches for i in m.innings for b in i.balls if type_of(b.bowler_id) is kind
        ]
        legal = [b for b in balls if b.is_legal]
        out.append(
            TypeLine(
                type=kind,
                legal_balls=len(legal),
                conceded=sum(b.conceded for b in balls),
                wickets=sum(b.bowler_wicket for b in balls),
                dots=sum(1 for b in legal if b.conceded == 0),  # byes still count as dots
                boundaries=sum(1 for b in balls if b.is_boundary),
                bowlers=len({b.bowler_id for b in balls}),
            )
        )
    return tuple(out)
