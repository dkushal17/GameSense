"""In-memory append-only event store (prototype, ADR 0004)."""

from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from cricinsights.application.dto.ball_event import BallEvent


class DuplicateEventError(ValueError):
    """The ``(provider, provider_event_id, version)`` key is already stored."""


class InMemoryEventStore:
    def __init__(self) -> None:
        self._events: defaultdict[UUID, list[BallEvent]] = defaultdict(list)
        self._keys: set[tuple[UUID, str, str, int]] = set()

    def contains(self, provider: str, provider_event_id: str, version: int) -> bool:
        return any(k[1:] == (provider, provider_event_id, version) for k in self._keys)

    def append(self, event: BallEvent) -> None:
        key = (event.match_id, event.provider, event.provider_event_id, event.version)
        if key in self._keys:
            raise DuplicateEventError(f"event already stored: {key[1:]}")
        if event.seq <= self.last_seq(event.match_id):
            raise ValueError(f"seq {event.seq} is not after {self.last_seq(event.match_id)}")
        self._keys.add(key)
        self._events[event.match_id].append(event)

    def last_seq(self, match_id: UUID) -> int:
        events = self._events.get(match_id)
        return events[-1].seq if events else 0

    def list(self, match_id: UUID, since_seq: int = 0) -> list[BallEvent]:
        return [e for e in self._events.get(match_id, []) if e.seq > since_seq]

    def reset(self, match_id: UUID) -> None:
        self._events.pop(match_id, None)
        self._keys = {k for k in self._keys if k[0] != match_id}
