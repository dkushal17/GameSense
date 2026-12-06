"""Structured retrospective tactical decision explanations (A1 Micro-task 5).

Pure Python stdlib only. Converts a detected decision, pre-decision context,
11 scored factors (from Micro-task 4), and separated immediate outcome into a
6-section retrospective explanation without claiming unverified player intent
or making future predictions/recommendations.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from cricinsights.domain.decisions.detector import (
    DecisionKind,
    DecisionRole,
    DeliveryDecisionInput,
    DetectedDecision,
)
from cricinsights.domain.decisions.scorer import (
    DecisionFactorAssessment,
    FactorStance,
    PreDecisionSituation,
    ScoredFactor,
)

DEFAULT_OUTCOME_QUALITY_NOTE = (
    "A successful outcome does not automatically mean a sound pre-decision choice, "
    "and an unsuccessful outcome does not automatically mean a poor decision."
)

DEFAULT_BANNED_INTENT_PHRASES: tuple[str, ...] = (
    "intended to",
    "wanted to",
    "hoped to",
    "hoping to",
    "meant to",
    "tried to target",
    "decided in his head",
    "knew the batter would",
    "knew the bowler would",
    "in his mind",
)

DEFAULT_BANNED_FUTURE_PHRASES: tuple[str, ...] = (
    "will win",
    "will lose",
    "will score",
    "next ball",
    "next over",
    "should bowl",
    "should hit",
    "ought to",
    "we recommend",
    "is likely to happen",
    "predict ",
    "prediction",
)

NarratorMode = Literal["deterministic_template", "llm_verified", "deterministic_fallback"]


@dataclass(frozen=True, slots=True)
class ExplanationGuardrailConfig:
    """Config-driven epistemic guardrails for retrospective AI explanations."""

    outcome_quality_note: str = DEFAULT_OUTCOME_QUALITY_NOTE
    banned_intent_phrases: tuple[str, ...] = DEFAULT_BANNED_INTENT_PHRASES
    banned_future_phrases: tuple[str, ...] = DEFAULT_BANNED_FUTURE_PHRASES


@dataclass(frozen=True, slots=True)
class ImmediateOutcomeObservation:
    """Observed post-release outcome, kept strictly separate from tactical reasoning."""

    ball_label: str
    runs_bat: int
    is_boundary: bool
    is_four: bool
    is_six: bool
    is_wicket: bool
    is_wide: bool
    zone_name: str | None
    zone_depth: Literal["inner", "outer"] | None
    commentary_excerpt: str | None = None

    @classmethod
    def from_delivery(cls, d: DeliveryDecisionInput) -> ImmediateOutcomeObservation:
        text = " ".join((d.commentary or "").split())
        excerpt = (text[:157] + "...") if len(text) > 160 else (text or None)
        return cls(
            ball_label=d.label,
            runs_bat=d.runs_bat,
            is_boundary=d.is_boundary,
            is_four=d.is_four,
            is_six=d.is_six,
            is_wicket=d.is_wicket,
            is_wide=d.is_wide,
            zone_name=d.zone_name,
            zone_depth=d.zone_depth,
            commentary_excerpt=excerpt,
        )

    @classmethod
    def for_toss(
        cls, *, toss_winner: str | None, toss_decision: str | None
    ) -> ImmediateOutcomeObservation:
        note = (
            f"{toss_winner} elected to {toss_decision} first; match outcome not used."
            if toss_winner and toss_decision
            else "Toss conducted prior to first delivery."
        )
        return cls(
            ball_label="0.0",
            runs_bat=0,
            is_boundary=False,
            is_four=False,
            is_six=False,
            is_wicket=False,
            is_wide=False,
            zone_name=None,
            zone_depth=None,
            commentary_excerpt=note,
        )


@dataclass(frozen=True, slots=True)
class RetrospectiveExplanation:
    """Complete 6-part structured retrospective tactical explanation (A1 MT.5)."""

    decision_id: str
    seq: int
    innings_no: int
    over_no: int
    ball_label: str
    role: DecisionRole
    kind: DecisionKind
    actor_id: str
    actor_name: str
    title: str
    # --- 6 required structured sections ---
    what_decision: str
    pre_decision_situation: str
    supporting_factors: tuple[str, ...]
    historical_evidence: tuple[str, ...]
    trade_offs: tuple[str, ...]
    immediate_observed_outcome: str
    # --- Outcome independence & concise verified narrative ---
    outcome_quality_note: str
    concise_summary: str
    narrator_mode: NarratorMode
    verified_intent_statement: str | None
    insufficient_data_notes: tuple[str, ...]
    scored_factors: tuple[ScoredFactor, ...]


def validate_narrative_guardrails(
    text: str,
    *,
    guardrails: ExplanationGuardrailConfig | None = None,
    allow_intent_statement: bool = False,
) -> tuple[bool, tuple[str, ...]]:
    """Reject text containing fabricated player mind-reading or future predictions."""
    cfg = guardrails or ExplanationGuardrailConfig()
    lowered = text.lower().strip()
    if not lowered:
        return False, ("empty_narrative",)
    violations: list[str] = []
    if not allow_intent_statement:
        for phrase in cfg.banned_intent_phrases:
            if phrase.lower() in lowered:
                violations.append(f"banned_intent:{phrase}")
    for phrase in cfg.banned_future_phrases:
        if phrase.lower() in lowered:
            violations.append(f"banned_future:{phrase}")
    return len(violations) == 0, tuple(violations)


def _format_what_decision(
    decision: DetectedDecision,
    *,
    verified_intent_statement: str | None,
) -> str:
    ev_text = "; ".join(decision.evidence[:2]) if decision.evidence else "Match feed cue"
    base = (
        f"At {decision.ball_label} (Innings {decision.innings_no}), {decision.role} "
        f"{decision.actor_name}: {decision.title} ({ev_text})."
    )
    if verified_intent_statement:
        return f"{base} Verified statement: {verified_intent_statement}"
    return (
        f"{base} Interpretation below reflects observable pre-decision context rather than "
        "confirmed player intent."
    )


def _format_pre_situation(sit: PreDecisionSituation, decision: DetectedDecision) -> str:
    if decision.kind == DecisionKind.TOSS_DECISION:
        pitch = (
            sit.pitch_dew.pitch_summary
            if sit.pitch_dew and sit.pitch_dew.pitch_summary
            else "Standard venue conditions"
        )
        dew = (
            f"dew risk {sit.pitch_dew.dew_category}"
            if sit.pitch_dew and sit.pitch_dew.dew_category
            else "dew risk unavailable"
        )
        b = sit.boundary
        dims = (
            f"boundaries {b.straight_m}m straight / {b.off_square_m}m off / "
            f"{b.leg_square_m}m leg / {b.behind_m}m behind"
            if b
            else "boundary dimensions unavailable"
        )
        return f"Pre-match at the coin toss: {pitch}; {dew}; {dims}."

    overs_str = f"{sit.legal_balls_bowled // 6}.{sit.legal_balls_bowled % 6}"
    score_part = (
        f"Before the ball at {overs_str} overs ({sit.phase}), score was "
        f"{sit.runs}/{sit.wickets} (CRR {sit.current_run_rate:.2f})"
    )
    if sit.target is not None and sit.required_run_rate is not None:
        score_part += (
            f", needing {sit.target - sit.runs} off {sit.balls_remaining} balls "
            f"(RRR {sit.required_run_rate:.2f})"
        )
    matchup_part = (
        f"; {sit.striker_name or 'Striker'} faced {sit.bowler_name or 'Bowler'} "
        f"({sit.bowler_style or sit.bowler_type}, {sit.bowler_remaining_balls // 6}."
        f"{sit.bowler_remaining_balls % 6} overs quota left)"
    )
    pressure_part = (
        f"; Pressure Index was {sit.pressure_pi}/100 ({sit.pressure_band})"
        if sit.pressure_pi is not None
        else ""
    )
    streak_part = (
        f"; {sit.dot_streak}-ball dot streak, {sit.balls_since_boundary} balls since a boundary"
        if sit.dot_streak > 0 or sit.balls_since_boundary >= 6
        else ""
    )
    return f"{score_part}{matchup_part}{pressure_part}{streak_part}."


def _format_outcome(decision: DetectedDecision, outcome: ImmediateOutcomeObservation) -> str:
    if decision.kind == DecisionKind.TOSS_DECISION:
        return outcome.commentary_excerpt or "Toss completed before play commenced."

    parts: list[str] = []
    if outcome.is_wicket:
        parts.append("Wicket fell on this delivery")
    elif outcome.is_six:
        parts.append("6 runs scored (boundary six)")
    elif outcome.is_four:
        parts.append("4 runs scored (boundary four)")
    elif outcome.is_wide:
        parts.append("Wide delivery called")
    elif outcome.runs_bat == 0:
        parts.append("Dot ball (0 bat runs)")
    elif outcome.runs_bat == 1:
        parts.append("1 run taken")
    else:
        parts.append(f"{outcome.runs_bat} bat runs scored")

    if outcome.zone_name:
        depth_txt = f", {outcome.zone_depth}" if outcome.zone_depth else ""
        parts.append(f"via {outcome.zone_name}{depth_txt}")
    if outcome.commentary_excerpt:
        return f"{' '.join(parts)}. Feed note: {outcome.commentary_excerpt}"
    return f"{' '.join(parts)}."


def _build_concise_summary(
    decision: DetectedDecision,
    supporting: Sequence[str],
    historical: Sequence[str],
    trade_offs: Sequence[str],
    outcome_text: str,
) -> str:
    why_clause = (
        supporting[0].rstrip(".")
        if supporting
        else "Observable pre-decision context did not show a strong directional edge"
    )
    hist_clause = (
        f" Verified history (n>=30): {historical[0].rstrip('.')}."
        if historical and not historical[0].startswith("No qualifying historical")
        else ""
    )
    trade_clause = (
        f" Trade-off: {trade_offs[0].rstrip('.')}."
        if trade_offs and not trade_offs[0].startswith("No direct opposing pre-decision factor")
        else ""
    )
    return (
        f"{decision.ball_label}: {decision.title}. Context: {why_clause}."
        f"{hist_clause}{trade_clause} Observed outcome (separate from reasoning): {outcome_text}"
    )


def build_structured_explanation(
    decision: DetectedDecision,
    assessment: DecisionFactorAssessment,
    outcome: ImmediateOutcomeObservation,
    *,
    verified_intent_statement: str | None = None,
    guardrails: ExplanationGuardrailConfig | None = None,
) -> RetrospectiveExplanation:
    """Build a deterministic 6-part retrospective explanation strictly from verified inputs."""
    cfg = guardrails or ExplanationGuardrailConfig()

    supporting_non_hist: list[str] = []
    historical_supporting_or_opposing: list[str] = []
    opposing_trade_offs: list[str] = []
    insufficient_notes: list[str] = []

    for f in assessment.factors:
        if f.is_historical:
            if f.stance in (FactorStance.SUPPORTS, FactorStance.OPPOSES) and (
                f.sample_size is not None
                and f.min_sample_required is not None
                and f.sample_size >= f.min_sample_required
            ):
                relation = (
                    "supports choice" if f.stance == FactorStance.SUPPORTS else "poses risk/opposes"
                )
                historical_supporting_or_opposing.append(
                    f"[{f.label} — {relation}, n={f.sample_size} "
                    f"{(f.sample_unit or '').replace('_', ' ')}, earlier matches] {f.summary}"
                )
                if f.stance == FactorStance.SUPPORTS:
                    supporting_non_hist.append(f"{f.label}: {f.summary}")
                else:
                    opposing_trade_offs.append(f"{f.label}: {f.summary}")
            elif f.stance == FactorStance.INSUFFICIENT:
                insufficient_notes.append(f"{f.label}: {f.summary}")
        else:
            if f.stance == FactorStance.SUPPORTS:
                supporting_non_hist.append(f"{f.label}: {f.summary}")
            elif f.stance == FactorStance.OPPOSES:
                opposing_trade_offs.append(f"{f.label}: {f.summary}")
            elif f.stance == FactorStance.INSUFFICIENT:
                insufficient_notes.append(f"{f.label}: {f.summary}")

    supporting_tuple: tuple[str, ...] = (
        tuple(supporting_non_hist)
        if supporting_non_hist
        else (
            "No single factor registered a directional edge; action fits neutral match-phase flow.",
        )
    )
    historical_tuple: tuple[str, ...] = (
        tuple(historical_supporting_or_opposing)
        if historical_supporting_or_opposing
        else (
            "No qualifying historical metric met both n >= 30 "
            "and a directional threshold for this event.",
        )
    )
    trade_offs_tuple: tuple[str, ...] = (
        tuple(opposing_trade_offs)
        if opposing_trade_offs
        else (
            "No direct opposing pre-decision factor flagged; "
            "standard T20 execution risk still applies.",
        )
    )

    what_text = _format_what_decision(decision, verified_intent_statement=verified_intent_statement)
    pre_text = _format_pre_situation(assessment.situation, decision)
    outcome_text = _format_outcome(decision, outcome)
    concise = _build_concise_summary(
        decision, supporting_tuple, historical_tuple, trade_offs_tuple, outcome_text
    )

    ok, violations = validate_narrative_guardrails(
        concise,
        guardrails=cfg,
        allow_intent_statement=verified_intent_statement is not None,
    )
    if not ok:
        raise ValueError(f"Deterministic template violated explanation guardrails: {violations}")

    return RetrospectiveExplanation(
        decision_id=decision.decision_id,
        seq=decision.seq,
        innings_no=decision.innings_no,
        over_no=decision.over_no,
        ball_label=decision.ball_label,
        role=decision.role,
        kind=decision.kind,
        actor_id=decision.actor_id,
        actor_name=decision.actor_name,
        title=decision.title,
        what_decision=what_text,
        pre_decision_situation=pre_text,
        supporting_factors=supporting_tuple,
        historical_evidence=historical_tuple,
        trade_offs=trade_offs_tuple,
        immediate_observed_outcome=outcome_text,
        outcome_quality_note=cfg.outcome_quality_note,
        concise_summary=concise,
        narrator_mode="deterministic_template",
        verified_intent_statement=verified_intent_statement,
        insufficient_data_notes=tuple(insufficient_notes),
        scored_factors=assessment.factors,
    )


def with_verified_llm_narrative(
    explanation: RetrospectiveExplanation,
    llm_summary: str | None,
    *,
    guardrails: ExplanationGuardrailConfig | None = None,
) -> RetrospectiveExplanation:
    """Accept an LLM rewrite ONLY if it passes intent & non-prediction guardrails."""
    if not llm_summary or not llm_summary.strip():
        return explanation
    cleaned = " ".join(llm_summary.split())
    ok, _ = validate_narrative_guardrails(
        cleaned,
        guardrails=guardrails,
        allow_intent_statement=explanation.verified_intent_statement is not None,
    )
    if ok:
        return RetrospectiveExplanation(
            decision_id=explanation.decision_id,
            seq=explanation.seq,
            innings_no=explanation.innings_no,
            over_no=explanation.over_no,
            ball_label=explanation.ball_label,
            role=explanation.role,
            kind=explanation.kind,
            actor_id=explanation.actor_id,
            actor_name=explanation.actor_name,
            title=explanation.title,
            what_decision=explanation.what_decision,
            pre_decision_situation=explanation.pre_decision_situation,
            supporting_factors=explanation.supporting_factors,
            historical_evidence=explanation.historical_evidence,
            trade_offs=explanation.trade_offs,
            immediate_observed_outcome=explanation.immediate_observed_outcome,
            outcome_quality_note=explanation.outcome_quality_note,
            concise_summary=cleaned,
            narrator_mode="llm_verified",
            verified_intent_statement=explanation.verified_intent_statement,
            insufficient_data_notes=explanation.insufficient_data_notes,
            scored_factors=explanation.scored_factors,
        )
    return RetrospectiveExplanation(
        decision_id=explanation.decision_id,
        seq=explanation.seq,
        innings_no=explanation.innings_no,
        over_no=explanation.over_no,
        ball_label=explanation.ball_label,
        role=explanation.role,
        kind=explanation.kind,
        actor_id=explanation.actor_id,
        actor_name=explanation.actor_name,
        title=explanation.title,
        what_decision=explanation.what_decision,
        pre_decision_situation=explanation.pre_decision_situation,
        supporting_factors=explanation.supporting_factors,
        historical_evidence=explanation.historical_evidence,
        trade_offs=explanation.trade_offs,
        immediate_observed_outcome=explanation.immediate_observed_outcome,
        outcome_quality_note=explanation.outcome_quality_note,
        concise_summary=explanation.concise_summary,
        narrator_mode="deterministic_fallback",
        verified_intent_statement=explanation.verified_intent_statement,
        insufficient_data_notes=explanation.insufficient_data_notes,
        scored_factors=explanation.scored_factors,
    )
