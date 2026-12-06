"""Append-only store of canonical ball events."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from cricinsights.application.dto.ball_event import BallEvent


class EventStorePort(Protocol):
    def contains(self, provider: str, provider_event_id: str, version: int) -> bool:
        """Whether this exact event version is already stored (idempotency key)."""
        ...

    def append(self, event: BallEvent) -> None:
        """Append one event. Never updates or deletes stored events."""
        ...

    def last_seq(self, match_id: UUID) -> int:
        """Highest stored ``seq`` for the match, ``0`` when empty."""
        ...

    def list(self, match_id: UUID, since_seq: int = 0) -> list[BallEvent]:
        """Events with ``seq > since_seq`` in ``seq`` order."""
        ...

    def reset(self, match_id: UUID) -> None:
        """Forget a match's events (prototype replay restart only)."""
        ...
