"""IngestBallEvent with fake ports (PT.3)."""

from typing import Any
from uuid import UUID, uuid4

import pytest

from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.application.use_cases.ingest_ball_event import IngestBallEvent, IngestOutcome

MATCH = uuid4()
P1, P2, B1 = uuid4(), uuid4(), uuid4()


def event(n: int, version: int = 1, seq: int = 999, **overrides: Any) -> BallEvent:
    data: dict[str, Any] = {
        "event_id": str(uuid4()),
        "provider": "test",
        "provider_event_id": f"ball-{n}",
        "version": version,
        "match_id": str(MATCH),
        "innings_no": 1,
        "seq": seq,
        "over_no": 0,
        "ball_in_over": n,
        "legal_ball": True,
        "bowler_id": str(B1),
        "striker_id": str(P1),
        "non_striker_id": str(P2),
        "runs_bat": 0,
        "extras_type": "none",
        "extras_runs": 0,
        "is_boundary": False,
        "occurred_at": "2026-01-01T00:00:00Z",
        "received_at": "2026-01-01T00:00:00Z",
    }
    data.update(overrides)
    return BallEvent.model_validate(data)


class FakeStore:
    def __init__(self, fail: bool = False) -> None:
        self.events: list[BallEvent] = []
        self.fail = fail

    def contains(self, provider: str, provider_event_id: str, version: int) -> bool:
        return any(
            (e.provider, e.provider_event_id, e.version) == (provider, provider_event_id, version)
            for e in self.events
        )

    def append(self, event: BallEvent) -> None:
        if self.fail:
            raise RuntimeError("store is down")
        self.events.append(event)

    def last_seq(self, match_id: UUID) -> int:
        return max((e.seq for e in self.events if e.match_id == match_id), default=0)

    def list(self, match_id: UUID, since_seq: int = 0) -> list[BallEvent]:
        return [e for e in self.events if e.match_id == match_id and e.seq > since_seq]

    def reset(self, match_id: UUID) -> None:
        self.events = [e for e in self.events if e.match_id != match_id]


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[BallEvent] = []

    def publish(self, event: BallEvent) -> None:
        self.published.append(event)


def test_stores_then_publishes_with_monotonic_seq() -> None:
    store, publisher = FakeStore(), FakePublisher()
    ingest = IngestBallEvent(store, publisher)
    assert [ingest(event(n)) for n in (1, 2, 3)] == [IngestOutcome.STORED] * 3
    assert [e.seq for e in store.events] == [1, 2, 3]
    assert publisher.published == store.events


def test_duplicate_events_are_ignored() -> None:
    store, publisher = FakeStore(), FakePublisher()
    ingest = IngestBallEvent(store, publisher)
    first = event(1)
    assert ingest(first) is IngestOutcome.STORED
    assert ingest(first) is IngestOutcome.DUPLICATE
    assert ingest(event(1, seq=5)) is IngestOutcome.DUPLICATE  # same key, different payload
    assert len(store.events) == 1
    assert len(publisher.published) == 1


def test_correction_version_is_appended() -> None:
    store, publisher = FakeStore(), FakePublisher()
    ingest = IngestBallEvent(store, publisher)
    ingest(event(1))
    assert ingest(event(1, version=2, runs_bat=1)) is IngestOutcome.STORED
    assert [(e.version, e.seq) for e in store.events] == [(1, 1), (2, 2)]


def test_publish_never_runs_when_store_fails() -> None:
    publisher = FakePublisher()
    ingest = IngestBallEvent(FakeStore(fail=True), publisher)
    with pytest.raises(RuntimeError):
        ingest(event(1))
    assert publisher.published == []
