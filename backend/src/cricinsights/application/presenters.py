"""Turn domain state into read models. Pure functions, shared by the read use cases."""

from __future__ import annotations

from fractions import Fraction

from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import (
    BatterNowOut,
    BattingRowOut,
    BowlerNowOut,
    BowlingRowOut,
    ChartPointOut,
    ExtrasOut,
    FallOfWicketOut,
    ImpactPlayerOut,
    InningsChartOut,
    InningsPressureOut,
    InningsScorecardOut,
    InningsScoreOut,
    LiveHeaderOut,
    MatchInfoOut,
    MatchStatusName,
    MatchSummaryOut,
    PartnershipBatterOut,
    PartnershipNowOut,
    PartnershipOut,
    PlayerOut,
    PressureBandOut,
    PressurePointOut,
    TeamOut,
    TeamSheetOut,
)
from cricinsights.domain.models.innings import InningsState
from cricinsights.domain.models.match import LineupEntry, TeamSheet, TossDecision
from cricinsights.domain.pressure.bands import Bands
from cricinsights.domain.pressure.pressure_index import PressureConfig, PressureReading
from cricinsights.domain.pressure.reasons import band_change_reason
from cricinsights.domain.scoring.charts import build_series
from cricinsights.domain.scoring.partnerships import build_partnerships
from cricinsights.domain.scoring.scorecard import build_scorecard
from cricinsights.domain.values.run_rate import RunRate


def team_out(sheet: TeamSheet) -> TeamOut:
    return TeamOut(id=sheet.team.id, name=sheet.team.name, short_name=sheet.team.short_name)


def innings_score(state: InningsState) -> InningsScoreOut:
    return InningsScoreOut(
        innings_no=state.innings_no,
        team_id=state.batting_team_id,
        runs=state.runs,
        wickets=state.wickets,
        overs=str(state.overs_bowled),
        is_complete=state.is_complete,
    )


def toss_text(record: MatchRecord) -> str | None:
    toss = record.match.toss
    if toss is None:
        return None
    winner = record.match.sheet_for(toss.winner_team_id).team.name
    choice = "bat" if toss.decision is TossDecision.BAT else "field"
    return f"{winner} won the toss and chose to {choice}"


def match_status(
    record: MatchRecord, states: tuple[InningsState, ...]
) -> tuple[MatchStatusName, str]:
    if not states:
        return "upcoming", toss_text(record) or "Match yet to begin"
    last = states[-1]
    batting = record.match.sheet_for(last.batting_team_id).team
    if last.is_complete:
        if last.innings_no >= len(record.innings):
            return "completed", record.result or "Match over"
        chasing = record.match.opponent_of(last.batting_team_id).team
        return "innings_break", f"Innings break · {chasing.short_name} need {last.runs + 1} to win"
    if last.target is not None:
        needed = last.runs_needed or 0
        balls = last.balls_left
        return "live", (
            f"{batting.short_name} need {needed} run{'s' if needed != 1 else ''} "
            f"from {balls} ball{'s' if balls != 1 else ''}"
        )
    return "live", toss_text(record) or f"{batting.short_name} batting"


def match_summary(record: MatchRecord, states: tuple[InningsState, ...]) -> MatchSummaryOut:
    status, text = match_status(record, states)
    m = record.match
    return MatchSummaryOut(
        id=m.id,
        series_name=m.series_name,
        status=status,
        status_text=text,
        home=team_out(m.home),
        away=team_out(m.away),
        scores=[innings_score(s) for s in states],
        venue=m.venue.name,
        start_date=m.start_time.date().isoformat(),
    )


