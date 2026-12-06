"""Use case generating structured retrospective tactical explanations (A1 MT.5)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from cricinsights.application.ports.decision_narrator_port import DecisionNarratorPort
from cricinsights.domain.decisions.detector import (
    DecisionConfig,
    DeliveryDecisionInput,
    DetectedDecision,
    MatchDecisionMetadata,
    detect_decisions,
)
from cricinsights.domain.decisions.explainer import (
    ExplanationGuardrailConfig,
    ImmediateOutcomeObservation,
    RetrospectiveExplanation,
    build_structured_explanation,
    with_verified_llm_narrative,
)
from cricinsights.domain.decisions.historical import HistoricalFeatureTables
from cricinsights.domain.decisions.scorer import (
    DecisionFactorAssessment,
    DecisionScoringConfig,
    PitchDewContext,
    score_match_decisions,
)

ExplainedDecision = tuple[DetectedDecision, DecisionFactorAssessment, RetrospectiveExplanation]


class ExplainDecisions:
    """Detect, score, and explain tactical decisions strictly up to ``up_to_seq``."""

    def __init__(
        self,
        *,
        decision_cfg: DecisionConfig,
        scoring_cfg: DecisionScoringConfig,
        guardrails: ExplanationGuardrailConfig | None = None,
        historical: HistoricalFeatureTables | None = None,
        narrator: DecisionNarratorPort | None = None,
    ) -> None:
        self._decision_cfg = decision_cfg
        self._scoring_cfg = scoring_cfg
        self._guardrails = guardrails or ExplanationGuardrailConfig()
        self._historical = historical
        self._narrator = narrator

    @property
    def decision_config(self) -> DecisionConfig:
        return self._decision_cfg

    @property
    def scoring_config(self) -> DecisionScoringConfig:
        return self._scoring_cfg

    def execute(
        self,
        deliveries: Sequence[DeliveryDecisionInput],
        meta: MatchDecisionMetadata,
        *,
        up_to_seq: int | None = None,
        pitch_dew: PitchDewContext | None = None,
        targets_by_innings: Mapping[int, int] | None = None,
        runs_override_by_seq: Mapping[int, tuple[int, int, int]] | None = None,
        pressure_before_seq: Mapping[int, tuple[int, str]] | None = None,
        verified_intent_by_decision_id: Mapping[str, str] | None = None,
    ) -> tuple[RetrospectiveExplanation, ...]:
        """Explanations only (see :meth:`explain`)."""
        explained = self.explain(
            deliveries,
            meta,
            up_to_seq=up_to_seq,
            pitch_dew=pitch_dew,
            targets_by_innings=targets_by_innings,
            runs_override_by_seq=runs_override_by_seq,
            pressure_before_seq=pressure_before_seq,
            verified_intent_by_decision_id=verified_intent_by_decision_id,
        )
        return tuple(e for _, _, e in explained)

    def explain(
        self,
        deliveries: Sequence[DeliveryDecisionInput],
        meta: MatchDecisionMetadata,
        *,
        up_to_seq: int | None = None,
        pitch_dew: PitchDewContext | None = None,
        targets_by_innings: Mapping[int, int] | None = None,
        runs_override_by_seq: Mapping[int, tuple[int, int, int]] | None = None,
        pressure_before_seq: Mapping[int, tuple[int, str]] | None = None,
        verified_intent_by_decision_id: Mapping[str, str] | None = None,
    ) -> tuple[ExplainedDecision, ...]:
        """Decisions, their pre-decision assessment and explanation, using ONLY
        deliveries ``seq <= up_to_seq``."""
        scoped = (
            tuple(d for d in deliveries if d.seq <= up_to_seq)
            if up_to_seq is not None
            else tuple(deliveries)
        )
        decisions = detect_decisions(scoped, meta, self._decision_cfg)
        assessments = score_match_decisions(
            decisions,
            scoped,
            meta,
            decision_cfg=self._decision_cfg,
            scoring_cfg=self._scoring_cfg,
            historical=self._historical,
            pitch_dew=pitch_dew,
            targets_by_innings=targets_by_innings,
            runs_override_by_seq=runs_override_by_seq,
            pressure_before_seq=pressure_before_seq,
        )
        outcomes_by_seq = {d.seq: ImmediateOutcomeObservation.from_delivery(d) for d in scoped}
        toss_outcome = ImmediateOutcomeObservation.for_toss(
            toss_winner=meta.toss_winner_name,
            toss_decision=meta.toss_decision,
        )
        explanations: list[ExplainedDecision] = []
        for dec, assess in zip(decisions, assessments, strict=True):
            outcome = toss_outcome if dec.seq == 0 else outcomes_by_seq[dec.seq]
            intent_stmt = (
                verified_intent_by_decision_id.get(dec.decision_id)
                if verified_intent_by_decision_id
                else None
            )
            base_exp = build_structured_explanation(
                dec,
                assess,
                outcome,
                verified_intent_statement=intent_stmt,
                guardrails=self._guardrails,
            )
            if self._narrator is not None:
                llm_text = self._narrator.narrate(base_exp)
                base_exp = with_verified_llm_narrative(
                    base_exp,
                    llm_text,
                    guardrails=self._guardrails,
                )
            explanations.append((dec, assess, base_exp))
        return tuple(explanations)
