# ADR 0002 — Append-Only Event Log as Source of Truth

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related:** [architecture.md §2–3](../architecture.md), [rules.md §4](../../rules.md)

## Context

Feeds deliver balls late, twice, or amended after the fact. Scorecards, partnerships, charts, Field View zone stats and the Pressure Index must stay correct through all of this, and must match official scorecards exactly.

## Decision

- Every delivery is stored once in PostgreSQL table `ball_events` as an immutable canonical `BallEvent`.
- `ball_events` is **append-only**: rows are never `UPDATE`d or `DELETE`d. An amendment appends a new row with the same `(provider, provider_event_id)` and `version + 1`. `UNIQUE(provider, provider_event_id, version)` makes ingestion idempotent.
- Each event gets a strictly monotonic per-match `seq`.
- **Write before publish:** an event is committed to Postgres before it is published to Redis Streams.
- All derived tables (`innings_state`, `zone_stats`, `pressure_points`) are snapshots that can be rebuilt deterministically from `ball_events` + `config/*.yaml`. A `version > 1` event triggers `RebuildInnings` and a `correction` message with the full authoritative state.

## Consequences

- Live state and rebuilt state must be identical; this is verified by tests.
- Corrections are simple and auditable: history is never lost.
- Clients recover from missed messages by replaying `ball_events` from their last `seq`.
- Storage grows with every amendment, which is negligible at ball-by-ball volumes.
