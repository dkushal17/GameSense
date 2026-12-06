"""A single delivery: runs, extras, wicket and placement."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from cricinsights.domain.errors import InvalidBallError


class ExtrasType(StrEnum):
    NONE = "none"
    WIDE = "wide"
    NOBALL = "noball"
    BYE = "bye"
    LEGBYE = "legbye"
    PENALTY = "penalty"


@dataclass(frozen=True, slots=True)
class Extras:
    """Extras on one delivery, split by type.

    ``wides`` and ``noballs`` include the one-run penalty plus anything run or hit
    to the boundary on that wide (all wides) or the no-ball penalty itself (noballs).
    Byes or leg-byes may accompany a no-ball; nothing but penalty runs accompanies a wide.
    """

    wides: int = 0
    noballs: int = 0
    byes: int = 0
    legbyes: int = 0
    penalty: int = 0

    def __post_init__(self) -> None:
        if min(self.wides, self.noballs, self.byes, self.legbyes, self.penalty) < 0:
            raise InvalidBallError("extras cannot be negative")
        if self.wides and (self.noballs or self.byes or self.legbyes):
            raise InvalidBallError("a wide cannot also be a no-ball, bye or leg-bye")
        if self.byes and self.legbyes:
            raise InvalidBallError("a delivery cannot have both byes and leg-byes")

    @property
    def total(self) -> int:
        return self.wides + self.noballs + self.byes + self.legbyes + self.penalty

    @property
    def is_legal_delivery(self) -> bool:
        return self.wides == 0 and self.noballs == 0

    @property
    def primary_type(self) -> ExtrasType:
        """The single extras type that best describes the delivery."""
        for kind, runs in (
            (ExtrasType.WIDE, self.wides),
            (ExtrasType.NOBALL, self.noballs),
            (ExtrasType.BYE, self.byes),
            (ExtrasType.LEGBYE, self.legbyes),
            (ExtrasType.PENALTY, self.penalty),
        ):
            if runs:
                return kind
        return ExtrasType.NONE


class WicketKind(StrEnum):
    BOWLED = "bowled"
    CAUGHT = "caught"
    CAUGHT_AND_BOWLED = "caught and bowled"
    LBW = "lbw"
    STUMPED = "stumped"
    HIT_WICKET = "hit wicket"
    RUN_OUT = "run out"
    OBSTRUCTING_THE_FIELD = "obstructing the field"
    HANDLED_THE_BALL = "handled the ball"
    HIT_THE_BALL_TWICE = "hit the ball twice"
    TIMED_OUT = "timed out"
    RETIRED_OUT = "retired out"
    RETIRED_HURT = "retired hurt"
    RETIRED_NOT_OUT = "retired not out"

    @property
    def credited_to_bowler(self) -> bool:
        return self in _BOWLER_WICKETS

    @property
    def counts_as_wicket(self) -> bool:
        """Retired hurt / not out leave the batter able to return: not a fallen wicket."""
        return self not in _NOT_OUT_RETIREMENTS

    @property
    def is_retirement(self) -> bool:
        return self in (
            WicketKind.RETIRED_OUT,
            WicketKind.RETIRED_HURT,
            WicketKind.RETIRED_NOT_OUT,
        )


_BOWLER_WICKETS = frozenset(
    {
        WicketKind.BOWLED,
        WicketKind.CAUGHT,
        WicketKind.CAUGHT_AND_BOWLED,
        WicketKind.LBW,
        WicketKind.STUMPED,
        WicketKind.HIT_WICKET,
    }
)
_NOT_OUT_RETIREMENTS = frozenset({WicketKind.RETIRED_HURT, WicketKind.RETIRED_NOT_OUT})
# Law 21.4 / 21.18: off a no-ball the striker can only be out in these ways.
_ALLOWED_ON_NOBALL = frozenset(
    {
        WicketKind.RUN_OUT,
        WicketKind.OBSTRUCTING_THE_FIELD,
        WicketKind.HANDLED_THE_BALL,
        WicketKind.HIT_THE_BALL_TWICE,
    }
)
# Law 22.6: off a wide the striker cannot be bowled, caught, lbw or hit the ball twice.
_FORBIDDEN_ON_WIDE = frozenset(
    {
        WicketKind.BOWLED,
        WicketKind.CAUGHT,
        WicketKind.CAUGHT_AND_BOWLED,
        WicketKind.LBW,
        WicketKind.HIT_THE_BALL_TWICE,
    }
)


@dataclass(frozen=True, slots=True)
class Wicket:
    kind: WicketKind
    player_out_id: str
    fielder_ids: tuple[str, ...] = ()


class PlacementDepth(StrEnum):
    INNER = "inner"
    OUTER = "outer"


class PlacementSource(StrEnum):
    PROVIDER = "provider"
    PARSED = "parsed"


@dataclass(frozen=True, slots=True)
class Placement:
    """Where the ball went. Zone ids and depths are defined in ``config/zones.yaml``."""

    source: PlacementSource
    zone: int | None = None
    depth: PlacementDepth | None = None
    x: float | None = None
    y: float | None = None

    def __post_init__(self) -> None:
        if self.zone is None and (self.x is None or self.y is None):
            raise InvalidBallError("placement needs a zone or both x and y")
        if (self.x is None) != (self.y is None):
            raise InvalidBallError("placement x and y must be given together")
        for coord in (self.x, self.y):
            if coord is not None and not 0.0 <= coord <= 1.0:
                raise InvalidBallError(f"placement coordinate out of range 0..1: {coord}")
        if self.zone is not None and self.zone < 1:
            raise InvalidBallError(f"zone ids start at 1: {self.zone}")


@dataclass(frozen=True, slots=True)
class Ball:
    """One delivery, in domain terms. ``over_no`` is 0-based; ``ball_in_over`` counts extras."""

    seq: int
    innings_no: int
    over_no: int
    ball_in_over: int
    bowler_id: str
    striker_id: str
    non_striker_id: str
    runs_bat: int = 0
    extras: Extras = Extras()
    is_boundary: bool = False
    wicket: Wicket | None = None
    placement: Placement | None = None
    commentary: str | None = None

    def __post_init__(self) -> None:
        if self.seq < 1 or self.innings_no < 1 or self.over_no < 0 or self.ball_in_over < 1:
            raise InvalidBallError("seq, innings_no and ball_in_over start at 1; over_no at 0")
        if self.runs_bat < 0:
            raise InvalidBallError("runs off the bat cannot be negative")
        if self.striker_id == self.non_striker_id:
            raise InvalidBallError("striker and non-striker must be different players")
        if self.bowler_id in (self.striker_id, self.non_striker_id):
            raise InvalidBallError("the bowler cannot be one of the batters")
        if self.extras.wides and self.runs_bat:
            raise InvalidBallError("runs cannot be scored off the bat from a wide")
        if self.is_boundary and self.runs_bat not in (4, 6):
            raise InvalidBallError("a boundary off the bat is worth 4 or 6")
        if self.wicket is not None:
            self._check_wicket(self.wicket)

    def _check_wicket(self, wicket: Wicket) -> None:
        if wicket.kind.is_retirement:
            if wicket.player_out_id not in (self.striker_id, self.non_striker_id):
                raise InvalidBallError("only a batter at the crease can retire")
            return
        if wicket.player_out_id not in (self.striker_id, self.non_striker_id):
            raise InvalidBallError("the dismissed player must be one of the batters")
        if wicket.kind.credited_to_bowler and wicket.player_out_id != self.striker_id:
            raise InvalidBallError(f"only the striker can be out {wicket.kind}")
        if self.extras.noballs and wicket.kind not in _ALLOWED_ON_NOBALL:
            raise InvalidBallError(f"a batter cannot be out {wicket.kind} off a no-ball")
        if self.extras.wides and wicket.kind in _FORBIDDEN_ON_WIDE:
            raise InvalidBallError(f"a batter cannot be out {wicket.kind} off a wide")

    @property
    def is_legal(self) -> bool:
        return self.extras.is_legal_delivery

    @property
    def total_runs(self) -> int:
        return self.runs_bat + self.extras.total

    @property
    def bowler_runs(self) -> int:
        """Runs charged to the bowler: bat runs, wides, no-balls (not byes or penalty)."""
        return self.runs_bat + self.extras.wides + self.extras.noballs

    @property
    def faced_by_striker(self) -> bool:
        """Counts as a ball faced: every delivery except a wide."""
        return self.extras.wides == 0

    @property
    def runs_run(self) -> int:
        """Runs physically run by the batters (decides whether they changed ends)."""
        from_bat = 0 if self.is_boundary else self.runs_bat
        from_wide = max(self.extras.wides - 1, 0)
        return from_bat + self.extras.byes + self.extras.legbyes + from_wide
