"""LLM narrator adapters implementing DecisionNarratorPort (A1 Micro-task 5).

When no LLM endpoint/key is configured, ``NullDecisionNarrator`` returns ``None``
so callers use the verified deterministic template cleanly with zero external calls.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from cricinsights.domain.decisions.explainer import RetrospectiveExplanation

SYSTEM_PROMPT = (
    "You are a cricket tactical analyst writing concise, retrospective explanations "
    "(2-3 sentences max) strictly from the supplied JSON evidence.\n"
    "Rules:\n"
    "1. Never claim to know the player's actual mental intention unless "
    "'verified_intent_statement' is non-null.\n"
    "2. Never predict future balls/outcomes or issue recommendations ('should', 'will win').\n"
    "3. Only cite historical statistics present in 'historical_evidence' (already n >= 30).\n"
    "4. Keep tactical reasoning separate from 'immediate_observed_outcome'; "
    "do not judge decision quality by the single-ball result."
)


class NullDecisionNarrator:
    """Default no-op narrator when no LLM API key is configured."""

    def narrate(self, explanation: RetrospectiveExplanation) -> str | None:
        return None


class OpenAICompatibleDecisionNarrator:
    """Zero-dependency HTTP narrator for OpenAI-compatible chat-completion endpoints."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 10.0,
    ) -> None:
        self._endpoint_url = endpoint_url
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds

    def narrate(self, explanation: RetrospectiveExplanation) -> str | None:
        evidence_payload = {
            "what_decision": explanation.what_decision,
            "pre_decision_situation": explanation.pre_decision_situation,
            "supporting_factors": list(explanation.supporting_factors),
            "historical_evidence": list(explanation.historical_evidence),
            "trade_offs": list(explanation.trade_offs),
            "immediate_observed_outcome": explanation.immediate_observed_outcome,
            "outcome_quality_note": explanation.outcome_quality_note,
            "verified_intent_statement": explanation.verified_intent_statement,
            "insufficient_data_notes": list(explanation.insufficient_data_notes),
        }
        body = json.dumps(
            {
                "model": self._model,
                "temperature": 0.2,
                "max_tokens": 180,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(evidence_payload)},
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self._endpoint_url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout_seconds) as resp:
                raw: Any = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            return None

        choices = raw.get("choices") if isinstance(raw, dict) else None
        if not isinstance(choices, list) or not choices:
            return None
        msg = choices[0].get("message") if isinstance(choices[0], dict) else None
        content = msg.get("content") if isinstance(msg, dict) else None
        return str(content).strip() if isinstance(content, str) and content.strip() else None
