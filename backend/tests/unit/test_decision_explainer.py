"""Unit & full-match validation tests for A1 Micro-task 5 retrospective explanations."""

from __future__ import annotations

from pathlib import Path

from cricinsights.adapters.feeds.replay.commentary_file import load_commentary
from cricinsights.adapters.feeds.replay.cricsheet_loader import load_match_file
from cricinsights.adapters.feeds.replay.players_file import load_player_profiles
from cricinsights.adapters.llm import NullDecisionNarrator
from cricinsights.adapters.parsing.commentary_parser import CommentaryParser, load_phrase_map
from cricinsights.application.use_cases.explain_decisions import ExplainDecisions
from cricinsights.config import (
    REPO_ROOT,
    Settings,
    load_conditions_config,
    load_decision_config,
    load_decision_scoring_config,
    load_explanation_guardrail_config,
    load_field_zones,
    load_historical_features,
    load_pitch_defaults,
)
from cricinsights.domain.decisions.detector import (
    DecisionKind,
    DeliveryDecisionInput,
    DetectedDecision,
    MatchDecisionMetadata,
)
from cricinsights.domain.decisions.explainer import (
    ImmediateOutcomeObservation,
    RetrospectiveExplanation,
    build_structured_explanation,
    validate_narrative_guardrails,
    with_verified_llm_narrative,
)
from cricinsights.domain.decisions.scorer import (
    PitchDewContext,
    PreDecisionSituation,
    score_decision_factors,
)
from cricinsights.domain.venue.history import BowlerType


class _SafeFakeNarrator:
    def narrate(self, explanation: RetrospectiveExplanation) -> str | None:
        return (
            f"Aligning with pre-decision pressure at {explanation.ball_label}, "
            "the boundary attempt carried clear execution risk alongside the shorter pocket."
        )


class _UnsafeIntentNarrator:
    def narrate(self, explanation: RetrospectiveExplanation) -> str | None:
        return f"At {explanation.ball_label}, the batter wanted to smash the spinner."


class _UnsafePredictionNarrator:
    def narrate(self, explanation: RetrospectiveExplanation) -> str | None:
        return f"At {explanation.ball_label}, the chasing side will win in the next over."


def _setup_single_decision(
    *, runs_bat: int, is_six: bool, is_wicket: bool
) -> RetrospectiveExplanation:
    s = Settings()
    dec_cfg = load_decision_config(s.config_dir)
    score_cfg = load_decision_scoring_config(s.config_dir)
    guardrails = load_explanation_guardrail_config(s.config_dir)
    boundary = load_field_zones(s.config_dir).boundary

    decision = DetectedDecision(
        decision_id="dec:50:target_short",
        seq=50,
        innings_no=2,
        over_no=12,
        ball_label="12.1",
        role="batter",
        kind=DecisionKind.TARGETING_SHORTER_BOUNDARY,
        actor_id="bat1",
        actor_name="V Kohli",
        title="Targets shorter boundary",
        evidence=("Zone: Cover (outer)",),
        extracted_tags={"zone": "Cover", "aggressive": "true"},
    )
    sit = PreDecisionSituation(
        seq=50,
        innings_no=2,
        over_no=12,
        legal_balls_bowled=72,
        max_legal_balls=120,
        runs=100,
        wickets=2,
        target=190,
        phase="middle",
        current_run_rate=8.33,
        required_run_rate=11.25,
        balls_remaining=48,
        striker_id="bat1",
        striker_name="V Kohli",
        bowler_id="bwl1",
        bowler_name="Rashid Khan",
        bowler_type="spin",
        bowler_style="Legbreak googly",
        bowler_balls_bowled_before=12,
        max_balls_per_bowler=24,
        pressure_pi=66,
        pressure_band="high",
        dot_streak=3,
        balls_since_boundary=11,
        recent_wickets=0,
        recent_boundaries=0,
        previous_delivery_runs=0,
        previous_delivery_zone=None,
        previous_bowler_id="bwl0",
        previous_bowler_type="pace",
        decision_zone="Cover",
        decision_zone_depth="outer",
        field_cue_text=None,
        delivery_line_cue=None,
        delivery_length_cue=None,
        delivery_variation_cue=None,
        delivery_angle_cue=None,
        shot_cue="drive",
        boundary=boundary,
        pitch_dew=PitchDewContext(
            pitch_summary="Flat", dew_category="High", dew_score=5, dew_max_score=6
        ),
    )
    assessment = score_decision_factors(decision, sit, decision_cfg=dec_cfg, scoring_cfg=score_cfg)
    outcome = ImmediateOutcomeObservation(
        ball_label="12.1",
        runs_bat=runs_bat,
        is_boundary=is_six,
        is_four=False,
        is_six=is_six,
        is_wicket=is_wicket,
        is_wide=False,
        zone_name="Cover",
        zone_depth="outer",
        commentary_excerpt="Lofted over extra cover." if is_six else "Caught at deep cover.",
    )
    return build_structured_explanation(decision, assessment, outcome, guardrails=guardrails)


