"""Field View (B7): where each ball went, with filters and per-zone totals (ADR 0009)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import (
    BallOut,
    BoundaryDimensionsOut,
    FieldBallOut,
    FieldPlayerOut,
    FieldViewOut,
    FieldZoneOut,
    ZoneTotalOut,
)
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.timeline import load_timeline
from cricinsights.domain.fieldview.aggregates import PlacedShot, shares, zone_totals
from cricinsights.domain.fieldview.zones import FieldZones
from cricinsights.domain.models.ball import Ball, PlacementSource
from cricinsights.domain.models.player import BattingHand

Outcome = Literal["dot", "runs", "four", "six", "wicket"]
OutcomeFilter = Literal["all", "dots", "runs", "boundaries", "fours", "sixes", "wickets"]

_MATCHES: dict[OutcomeFilter, set[Outcome]] = {
    "all": {"dot", "runs", "four", "six", "wicket"},
    "dots": {"dot"},
    "runs": {"runs"},
    "boundaries": {"four", "six"},
    "fours": {"four"},
    "sixes": {"six"},
    "wickets": {"wicket"},
}


@dataclass(frozen=True, slots=True)
class FieldFilters:
    innings_no: int | None = None
    batter_id: str | None = None
    bowler_id: str | None = None
    phase: str | None = None
    outcome: OutcomeFilter = "all"
    from_over: int | None = None  # 1-based, inclusive
    to_over: int | None = None


def outcome_of(ball: Ball) -> Outcome:
    if ball.wicket is not None and ball.wicket.kind.counts_as_wicket:
        return "wicket"
    if ball.is_boundary:
        return "six" if ball.runs_bat == 6 else "four"
    return "runs" if ball.runs_bat > 0 else "dot"


class GetFieldView:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        zones: FieldZones,
        phases: Mapping[str, tuple[int, int]],
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._zones = zones
        self._phases = phases

    @property
    def phase_names(self) -> tuple[str, ...]:
        return tuple(self._phases)

    def __call__(self, match_id: str, filters: FieldFilters | None = None) -> FieldViewOut | None:
        f = filters or FieldFilters()
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        names = record.names
        lefts = _left_handers(record)
        started = sorted({b.innings_no for b, _ in timeline.deliveries})
        innings_no = (
            f.innings_no if f.innings_no is not None else (started[-1] if started else None)
        )
        faced = [  # wides are not faced by the batter
            b for b, _ in timeline.deliveries if b.innings_no == innings_no and not b.extras.wides
        ]
        feed: dict[int, BallOut] = {b.seq: b for b in timeline.balls}

        balls = [self._ball(b, feed[b.seq], names, lefts) for b in faced if self._keep(b, f)]
        placed = [b for b in balls if b.placed and b.ground_zone is not None]
        ids = [z.id for z in self._zones.zones]
        totals = zone_totals(
            (
                PlacedShot(b.ground_zone, b.runs, b.outcome in ("four", "six"))
                for b in placed
                if b.ground_zone
            ),
            ids,
        )
        pcts = shares([t.runs for t in totals])
        b_dims = self._zones.boundary
        return FieldViewOut(
            match_id=match_id,
            last_seq=timeline.last_seq,
            config_version=self._zones.version,
            innings_no=innings_no,
            innings=started,
            has_placement=record.placement_source is not None
            or any(b.placement is not None for b, _ in timeline.deliveries),
            inner_ring=self._zones.inner_ring,
            boundary=(
                BoundaryDimensionsOut(
                    straight_m=b_dims.straight_m,
                    behind_m=b_dims.behind_m,
                    off_square_m=b_dims.off_square_m,
                    leg_square_m=b_dims.leg_square_m,
                    inner_ring_m=b_dims.inner_ring_m,
                    pitch_length_m=b_dims.pitch_length_m,
                    illustrative=b_dims.illustrative,
                    note=b_dims.note,
                )
                if b_dims is not None
                else None
            ),
            zones=self._zones_out(),
            batters=_players([b.striker_id for b in faced], names, lefts),
            bowlers=_players([b.bowler_id for b in faced], names, lefts),
            phases=list(self._phases),
            balls=balls,
            zone_totals=[
                ZoneTotalOut(
                    zone=t.zone, runs=t.runs, balls=t.balls, boundaries=t.boundaries, runs_pct=p
                )
                for t, p in zip(totals, pcts, strict=True)
            ],
            total_balls=len(balls),
            placed_balls=len(placed),
            unplaced_runs=sum(b.runs for b in balls if not b.placed),
        )

    def _keep(self, ball: Ball, f: FieldFilters) -> bool:
        over = ball.over_no + 1
        if f.phase is not None:
            first, last = self._phases[f.phase]
            if not first <= over <= last:
                return False
        return (
            (f.batter_id is None or ball.striker_id == f.batter_id)
            and (f.bowler_id is None or ball.bowler_id == f.bowler_id)
            and (f.from_over is None or over >= f.from_over)
            and (f.to_over is None or over <= f.to_over)
            and outcome_of(ball) in _MATCHES[f.outcome]
        )

    def _ball(
        self, ball: Ball, item: BallOut, names: Mapping[str, str], lefts: set[str]
    ) -> FieldBallOut:
        hand = BattingHand.LEFT if ball.striker_id in lefts else BattingHand.RIGHT
        outcome = outcome_of(ball)
        p = ball.placement
        point = zone_name = None
        if p is not None and p.zone is not None:
            boundary = ball.runs_bat if ball.is_boundary else None
            point = self._zones.plot(
                p.zone, p.depth, boundary_runs=boundary, hand=hand, seq=ball.seq
            )
            zone_name = self._zones.zone(p.zone).name
        return FieldBallOut(
            seq=ball.seq,
            innings_no=ball.innings_no,
            over_no=ball.over_no,
            label=item.label,
            batter_id=ball.striker_id,
            batter=names.get(ball.striker_id, ball.striker_id),
            bowler_id=ball.bowler_id,
            bowler=names.get(ball.bowler_id, ball.bowler_id),
            runs=ball.runs_bat,
            outcome=outcome,
            placed=point is not None,
            approximate=p is not None and p.source is PlacementSource.PARSED,
            angle=point.angle if point else None,
            distance=point.distance if point else None,
            zone=p.zone if p is not None else None,
            zone_name=zone_name,
            ground_zone=point.ground_zone if point else None,
            left_handed=hand is BattingHand.LEFT,
            text=item.text,
        )

    def _zones_out(self) -> list[FieldZoneOut]:
        z = self._zones
        return [
            FieldZoneOut(
                id=zone.id,
                name=zone.name,
                name_left=z.zone_at(z.ground_angle(zone.centre, BattingHand.LEFT)).name,
                start=zone.start,
                end=zone.end,
            )
            for zone in z.zones
        ]


def _left_handers(record: MatchRecord) -> set[str]:
    return {
        e.player.id
        for s in (record.match.home, record.match.away)
        for e in s.players
        if e.player.batting_hand is BattingHand.LEFT
    }


def _players(ids: list[str], names: Mapping[str, str], lefts: set[str]) -> list[FieldPlayerOut]:
    unique = list(dict.fromkeys(ids))  # first-appearance order
    return [FieldPlayerOut(id=i, name=names.get(i, i), left_handed=i in lefts) for i in unique]
