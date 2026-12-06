# ADR 0013: `ml/` Scaffold for Deterministic A1 Historical Feature Tables

- **Status:** Accepted
- **Date:** 2026-12-06
- **Amends:** `rules.md` §2 rule 1, [ADR 0011](./0011-advanced-features-on-the-prototype.md)

## Context

Feature A1 (Retrospective Tactical Decision Explainer) on the prototype track needs verified, deterministic historical cricket statistics strictly prior to `2026-05-31` for the 24 players and venue (`1535465`) in the GT vs RCB IPL 2026 Final. Local fixtures alone have 0/94 batter-vs-bowler pairs reaching the `n >= 30` sample-size requirement, whereas Cricsheet's public IPL ball-by-ball archive (`ipl_json.zip`) yields 1,242 pre-cutoff matches.

Rule #1 in `rules.md` and ADR 0011 keep trained black-box prediction models in `ml/` locked until Phase 6 MVP sign-off. However, A1 Micro-task 3 specifically requests creating the `ml/` scaffold to build transparent, auditable historical feature tables — not a predictive ML model.

## Decision

1. Create the standalone `ml/` package (`ml/pyproject.toml`, `ml/src/cricinsights_ml/`, `ml/data/`, `ml/tests/`) solely for **deterministic historical feature table generation** from pre-cutoff (`date < 2026-05-31`, `match_id != 1535465`) Cricsheet IPL JSON records.
2. Trained prediction models (`A2`/`A3` win/run/wicket forecasting) remain locked and out of scope inside `ml/` until Phase 6 sign-off or an explicit future ADR.
3. Every generated metric records `sample_size`, `sample_unit`, `data_source`, and `meets_min_sample` (`sample_size >= 30`, read from `config/decision_explainer.yaml`).
4. Unavailable historical dimensions in Cricsheet JSON (shot effectiveness by direction, delivery line and length effectiveness) are recorded explicitly as `available: false` with `sample_size: 0` and an explanatory `reason` — never fabricated or imputed.
5. `backend/src/cricinsights/domain/` continues to use Python stdlib only and must never import `cricinsights_ml`. The prototype backend consumes only serialized JSON artifacts (`ml/data/features_<match_id>.json`) through ports/adapters in later micro-tasks.

## Consequences

- Historical statistics used by A1 are reproducible, version-controlled as a compact pre-computed artifact (`ml/data/features_1535465.json`), and decoupled from runtime downloads or future-match leakage.
- Adding predictive ML pipelines later remains gated behind Phase 6 MVP completion.
