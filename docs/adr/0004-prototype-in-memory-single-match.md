# ADR 0004 — Prototype Track: In-Memory, Single-Match, No Docker

- **Status:** Accepted
- **Date:** 2026-12-05
- **Supersedes for now:** the persistence and messaging parts of [ADR 0002](./0002-event-log-as-source-of-truth.md) and `P0.5`, `P1.7`–`P2.10` in [phases.md](../phases.md)

## Context

The product owner wants the simplest possible prototype to try the Basic features hands-on: one match, run locally, no Docker, no production concerns, but a polished UI. Docker is not usable on the development machine without extra setup. Postgres and Redis add setup cost and nothing a single-match prototype needs.

## Decision

Run a **Prototype Track** (see [phases.md](../phases.md)) before the remaining MVP phases:

- **Data:** one Cricsheet match JSON file (default `backend/tests/fixtures/cricsheet/1535465.json`), selectable by environment variable.
- **Event log:** an in-memory, append-only event store behind `EventStorePort`. The rules stay the same: idempotency on `(provider, provider_event_id, version)`, monotonic `seq`, store before publish.
- **Live updates:** an in-memory asyncio broadcaster behind `PublisherPort` replaces Redis Streams and Pub/Sub.
- **Derived state:** rebuilt from the event log with the pure `state_reducer` on read. One match is about 250 balls, so this is instant and stays deterministic.
- **Replay:** a replay controller in the API process feeds the match ball by ball, with start, pause, speed and reset.
- **Processes:** one FastAPI process (`uvicorn`) and one Next.js dev server.

The hexagonal layers, import-linter contracts, pure domain, config-over-code, one-use-case-per-file and the frontend feature-sliced rules are **unchanged**. Only adapters differ, which is exactly what the ports are for.

## Out of scope for the prototype

- Docker, Postgres, Redis, Alembic migrations, multiple concurrent matches, persistence across restarts.
- `B7` Live Field View: Cricsheet has no shot placement or commentary, so there is nothing real to draw.
- `B9` alerts and `B10` player card: optional extensions after prototype sign-off.

## Consequences

- The prototype runs with `pip install` and `npm install` only.
- Restarting the API resets the match (replay starts over).
- Moving to the full MVP later means adding Postgres and Redis adapters behind the same ports. No domain or application code changes.

## Amendment (2026-12-05): `B8` Pressure Index extension

After sign-off the product owner asked for `B8` in the prototype (`PT.14`–`PT.19`). Pressure readings are derived from the in-memory event log plus `config/pressure_v1.yaml` on every read, the same way as the scorecard and charts, so no `pressure_points` table is needed. Rule 15 (deterministic rebuild) holds by construction: live and rebuilt series come from the same pure fold.
