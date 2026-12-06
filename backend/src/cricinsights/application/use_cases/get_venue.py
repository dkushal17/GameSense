"""Venue overview for the prototype match (A0, ADR 0012): facts and the ground's history."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from functools import cache

from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import (
    BowlerTypeOut,
    ChaseOut,
    PhotoOut,
    PitchReportOut,
    PitchTeamNoteOut,
    SourceOut,
    VenueHistoryOut,
    VenueOut,
)
from cricinsights.application.dto.venue import PitchDefaults, PitchReport, Source, VenueInfo
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.presenters import team_out
from cricinsights.domain.values.overs import Overs
from cricinsights.domain.venue.history import (
    BowlerType,
    StyleRules,
    TypeLine,
    VenueMatch,
    VenueProfile,
    venue_profile,
)

STYLES_SOURCE = Source(
    "ESPNcricinfo player profiles (bowling style)", "https://www.espncricinfo.com/"
)


def _pct(part: int, whole: int) -> int | None:
    if whole == 0:
        return None
    return int((Decimal(100 * part) / Decimal(whole)).quantize(Decimal("1"), ROUND_HALF_UP))


def _num(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def _source(s: Source) -> SourceOut:
    return SourceOut(**asdict(s))


_PITCH_OBSERVATION_FIELDS = (
    "number",
    "soil",
    "appearance",
    "grass_cover",
    "moisture",
    "expected_pace",
    "expected_spin",
)


def _pitch_report(
    report: PitchReport | None, record: MatchRecord, defaults: PitchDefaults
) -> PitchReportOut | None:
    first = record.plan_for(1)
    if first is None:
        return None
    team_a = team_out(record.match.sheet_for(first.batting_team_id))
    team_b = team_out(record.match.sheet_for(first.bowling_team_id))
    if report is None:
        return PitchReportOut(
            number=defaults.number,
            soil=defaults.soil,
            appearance=defaults.appearance,
            grass_cover=defaults.grass_cover,
            moisture=defaults.moisture,
            expected_pace=defaults.expected_pace,
            expected_spin=defaults.expected_spin,
            reported_at=record.match.start_time - timedelta(minutes=30),
            reporters=defaults.reporters,
            source=SourceOut(label=defaults.source_label, url="", licence=None),
            quote=defaults.quote,
            quote_source=SourceOut(label=defaults.quote_source_label, url="", licence=None),
            team_notes=[
                PitchTeamNoteOut(team=team_a, role="batting_first", text=defaults.batting_first),
                PitchTeamNoteOut(team=team_b, role="chasing", text=defaults.chasing),
            ],
            is_hypothetical=True,
            hypothetical_fields=list(_PITCH_OBSERVATION_FIELDS),
        )

    hypothetical: list[str] = []
    values: dict[str, int | str] = {}
    for field_name in _PITCH_OBSERVATION_FIELDS:
        val = getattr(report, field_name)
        if val is None:
            values[field_name] = getattr(defaults, field_name)
            hypothetical.append(field_name)
        else:
            values[field_name] = val

    return PitchReportOut(
        number=int(values["number"]),
        soil=str(values["soil"]),
        appearance=str(values["appearance"]),
        grass_cover=str(values["grass_cover"]),
        moisture=str(values["moisture"]),
        expected_pace=str(values["expected_pace"]),
        expected_spin=str(values["expected_spin"]),
        reported_at=report.reported_at,
        reporters=report.reporters,
        source=_source(report.source),
        quote=report.quote,
        quote_source=_source(report.quote_source),
        team_notes=[
            PitchTeamNoteOut(team=team_a, role="batting_first", text=report.batting_first),
            PitchTeamNoteOut(team=team_b, role="chasing", text=report.chasing),
        ],
        is_hypothetical=False,
        hypothetical_fields=hypothetical,
    )


class GetVenue:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        venue: VenueInfo | None,
        history: Callable[[], Sequence[VenueMatch]],
        styles: Callable[[], Mapping[str, str]],
        rules: StyleRules,
        powerplay_overs: int,
        pitch_defaults: PitchDefaults,
    ) -> None:
        self._catalog = catalog
        self._venue = venue
        self._history = history
        self._styles = styles
        self._rules = rules
        self._powerplay_overs = powerplay_overs
        self._pitch_defaults = pitch_defaults
        # History and styles are read once, on the first request.
        self._profile = cache(self._build_profile)

    def __call__(self, match_id: str) -> VenueOut | None:
        """``None`` for an unknown match or a match without a venue file."""
        record = self._catalog.get(match_id)
        if record is None or self._venue is None:
            return None
        v = self._venue
        before = record.match.start_time.date()
        return VenueOut(
            match_id=match_id,
            name=v.name,
            city=v.city,
            country=v.country,
            latitude=v.latitude,
            longitude=v.longitude,
            capacity=v.capacity,
            opened=v.opened,
            ends=list(v.ends),
            surface=v.surface,
            centre_pitches=v.centre_pitches,
            facts_source=_source(v.facts_source),
            photo=PhotoOut(**asdict(v.photo)) if v.photo else None,
            names_in_history=list(v.history_names),
            history=self._history_out(self._profile(before), before),
            pitch_report=_pitch_report(v.pitch_report, record, self._pitch_defaults),
        )

    def _build_profile(self, before: date) -> VenueProfile:
        return venue_profile(
            self._history(), before, self._styles(), self._rules, self._powerplay_overs
        )

    def _history_out(self, p: VenueProfile, before: date) -> VenueHistoryOut:
        assert self._venue is not None
        bowler_wickets = sum(t.wickets for t in p.by_type)
        all_balls = sum(t.legal_balls for t in p.by_type)
        known = sum(t.legal_balls for t in p.by_type if t.type is not BowlerType.UNKNOWN)
        chase = p.highest_chase
        return VenueHistoryOut(
            before=before.isoformat(),
            matches=p.matches,
            first_season=p.first_season,
            last_season=p.last_season,
            no_result=p.no_result,
            ties=p.ties,
            rain_affected=p.rain_affected,
            score_matches=p.score_matches,
            first_innings_avg=_num(p.first_innings_avg),
            second_innings_avg=_num(p.second_innings_avg),
            highest_chase=(
                ChaseOut(
                    team=chase.team,
                    opponent=chase.opponent,
                    runs=chase.runs,
                    wickets=chase.wickets,
                    season=chase.season,
                    date=chase.played_on.isoformat(),
                )
                if chase
                else None
            ),
            batting_first_wins=p.batting_first_wins,
            chasing_wins=p.chasing_wins,
            batting_first_pct=p.batting_first_pct,
            powerplay_avg=_num(p.powerplay_avg),
            powerplay_wickets_avg=_num(p.powerplay_wickets_avg),
            by_type=[self._type_out(t, bowler_wickets) for t in p.by_type],
            styles_known_pct=_pct(known, all_balls),
            source=_source(self._venue.history_source),
            styles_source=_source(STYLES_SOURCE),
        )

    def _type_out(self, t: TypeLine, all_wickets: int) -> BowlerTypeOut:
        return BowlerTypeOut(
            type=t.type.value,
            bowlers=t.bowlers,
            legal_balls=t.legal_balls,
            overs=str(Overs(t.legal_balls)),
            conceded=t.conceded,
            wickets=t.wickets,
            economy=None if t.economy is None else str(t.economy),
            strike_rate=None if t.strike_rate is None else str(t.strike_rate),
            dot_pct=_pct(t.dots, t.legal_balls),
            boundary_pct=_pct(t.boundaries, t.legal_balls),
            wicket_share_pct=_pct(t.wickets, all_wickets),
            small_sample=t.legal_balls < self._rules.min_balls_for_rates,
        )
