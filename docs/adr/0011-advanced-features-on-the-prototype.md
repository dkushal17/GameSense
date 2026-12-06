# ADR 0011: Advanced Features on the Single-Match Prototype

- **Status:** Accepted
- **Date:** 2026-12-06
- **Amends:** `rules.md` §2 rule 1, `AGENTS.md` startup rule 4, [ADR 0004](./0004-prototype-in-memory-single-match.md)

## Context

The single-match MVP is signed off on the prototype track (PT.48: all user stories US-B1 to US-B10 pass end to end). The production MVP (Phases 0–6 with Postgres, Redis and workers) is not built. The rules lock Advanced features (A0–A4) until Phase 6 sign-off. The product owner wants to try Advanced features first, on the one prototype match, before the 20-match list (PT.49) and the production phases.

## Decision

- Advanced features may be built **on the prototype track only**: in memory, single match, no Docker, same hexagonal and feature-sliced rules, same gates, one micro-task at a time in `docs/phases.md` ("Prototype Track — Advanced").
- Still locked until Phase 6 sign-off: deployment, observability stacks, load tests, paid feeds, and the `ml/` package with trained models (A1–A3 models need far more than 20 matches).
- **A4 first**, because it needs no new data: the post-innings report is built from what the prototype already computes (scorecard, phases, Pressure Index, win probability, Field View). The report says that explained decisions (A1), captain plans (A2) and prediction accuracy (A3) are not built yet instead of faking them.

## Consequences

- PT.49 (20-match list) waits until the Advanced prototype tasks the owner asks for are done.
- When A1–A3 exist, they add sections to the same report endpoint and page.

## Addendum (2026-12-06): what the A4 report contains (PA.2–PA.5)

- `GET /api/v1/matches/{id}/report?innings=` returns a report only for a finished innings (409 before; 404 for an innings the match cannot have). Sections: summary and outcome, phases (`config/phases.yaml`), Pressure Index curve with peak and share of balls in `high_pressure_bands`, five turning points (largest win-chance swings, B12), top batters and bowlers, best partnership, top scoring zones, and the "coming later" list for A1–A3. Counts are in `config/report.yaml`.
- **Share image:** drawn on a canvas in the browser (no new dependency), shared through the Web Share API where the device can share files, otherwise downloaded. It holds scorecard-level facts only (names, scores, phases, pressure, win-chance swing). It never includes ball commentary, which comes from ESPNcricinfo and stays local-only (ADR 0009).
