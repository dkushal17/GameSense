"""Validate, de-duplicate, store and then publish one ball event."""

from __future__ import annotations

from enum import StrEnum

from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.ports.event_store_port import EventStorePort
from cricinsights.application.ports.publisher_port import PublisherPort


class IngestOutcome(StrEnum):
    STORED = "stored"
    DUPLICATE = "duplicate"


class IngestBallEvent:
    """Idempotent on ``(provider, provider_event_id, version)``; assigns the match ``seq``.

    The event is stored before it is published, so a failed store never publishes.
    """

    def __init__(self, store: EventStorePort, publisher: PublisherPort) -> None:
        self._store = store
        self._publisher = publisher

    def __call__(self, event: BallEvent) -> IngestOutcome:
        if self._store.contains(event.provider, event.provider_event_id, event.version):
            return IngestOutcome.DUPLICATE
        seq = self._store.last_seq(event.match_id) + 1
        stored = event.model_copy(update={"seq": seq})
        self._store.append(stored)
        self._publisher.publish(stored)
        return IngestOutcome.STORED
