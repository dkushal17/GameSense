"""In-memory adapters and bootstrap wiring (PT.3)."""

import asyncio
from uuid import uuid4

import pytest

from cricinsights.adapters.messaging.memory_broadcaster import InMemoryBroadcaster
from cricinsights.adapters.persistence.memory_catalog import InMemoryMatchCatalog
from cricinsights.adapters.persistence.memory_event_store import (
    DuplicateEventError,
    InMemoryEventStore,
)
from cricinsights.bootstrap import build_container


def test_event_store_is_append_only_and_ordered() -> None:
    container = build_container()
    store = InMemoryEventStore()
    first, second = container.replay_events[:2]
    store.append(first)
    store.append(second)
    assert store.contains(first.provider, first.provider_event_id, 1)
    assert not store.contains(first.provider, first.provider_event_id, 2)
    assert store.last_seq(first.match_id) == 2
    assert store.list(first.match_id, since_seq=1) == [second]
    with pytest.raises(DuplicateEventError):
        store.append(first)
    with pytest.raises(ValueError, match="not after"):
        store.append(first.model_copy(update={"version": 2, "seq": 1}))
    store.reset(first.match_id)
    assert store.list(first.match_id) == []
    assert store.last_seq(first.match_id) == 0
    assert store.last_seq(uuid4()) == 0


def test_catalog_lookup() -> None:
    record = build_container().record
    catalog = InMemoryMatchCatalog([record])
    assert catalog.list_matches() == [record]
    assert catalog.get(record.match.id) is record
    assert catalog.get("nope") is None


def test_broadcaster_fans_out_to_subscribers() -> None:
    async def scenario() -> None:
        event = build_container().replay_events[0]
        hub = InMemoryBroadcaster()
        q1, q2 = hub.subscribe(event.match_id), hub.subscribe(event.match_id)
        assert hub.subscriber_count(event.match_id) == 2
        hub.publish(event)
        assert await q1.get() == event
        assert await q2.get() == event
        hub.unsubscribe(event.match_id, q1)
        assert hub.subscriber_count(event.match_id) == 1

    asyncio.run(scenario())


def test_bootstrap_wires_ingest_to_store_and_broadcaster() -> None:
    container = build_container()
    assert container.max_legal_balls == 120
    assert container.record.match.home.team.short_name == "GT"
    first = container.replay_events[0]
    container.ingest(first)
    assert container.store.last_seq(first.match_id) == 1
