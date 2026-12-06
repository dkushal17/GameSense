"""Port for optional LLM phrasing of verified retrospective decision evidence."""

from __future__ import annotations

from typing import Protocol

from cricinsights.domain.decisions.explainer import RetrospectiveExplanation


class DecisionNarratorPort(Protocol):
    """Transforms structured decision evidence into concise cricket prose.

    Implementations receive ONLY pre-verified evidence for a single decision
    (never future balls). Returning ``None`` keeps the deterministic template.
    """

    def narrate(self, explanation: RetrospectiveExplanation) -> str | None: ...
