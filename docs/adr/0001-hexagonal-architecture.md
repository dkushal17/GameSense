# ADR 0001 — Hexagonal Architecture for the Backend

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related:** [architecture.md §4](../architecture.md), [rules.md §4](../../rules.md)

## Context

The backend must apply exact cricket scoring rules, run as several local processes (`ingestor`, `analytics`, `api`, `cli`) and swap its data source (Cricsheet replay now, a live provider later) without touching the rules. Scoring logic mixed with database, Redis or HTTP code is hard to test and cannot be rebuilt deterministically.

## Decision

Structure `backend/src/cricinsights/` as a hexagonal (ports and adapters) modular monolith with four layers and inward-only dependencies:

```text
entrypoints  ──▶  adapters  ──▶  application  ──▶  domain
```

- **`domain/`**: pure cricket rules. Python stdlib only; no I/O, no frameworks, no reading the system clock.
- **`application/`**: use cases (one per file) and port interfaces in `application/ports/`. Talks to the outside world only through ports. Pydantic is allowed here for the canonical `BallEvent` and DTOs.
- **`adapters/`**: implementations of ports (Postgres, Redis, feeds, parsers).
- **`entrypoints/`**: FastAPI app, workers and CLI commands.
- **`bootstrap.py`** is the single composition root that builds adapters and injects them into use cases.

The boundaries are enforced by `backend/.importlinter` (layer contract, plus forbidden framework/DB/HTTP imports in `domain` and `application`).

## Consequences

- Domain and application code is unit-tested with fake ports, without Postgres or Redis.
- A new feed provider is a new adapter behind `FeedPort`; nothing else changes.
- Some extra indirection (ports, DTO mapping) is accepted in exchange for testability.
- Changing any layer rule requires a new ADR.
