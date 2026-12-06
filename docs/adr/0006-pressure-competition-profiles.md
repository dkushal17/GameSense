# ADR 0006 — Pressure Index Competition Profiles (IPL)

- **Status:** Accepted
- **Date:** 2026-12-05

## Context

PT.19 showed `pressure_v1` (PRD §2.8 values) reads Low on 75.6% of legal balls in the 20 IPL 2026 fixture matches and Extreme on 0.5%. Cause: the fixed T20 par of 8.0 is far below the IPL scoring rate (10.3), so the rate-gap component (35% of the score) is zero on 60% of balls, and the caps (6 dots, 18-ball drought) are rarely reached in IPL. The product owner chose IPL-based values for IPL matches.

## Decision

- `config/pressure_v2.yaml` = `pressure_v1` values as the **default profile**, plus **competition profiles** that override only the par run rate and the dot/drought caps. Weights, the wicket window and the bands stay exactly as in the PRD.
- A profile applies when the match's series name starts with its `series_prefix`.
- **IPL profile**, derived from the 20 IPL 2026 fixture matches: par `10.3` (mean first-innings run rate), drought cap `12` (95th percentile of balls since a boundary), dot cap `3` (3+ dots in a row is the top ~3% of legal balls).
- Result on the fixtures: Low 61.2%, Building 27.2%, High 9.5%, Extreme 2.1%.
- `pressure_v1.yaml` stays unchanged as the record of the original spec.

## Consequences

- The IPL gauge moves through all four bands; other competitions keep the PRD defaults until they get their own profile.
- The IPL values come from one season (20 matches); refresh them as more seasons are added.