def live_header(record: MatchRecord, states: tuple[InningsState, ...]) -> LiveHeaderOut | None:
    if not states:
        return None
    s = states[-1]
    names = record.names
    batters = [
        BatterNowOut(
            id=b.player_id,
            name=names.get(b.player_id, b.player_id),
            runs=b.runs,
            balls=b.balls,
            fours=b.fours,
            sixes=b.sixes,
            on_strike=pid == s.striker_id,
        )
        for pid in (s.striker_id, s.non_striker_id)
        if pid is not None and (b := s.batter(pid)) is not None
    ]
    bowler = None
    if s.bowler_id is not None and (fig := s.bowler(s.bowler_id)) is not None:
        bowler = BowlerNowOut(
            id=fig.player_id,
            name=names.get(fig.player_id, fig.player_id),
            overs=str(fig.overs),
            maidens=fig.maidens,
            runs=fig.runs,
            wickets=fig.wickets,
            economy=str(fig.economy),
        )
    p = s.current_partnership
    rrr = s.required_run_rate
    chasing = s.target is not None
    return LiveHeaderOut(
        innings_no=s.innings_no,
        batting_team=team_out(record.match.sheet_for(s.batting_team_id)),
        bowling_team=team_out(record.match.sheet_for(s.bowling_team_id)),
        runs=s.runs,
        wickets=s.wickets,
        overs=str(s.overs_bowled),
        current_run_rate=str(s.current_run_rate),
        target=s.target,
        runs_needed=s.runs_needed,
        balls_left=s.balls_left if chasing else None,
        required_run_rate=None if rrr is None else str(rrr),
        batters=batters,
        bowler=bowler,
        this_over=list(s.this_over),
        partnership=None if p is None else PartnershipNowOut(runs=p.runs, balls=p.balls),
        first_innings=innings_score(states[0]) if s.innings_no > 1 else None,
    )


def _player_out(e: LineupEntry) -> PlayerOut:
    return PlayerOut(
        id=e.player.id,
        name=e.player.name,
        batting_order=e.batting_order,
        is_captain=e.is_captain,
        is_keeper=e.is_keeper,
    )


def match_info(record: MatchRecord, last_seq: int) -> MatchInfoOut:
    """Match facts. Each team's XI excludes its impact player, who appears only once the
    substitution has been made (``seq <= last_seq``), so the replay never gives it away."""
    m = record.match
    names = record.names
    subs_in = {s.player_in_id for s in record.impact_subs}

    def impact(sheet: TeamSheet) -> ImpactPlayerOut | None:
        sub = next(
            (s for s in record.impact_subs if s.team_id == sheet.team.id and s.seq <= last_seq),
            None,
        )
        if sub is None:
            return None
        entry = next(e for e in sheet.players if e.player.id == sub.player_in_id)
        return ImpactPlayerOut(
            player=_player_out(entry),
            replaced_id=sub.player_out_id,
            replaced=names.get(sub.player_out_id, sub.player_out_id),
            innings_no=sub.innings_no,
            over=sub.over_no + 1,
        )

    return MatchInfoOut(
        venue=m.venue.name,
        city=m.venue.city,
        start_time=m.start_time.isoformat(),
        start_time_known=record.start_time_known,
        toss=toss_text(record),
        umpires=list(m.umpires),
        result=record.result,
        teams=[
            TeamSheetOut(
                team=team_out(sheet),
                players=[
                    _player_out(e)
                    for e in sorted(sheet.players, key=lambda e: e.batting_order)
                    if e.player.id not in subs_in
                ],
                impact_player=impact(sheet),
            )
            for sheet in (m.home, m.away)
        ],
    )


