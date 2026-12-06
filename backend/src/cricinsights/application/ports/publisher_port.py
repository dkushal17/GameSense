"""Publishes stored events to live subscribers."""

from __future__ import annotations

from typing import Protocol

from cricinsights.application.dto.ball_event import BallEvent


class PublisherPort(Protocol):
    def publish(self, event: BallEvent) -> None:
        """Announce an event that is already stored."""
        ...
