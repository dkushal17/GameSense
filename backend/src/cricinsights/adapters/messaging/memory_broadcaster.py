"""In-process fan-out of stored events to live subscribers (prototype, ADR 0004).

Replaces Redis Streams + Pub/Sub. Must be used from one asyncio event loop.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from cricinsights.application.dto.ball_event import BallEvent


@dataclass(frozen=True, slots=True)
class ControlSignal:
    """Non-ball notification: ``reset`` (state replaced) or ``replay`` (controls changed)."""

    kind: Literal["reset", "replay"]


type Notice = BallEvent | ControlSignal


class InMemoryBroadcaster:
    def __init__(self) -> None:
        self._subscribers: defaultdict[UUID, set[asyncio.Queue[Notice]]] = defaultdict(set)

    def publish(self, event: BallEvent) -> None:
        for queue in self._subscribers.get(event.match_id, set()):
            queue.put_nowait(event)

    def signal(self, match_id: UUID, signal: ControlSignal) -> None:
        for queue in self._subscribers.get(match_id, set()):
            queue.put_nowait(signal)

    def subscribe(self, match_id: UUID) -> asyncio.Queue[Notice]:
        queue: asyncio.Queue[Notice] = asyncio.Queue()
        self._subscribers[match_id].add(queue)
        return queue

    def unsubscribe(self, match_id: UUID, queue: asyncio.Queue[Notice]) -> None:
        self._subscribers[match_id].discard(queue)

    def subscriber_count(self, match_id: UUID) -> int:
        return len(self._subscribers.get(match_id, set()))