def test_outcome_remains_strictly_separate_from_tactical_reasoning() -> None:
    exp_six = _setup_single_decision(runs_bat=6, is_six=True, is_wicket=False)
    exp_out = _setup_single_decision(runs_bat=0, is_six=False, is_wicket=True)

    # All 5 reasoning sections + trade-offs + quality note stay identical despite opposite outcome.
    assert exp_six.what_decision == exp_out.what_decision
    assert exp_six.pre_decision_situation == exp_out.pre_decision_situation
    assert exp_six.supporting_factors == exp_out.supporting_factors
    assert exp_six.historical_evidence == exp_out.historical_evidence
    assert exp_six.trade_offs == exp_out.trade_offs
    assert exp_six.outcome_quality_note == exp_out.outcome_quality_note
    assert exp_six.immediate_observed_outcome != exp_out.immediate_observed_outcome
    assert "6 runs scored" in exp_six.immediate_observed_outcome
    assert "Wicket fell" in exp_out.immediate_observed_outcome


def test_guardrails_block_unverified_intent_and_predictions_with_safe_fallback() -> None:
    guardrails = load_explanation_guardrail_config(Settings().config_dir)
    base = _setup_single_decision(runs_bat=6, is_six=True, is_wicket=False)

    assert base.narrator_mode == "deterministic_template"
    ok_base, base_violations = validate_narrative_guardrails(
        base.concise_summary, guardrails=guardrails
    )
    assert ok_base and not base_violations

    # Null narrator keeps template.
    null_applied = with_verified_llm_narrative(
        base, NullDecisionNarrator().narrate(base), guardrails=guardrails
    )
    assert null_applied.narrator_mode == "deterministic_template"

    # Safe LLM summary accepted.
    verified = with_verified_llm_narrative(
        base, _SafeFakeNarrator().narrate(base), guardrails=guardrails
    )
    assert verified.narrator_mode == "llm_verified"
    assert "execution risk" in verified.concise_summary

    # Mind-reading LLM rejected -> fallback.
    fallback_intent = with_verified_llm_narrative(
        base, _UnsafeIntentNarrator().narrate(base), guardrails=guardrails
    )
    assert fallback_intent.narrator_mode == "deterministic_fallback"
    assert fallback_intent.concise_summary == base.concise_summary

    # Future prediction LLM rejected -> fallback.
    fallback_future = with_verified_llm_narrative(
        base, _UnsafePredictionNarrator().narrate(base), guardrails=guardrails
    )
    assert fallback_future.narrator_mode == "deterministic_fallback"
    assert fallback_future.concise_summary == base.concise_summary