def innings_scorecard(record: MatchRecord, state: InningsState) -> InningsScorecardOut:
    names = record.names
    sheet = record.match.sheet_for(state.batting_team_id)
    order = [p.id for p in sheet.batting_order()]
    card = build_scorecard(state, order, names)
    return InningsScorecardOut(
        innings_no=state.innings_no,
        batting_team=team_out(sheet),
        bowling_team=team_out(record.match.sheet_for(state.bowling_team_id)),
        runs=state.runs,
        wickets=state.wickets,
        overs=str(card.overs),
        run_rate=str(card.run_rate),
        batting=[
            BattingRowOut(
                id=r.player_id,
                name=r.name,
                dismissal=r.dismissal,
                is_out=r.is_out,
                runs=r.runs,
                balls=r.balls,
                fours=r.fours,
                sixes=r.sixes,
                strike_rate="-" if r.strike_rate is None else f"{r.strike_rate:.2f}",
            )
            for r in card.batting
        ],
        yet_to_bat=[names.get(pid, pid) for pid in card.yet_to_bat],
        bowling=[
            BowlingRowOut(
                id=r.player_id,
                name=r.name,
                overs=str(r.overs),
                maidens=r.maidens,
                runs=r.runs,
                wickets=r.wickets,
                economy=str(r.economy),
                dots=r.dots,
                wides=r.wides,
                noballs=r.noballs,
            )
            for r in card.bowling
        ],
        extras=ExtrasOut(
            byes=card.extras.byes,
            legbyes=card.extras.legbyes,
            wides=card.extras.wides,
            noballs=card.extras.noballs,
            penalty=card.extras.penalty,
            total=card.extras.total,
        ),
        fall_of_wickets=[
            FallOfWicketOut(
                wicket_number=f.wicket_number, runs=f.runs, name=f.name, overs=str(f.overs)
            )
            for f in card.fall_of_wickets
        ],
        partnerships=[
            PartnershipOut(
                wicket_number=p.wicket_number,
                runs=p.runs,
                balls=p.balls,
                run_rate=str(p.run_rate),
                extras=p.extras,
                batter_a=PartnershipBatterOut(
                    id=p.batter_a.player_id,
                    name=names.get(p.batter_a.player_id, p.batter_a.player_id),
                    runs=p.batter_a.runs,
                    balls=p.batter_a.balls,
                    share_pct=float(p.batter_a.share_pct),
                ),
                batter_b=PartnershipBatterOut(
                    id=p.batter_b.player_id,
                    name=names.get(p.batter_b.player_id, p.batter_b.player_id),
                    runs=p.batter_b.runs,
                    balls=p.batter_b.balls,
                    share_pct=float(p.batter_b.share_pct),
                ),
                is_unbroken=p.is_unbroken,
            )
            for p in build_partnerships(state)
        ],
    )


def innings_chart(record: MatchRecord, state: InningsState) -> InningsChartOut:
    series = build_series(state)
    return InningsChartOut(
        innings_no=state.innings_no,
        team=team_out(record.match.sheet_for(state.batting_team_id)),
        points=[
            ChartPointOut(
                over=p.over,
                runs=p.runs_in_over,
                wickets=p.wickets_in_over,
                cumulative_runs=p.cumulative_runs,
                cumulative_wickets=p.cumulative_wickets,
                run_rate=_as_float(p.current_run_rate),
                required_run_rate=None
                if p.required_run_rate is None
                else _as_float(p.required_run_rate),
            )
            for p in series.points
        ],
    )


def _as_float(rate: RunRate) -> float | None:
    return None if rate.value is None else float(rate.value)


# --- Pressure Index (B8) -------------------------------------------------------------

_COMPONENT_DIGITS = 3
_RATE_DIGITS = 2


def pressure_point(reading: PressureReading, config: PressureConfig) -> PressurePointOut:
    return PressurePointOut(
        seq=reading.seq,
        innings_no=reading.innings_no,
        legal_ball=reading.overs.legal_balls,
        overs=str(reading.overs),
        pi=reading.pi,
        band=reading.band,
        d=round(float(reading.dots), _COMPONENT_DIGITS),
        b=round(float(reading.drought), _COMPONENT_DIGITS),
        r=round(float(reading.rate), _COMPONENT_DIGITS),
        w=round(float(reading.wickets), _COMPONENT_DIGITS),
        dot_streak=reading.dot_streak,
        balls_since_boundary=reading.balls_since_boundary,
        recent_wickets=reading.recent_wickets,
        run_rate=round(float(reading.current_rate), _RATE_DIGITS),
        required_run_rate=_optional_rate(reading.required_rate),
        par_run_rate=_optional_rate(reading.par_rate),
        wicket=reading.wicket_fell,
        reason=band_change_reason(reading, config),
    )


def _optional_rate(value: Fraction | None) -> float | None:
    return None if value is None else round(float(value), _RATE_DIGITS)


def innings_pressure_out(
    record: MatchRecord,
    innings_no: int,
    batting_team_id: str,
    readings: tuple[PressureReading, ...],
    config: PressureConfig,
) -> InningsPressureOut:
    points = [pressure_point(r, config) for r in readings]
    reasons = [p.reason for p in points if p.reason is not None]
    return InningsPressureOut(
        innings_no=innings_no,
        team=team_out(record.match.sheet_for(batting_team_id)),
        points=points,
        latest_reason=reasons[-1] if reasons else None,
    )


def pressure_bands(bands: Bands) -> list[PressureBandOut]:
    return [PressureBandOut(name=b.name, min=b.low, max=b.high) for b in bands.bands]
