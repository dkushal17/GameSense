"""A1 decisions for the replay (ADR 0013, PA.21): built from the balls replayed so far.

The replay timeline becomes the detector's input; explanations use only balls up to
the replay position (or ``seq``), and historical figures come from the pre-cut-off
feature tables. Nothing after the evaluated ball is read.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from uuid import UUID

from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.dto.match_record import MatchRecord
from cricinsights.application.dto.read_models import (
    BoundaryOut,
    DecisionBriefOut,
    DecisionContextOut,
    DecisionFactorOut,
    DecisionOut,
    DecisionsOut,
    DecisionZoneOut,
)
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.match_catalog_port import MatchCatalogPort
from cricinsights.application.timeline import effective_events
from cricinsights.application.use_cases.explain_decisions import (
    ExplainDecisions,
    ExplainedDecision,
)
from cricinsights.domain.decisions.detector import (
    DecisionConfig,
    DeliveryDecisionInput,
    MatchDecisionMetadata,
)
from cricinsights.domain.fieldview.zones import FieldZones
from cricinsights.domain.values.overs import BALLS_PER_OVER, Overs
from cricinsights.domain.venue.history import BowlerType, StyleRules

PressureLookup = Callable[[str], Mapping[int, tuple[int, str]]]
_CACHE_SIZE = 32
_Cached = tuple[ExplainedDecision, ...]


class GetDecisions:
    def __init__(
        self,
        catalog: MatchCatalogPort,
        store: EventStorePort,
        zones: FieldZones,
        styles: Callable[[], Mapping[str, str]],
        style_rules: StyleRules,
        explainer: ExplainDecisions,
        pressure_after: PressureLookup,
        config_version: str,
    ) -> None:
        self._catalog = catalog
        self._store = store
        self._zones = zones
        self._styles = styles
        self._rules = style_rules
        self._explainer = explainer
        self._pressure_after = pressure_after
        self._version = config_version
        # (match, evaluated ball, stored events) -> explanations. Same events, same
        # result (the pipeline is deterministic); a correction or reset changes the key.
        self._cache: dict[tuple[str, int, int], _Cached] = {}

    def __call__(
        self,
        match_id: str,
        at_seq: int | None = None,
        ball: int | None = None,
        with_index: bool = True,
    ) -> DecisionsOut | None:
        """Decisions from balls up to the replay position (or ``at_seq``, never later).

        ``index`` lists them all briefly; ``decisions`` explains those of ``ball`` only.
        """
        record = self._catalog.get(match_id)
        if record is None:
            return None
        stored = effective_events(self._store.list(UUID(record.match.id)))
        last = max((e.seq for e in stored), default=0)
        eval_seq = last if at_seq is None else min(max(0, at_seq), last)
        played = [e for e in stored if e.seq <= eval_seq]
        key = (match_id, eval_seq, len(self._store.list(UUID(record.match.id))))
        explained = self._cache.get(key)
        if explained is None:
            inputs = [self._input(record, e) for e in played]
            explained = (
                self._explainer.explain(
                    inputs,
                    self._meta(record),
                    up_to_seq=eval_seq,
                    pressure_before_seq=self._pressure_before(match_id, played),
                )
                if inputs
                else self._toss_only(record)
            )
            if len(self._cache) >= _CACHE_SIZE:
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = explained
        b = self._zones.boundary
        return DecisionsOut(
            match_id=match_id,
            last_seq=eval_seq,
            config_version=self._version,
            min_historical_sample=self._explainer.decision_config.min_historical_sample,
            boundary=(
                BoundaryOut(
                    straight_m=b.straight_m,
                    behind_m=b.behind_m,
                    off_square_m=b.off_square_m,
                    leg_square_m=b.leg_square_m,
                    illustrative=b.illustrative,
                    note=b.note,
                )
                if b
                else None
            ),
            zones=[
                DecisionZoneOut(id=z.id, name=z.name, start=z.start, end=z.end)
                for z in self._zones.zones
            ],
            index=[
                DecisionBriefOut(
                    decision_id=e.decision_id,
                    seq=e.seq,
                    innings_no=e.innings_no,
                    ball_label=e.ball_label,
                    role=e.role,
                    kind=e.kind.value,
                    actor_id=e.actor_id,
                    actor_name=e.actor_name,
                    title=e.title,
                )
                for _, _, e in (explained if with_index else ())
            ],
            ball=ball,
            decisions=[self._out(x) for x in explained if ball is not None and x[2].seq == ball],
        )

    # --- inputs -------------------------------------------------------------------

    def _toss_only(self, record: MatchRecord) -> tuple[ExplainedDecision, ...]:
        """Before the first ball only the toss decision is observable."""
        return self._explainer.explain([], self._meta(record))

    def _meta(self, record: MatchRecord) -> MatchDecisionMetadata:
        toss = record.match.toss
        teams = {s.team.id: s.team.name for s in (record.match.home, record.match.away)}
        return MatchDecisionMetadata(
            toss_winner_id=toss.winner_team_id if toss else None,
            toss_winner_name=teams.get(toss.winner_team_id) if toss else None,
            toss_decision=toss.decision.value if toss else None,
            boundary=self._zones.boundary,
        )

    def _style(self, record: MatchRecord, player_id: str) -> str | None:
        for sheet in (record.match.home, record.match.away):
            for entry in sheet.players:
                if entry.player.id == player_id and entry.player.bowling_style:
                    return entry.player.bowling_style
        return self._styles().get(player_id)

    def _input(self, record: MatchRecord, e: BallEvent) -> DeliveryDecisionInput:
        names = record.names
        plan = record.plan_for(e.innings_no)
        batting_id = plan.batting_team_id if plan else ""
        bowling_id = plan.bowling_team_id if plan else ""
        sheets = {s.team.id: s for s in (record.match.home, record.match.away)}
        bowling = sheets.get(bowling_id)
        captain = (
            next((x.player for x in bowling.players if x.is_captain), None) if bowling else None
        )
        bowler = str(e.bowler_id)
        style = self._style(record, bowler)
        kind = self._rules.type_of(style)
        zone = self._zone_name(e.placement.zone if e.placement else None)
        sub = next((s for s in record.impact_subs if s.seq == e.seq), None)
        four = e.is_boundary and e.runs_bat == 4
        six = e.is_boundary and e.runs_bat == 6
        return DeliveryDecisionInput(
            seq=e.seq,
            innings_no=e.innings_no,
            over_no=e.over_no,
            ball_in_over=e.ball_in_over,
            legal_ball=e.legal_ball,
            label=f"{e.over_no}.{e.ball_in_over}",
            batting_team_id=batting_id,
            bowling_team_id=bowling_id,
            bowling_team_name=bowling.team.name if bowling else "",
            captain_id=captain.id if captain else None,
            captain_name=captain.name if captain else None,
            striker_id=str(e.striker_id),
            striker_name=names.get(str(e.striker_id), "Batter"),
            bowler_id=bowler,
            bowler_name=names.get(bowler, "Bowler"),
            bowler_type="unknown" if kind is BowlerType.UNKNOWN else kind.value,  # type: ignore[arg-type]
            bowler_style=style,
            runs_bat=e.runs_bat,
            is_boundary=e.is_boundary,
            is_four=four,
            is_six=six,
            is_wicket=e.wicket is not None,
            is_wide=e.extras_type == "wide",
            zone_name=zone,
            zone_depth=e.placement.depth if e.placement else None,
            commentary=e.commentary or "",
            impact_sub_in_name=names.get(sub.player_in_id) if sub else None,
            impact_sub_out_name=names.get(sub.player_out_id) if sub else None,
        )

    def _zone_name(self, zone_id: int | None) -> str | None:
        return next((z.name for z in self._zones.zones if z.id == zone_id), None)

    def _pressure_before(
        self, match_id: str, played: list[BallEvent]
    ) -> dict[int, tuple[int, str]]:
        """Pressure just before each ball: the reading after the previous legal ball.

        Readings after ball ``k`` depend only on balls up to ``k``, so a ball never sees
        its own outcome or any later one.
        """
        after = self._pressure_after(match_id)
        out: dict[int, tuple[int, str]] = {}
        latest: dict[int, tuple[int, str]] = {}
        for e in played:
            if e.innings_no in latest:
                out[e.seq] = latest[e.innings_no]
            if e.seq in after:
                latest[e.innings_no] = after[e.seq]
        return out

    # --- output -------------------------------------------------------------------

    def _side(self, zone: str | None) -> tuple[float | None, str | None]:
        b = self._zones.boundary
        if b is None or zone is None:
            return None, None
        cfg: DecisionConfig = self._explainer.decision_config
        if zone in cfg.square_off_zones:
            return b.off_square_m, "square off side"
        if zone in cfg.square_leg_zones:
            return b.leg_square_m, "square leg side"
        if zone in cfg.behind_zones:
            return b.behind_m, "behind the wicket"
        return b.straight_m, "straight"

    def _out(self, x: ExplainedDecision) -> DecisionOut:
        dec, assess, exp = x
        s = assess.situation
        zone_m, side = self._side(s.decision_zone)
        zone_id = next((z.id for z in self._zones.zones if z.name == s.decision_zone), None)
        return DecisionOut(
            decision_id=exp.decision_id,
            seq=exp.seq,
            innings_no=exp.innings_no,
            over_no=exp.over_no,
            ball_label=exp.ball_label,
            role=exp.role,
            kind=exp.kind.value,
            actor_id=exp.actor_id,
            actor_name=exp.actor_name,
            title=exp.title,
            concise_summary=exp.concise_summary,
            what_decision=exp.what_decision,
            pre_decision_situation=exp.pre_decision_situation,
            supporting_factors=list(exp.supporting_factors),
            historical_evidence=list(exp.historical_evidence),
            trade_offs=list(exp.trade_offs),
            immediate_observed_outcome=exp.immediate_observed_outcome,
            outcome_quality_note=exp.outcome_quality_note,
            narrator_mode=exp.narrator_mode,
            verified_intent_statement=exp.verified_intent_statement,
            insufficient_data_notes=list(exp.insufficient_data_notes),
            factors=[
                DecisionFactorOut(
                    key=f.factor_key,
                    label=f.label,
                    stance=f.stance.value,
                    is_historical=f.is_historical,
                    sample_size=f.sample_size,
                    sample_unit=f.sample_unit,
                    min_sample_required=f.min_sample_required,
                    data_source=f.data_source,
                    summary=f.summary,
                )
                for f in assess.factors
            ],
            context=DecisionContextOut(
                phase=s.phase,
                score=f"{s.runs}/{s.wickets}",
                overs=str(Overs(s.legal_balls_bowled)),
                target=s.target,
                current_run_rate=s.current_run_rate,
                required_run_rate=s.required_run_rate,
                pressure_pi=s.pressure_pi,
                pressure_band=s.pressure_band,
                striker_id=s.striker_id,
                striker_name=s.striker_name,
                bowler_id=s.bowler_id,
                bowler_name=s.bowler_name,
                bowler_type=s.bowler_type,
                bowler_style=s.bowler_style,
                bowler_overs_before=str(Overs(s.bowler_balls_bowled_before)),
                bowler_quota_overs=s.max_balls_per_bowler // BALLS_PER_OVER,
                zone_id=zone_id,
                zone_name=s.decision_zone,
                zone_depth=s.decision_zone_depth,
                zone_boundary_m=zone_m,
                zone_boundary_side=side,
                field_cue=s.field_cue_text,
                line=s.delivery_line_cue,
                length=s.delivery_length_cue,
                variation=s.delivery_variation_cue,
                angle=s.delivery_angle_cue,
                shot=s.shot_cue,
            ),
            evidence=list(dec.evidence),
        )