def test_explain_decisions_use_case_on_ipl_2026_final_and_prefix_isolation() -> None:
    s = Settings()
    loaded = load_match_file(s.match_file)
    zones = load_field_zones(s.config_dir)
    style_rules = load_conditions_config(s.config_dir)
    dec_cfg = load_decision_config(s.config_dir)
    score_cfg = load_decision_scoring_config(s.config_dir)
    guardrails = load_explanation_guardrail_config(s.config_dir)
    pitch_defaults = load_pitch_defaults(s.config_dir)
    historical = load_historical_features(REPO_ROOT / "ml" / "data" / "features_1535465.json")

    commentary_path = Path(__file__).parents[2] / "data" / "commentary" / "1535465.txt"
    players_path = Path(__file__).parents[2] / "data" / "players" / "1535465.yaml"
    parser = CommentaryParser(load_phrase_map(s.config_dir, zones), zones)
    rec, events = load_commentary(commentary_path, loaded.record, loaded.events, parser)
    rec = load_player_profiles(players_path, rec)

    styles: dict[str, str | None] = {}
    captains: dict[str, tuple[str, str]] = {}
    for sh in (rec.match.home, rec.match.away):
        for entry in sh.players:
            styles[entry.player.id] = entry.player.bowling_style
            if entry.is_captain:
                captains[sh.team.id] = (entry.player.id, entry.player.name)

    subs_by_seq = {sub.seq: sub for sub in rec.impact_subs}
    inputs: list[DeliveryDecisionInput] = []
    for ev in events:
        plan = rec.plan_for(ev.innings_no)
        assert plan is not None
        bowl_team = rec.match.sheet_for(plan.bowling_team_id).team
        cap_id, cap_name = captains.get(bowl_team.id, (None, None))
        bid, sid = str(ev.bowler_id), str(ev.striker_id)
        raw_style = styles.get(bid)
        b_type_enum = style_rules.type_of(raw_style)
        b_type: str = (
            "pace"
            if b_type_enum is BowlerType.PACE
            else ("spin" if b_type_enum is BowlerType.SPIN else "unknown")
        )
        sub = subs_by_seq.get(ev.seq)
        zone_id = ev.placement.zone if ev.placement else None
        inputs.append(
            DeliveryDecisionInput(
                seq=ev.seq,
                innings_no=ev.innings_no,
                over_no=ev.over_no,
                ball_in_over=ev.ball_in_over,
                legal_ball=ev.legal_ball,
                label=f"{ev.over_no}.{ev.ball_in_over}",
                batting_team_id=plan.batting_team_id,
                bowling_team_id=plan.bowling_team_id,
                bowling_team_name=bowl_team.short_name,
                captain_id=cap_id,
                captain_name=cap_name,
                striker_id=sid,
                striker_name=rec.names[sid],
                bowler_id=bid,
                bowler_name=rec.names[bid],
                bowler_type=b_type,  # type: ignore[arg-type]
                bowler_style=raw_style,
                runs_bat=ev.runs_bat,
                is_boundary=ev.is_boundary,
                is_four=ev.is_boundary and ev.runs_bat == 4,
                is_six=ev.is_boundary and ev.runs_bat == 6,
                is_wicket=ev.wicket is not None,
                is_wide=ev.extras_type == "wide",
                zone_name=zones.zone(zone_id).name if zone_id is not None else None,
                zone_depth=ev.placement.depth if ev.placement else None,
                commentary=ev.commentary or "",
                impact_sub_in_name=rec.names[sub.player_in_id] if sub else None,
                impact_sub_out_name=rec.names[sub.player_out_id] if sub else None,
            )
        )

    toss = rec.match.toss
    assert toss is not None
    meta = MatchDecisionMetadata(
        toss_winner_id=toss.winner_team_id,
        toss_winner_name=rec.match.sheet_for(toss.winner_team_id).team.short_name,
        toss_decision=toss.decision.value,
        boundary=zones.boundary,
    )
    pitch_dew = PitchDewContext(
        pitch_summary=pitch_defaults.appearance,
        expected_pace=pitch_defaults.expected_pace,
        expected_spin=pitch_defaults.expected_spin,
        dew_category="Unavailable",
    )

    uc = ExplainDecisions(
        decision_cfg=dec_cfg,
        scoring_cfg=score_cfg,
        guardrails=guardrails,
        historical=historical,
        narrator=NullDecisionNarrator(),
    )
    full = uc.execute(inputs, meta, pitch_dew=pitch_dew)
    assert len(full) > 900
    for exp in full:
        ok, issues = validate_narrative_guardrails(exp.concise_summary, guardrails=guardrails)
        assert ok, f"Violation on {exp.decision_id}: {issues}"
        assert exp.what_decision
        assert exp.pre_decision_situation
        assert exp.supporting_factors
        assert exp.historical_evidence
        assert exp.trade_offs
        assert exp.immediate_observed_outcome

    # Replay prefix invariant: explanations up to seq 124 use ZERO data past seq 124.
    prefix = uc.execute(inputs, meta, up_to_seq=124, pitch_dew=pitch_dew)
    assert prefix == tuple(e for e in full if e.seq <= 124)
