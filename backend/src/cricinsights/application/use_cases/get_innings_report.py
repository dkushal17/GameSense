"""Post-innings report (A4, ADR 0011): one page per completed innings.

Built from what the prototype already computes: scorecard, phases, Pressure Index,
win probability and Field View. Explained decisions (A1), captain plans (A2) and
prediction accuracy (A3) are named as coming later, never faked.
"""

from __future__ import annotations

from collections.abc import Sequence

from cricinsights.application.dto.read_models import (
    BallOut,
    BattingRowOut,
    BowlingRowOut,
    FieldViewOut,
    InningsReportOut,
    InningsScorecardOut,
    PartnershipOut,
    PressureOut,
    ReportPhaseOut,
    ReportPressureOut,
    ReportPressurePointOut,
    ReportSummaryOut,
    ReportZoneOut,
    TurningPointOut,
    WinProbabilityOut,
)
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import match_status
from cricinsights.application.timeline import load_timeline
from cricinsights.application.use_cases.get_fieldview import FieldFilters, GetFieldView
from cricinsights.application.use_cases.get_pressure import GetPressure
from cricinsights.application.use_cases.get_scorecard import GetScorecard
from cricinsights.application.use_cases.get_win_probability import GetWinProbability
from cricinsights.domain.report.summary import (
    BatterScore,
    BowlerScore,
    Phase,
    ReportConfig,
    Swing,
    phase_summaries,
    top_batters,
    top_bowlers,
    turning_points,
)
from cricinsights.domain.values.overs import BALLS_PER_OVER, Overs

COMING_LATER = [
    "Top decisions explained (A1)",
    "The captain's plan against their habits (A2)",
    "How the shot and next-ball predictions did (A3)",
]

PERCENT = 100


class InningsNotFoundError(LookupError):
    """The match has no such innings."""


class ReportNotReadyError(RuntimeError):
    """The innings has not finished yet."""


class GetInningsReport:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        max_legal_balls: int,
        config: ReportConfig,
        phases: Sequence[Phase],
        scorecard: GetScorecard,
        pressure: GetPressure,
        win: GetWinProbability,
        fieldview: GetFieldView,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._max_legal_balls = max_legal_balls
        self._config = config
        self._phases = tuple(phases)
        self._scorecard = scorecard
        self._pressure = pressure
        self._win = win
        self._fieldview = fieldview

    def __call__(self, match_id: str, innings_no: int | None = None) -> InningsReportOut | None:
        """``None`` for an unknown match. Without ``innings_no``, the latest ready innings."""
        loaded = load_timeline(self._catalog, self._store, match_id, self._max_legal_balls)
        if loaded is None:
            return None
        record, timeline = loaded
        states = timeline.states
        ready = [s.innings_no for i, s in enumerate(states) if s.is_complete or i + 1 < len(states)]
        if innings_no is None:
            if not ready:
                raise ReportNotReadyError("no innings has finished yet")
            innings_no = ready[-1]
        if not 1 <= innings_no <= len(record.innings):
            raise InningsNotFoundError(f"no innings {innings_no}")
        if innings_no not in ready:
            raise ReportNotReadyError(f"innings {innings_no} has not finished yet")

        scorecard = self._scorecard(match_id)
        pressure = self._pressure(match_id, innings_no=innings_no)
        win = self._win(match_id)
        field = self._fieldview(match_id, FieldFilters(innings_no=innings_no))
        assert scorecard and pressure and win and field  # same match, already loaded
        card = next(i for i in scorecard.innings if i.innings_no == innings_no)

        if innings_no < len(record.innings):
            outcome = f"Target {card.runs + 1}"
        else:
            outcome = match_status(record, states)[1]
        deliveries = [b for b, _ in timeline.deliveries if b.innings_no == innings_no]
        balls = {b.seq: b for b in timeline.balls}
        return InningsReportOut(
            match_id=match_id,
            last_seq=timeline.last_seq,
            config_version=self._config.version,
            innings_no=innings_no,
            ready_innings=ready,
            summary=ReportSummaryOut(
                batting_team=card.batting_team,
                bowling_team=card.bowling_team,
                runs=card.runs,
                wickets=card.wickets,
                overs=card.overs,
                run_rate=card.run_rate,
                extras=card.extras.total,
                outcome=outcome,
            ),
            phases=[
                ReportPhaseOut(
                    name=p.phase.name,
                    first_over=p.phase.first_over,
                    last_over=p.phase.last_over,
                    runs=p.runs,
                    wickets=p.wickets,
                    overs=str(Overs(p.legal_balls)),
                    run_rate=None if p.run_rate.value is None else str(p.run_rate.value),
                    dot_pct=None if p.dot_percent is None else int(p.dot_percent),
                    fours=p.fours,
                    sixes=p.sixes,
                )
                for p in phase_summaries(deliveries, self._phases)
            ],
            pressure=self._pressure_out(pressure),
            turning_points=self._turning_points(win, innings_no, balls),
            top_batters=self._top_batters(card),
            top_bowlers=self._top_bowlers(card),
            best_partnership=_best_partnership(card.partnerships),
            has_placement=field.has_placement,
            top_zones=self._zones(field),
            coming_later=COMING_LATER,
        )

    def _pressure_out(self, pressure: PressureOut) -> ReportPressureOut:
        points = pressure.innings[0].points if pressure.innings else []
        high = self._config.high_pressure_bands
        peak = max(points, key=lambda p: (p.pi, -p.legal_ball), default=None)
        return ReportPressureOut(
            bands=pressure.bands,
            points=[
                ReportPressurePointOut(
                    legal_ball=p.legal_ball, overs=p.overs, pi=p.pi, band=p.band, wicket=p.wicket
                )
                for p in points
            ],
            peak=peak,
            high_bands=list(high),
            high_pct=(
                round(PERCENT * sum(p.band in high for p in points) / len(points))
                if points
                else None
            ),
        )

    def _turning_points(
        self, win: WinProbabilityOut, innings_no: int, balls: dict[int, BallOut]
    ) -> list[TurningPointOut]:
        def side(pct: float) -> float:  # the batting side of this innings
            return pct if innings_no == 1 else PERCENT - pct

        swings = [
            Swing(after.seq, side(before.first_team_pct), side(after.first_team_pct))
            for before, after in zip(win.points, win.points[1:], strict=False)
            if after.innings_no == innings_no and after.seq in balls
        ]
        out: list[TurningPointOut] = []
        for s in turning_points(swings, self._config.turning_points):
            b = balls[s.seq]
            out.append(
                TurningPointOut(
                    seq=b.seq,
                    label=b.label,
                    text=b.text,
                    score=b.score,
                    batter=b.batter,
                    batter_id=b.batter_id,
                    bowler=b.bowler,
                    bowler_id=b.bowler_id,
                    placed=b.placed,
                    before_pct=round(s.before, 1),
                    after_pct=round(s.after, 1),
                    change_pct=round(s.change, 1),
                )
            )
        return out

    def _top_batters(self, card: InningsScorecardOut) -> list[BattingRowOut]:
        rows = {r.id: r for r in card.batting}
        scores = [BatterScore(r.id, r.runs, r.balls) for r in card.batting]
        return [rows[s.player_id] for s in top_batters(scores, self._config.top_batters)]

    def _top_bowlers(self, card: InningsScorecardOut) -> list[BowlingRowOut]:
        rows = {r.id: r for r in card.bowling}
        scores = [BowlerScore(r.id, r.wickets, r.runs, _legal_balls(r.overs)) for r in card.bowling]
        return [rows[s.player_id] for s in top_bowlers(scores, self._config.top_bowlers)]

    def _zones(self, field: FieldViewOut) -> list[ReportZoneOut]:
        names = {z.id: z.name for z in field.zones}
        scored = [t for t in field.zone_totals if t.runs > 0]
        best = sorted(scored, key=lambda t: (-t.runs, t.zone))[: self._config.top_zones]
        return [
            ReportZoneOut(
                zone=t.zone,
                name=names[t.zone],
                runs=t.runs,
                balls=t.balls,
                boundaries=t.boundaries,
                runs_pct=t.runs_pct,
            )
            for t in best
        ]


def _legal_balls(overs: str) -> int:
    whole, _, part = overs.partition(".")
    return int(whole) * BALLS_PER_OVER + int(part or 0)


def _best_partnership(partnerships: Sequence[PartnershipOut]) -> PartnershipOut | None:
    """Most runs, then fewer balls, then the earlier wicket."""
    return min(partnerships, key=lambda p: (-p.runs, p.balls, p.wicket_number), default=None)
