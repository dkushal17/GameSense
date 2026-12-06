# ADR 0003 — Extras Breakdown in the Canonical `BallEvent`

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related:** [prd-trd.md §4.5](../prd-trd.md), task `P1.3` in [phases.md](../phases.md)

## Context

The `BallEvent` schema in PRD/TRD §4.5 describes extras with one `extras_type` and one `extras_runs`. Real ball-by-ball data has deliveries that carry two kinds of extras at once:

- a no-ball on which byes or leg-byes are also run (27 deliveries in the 1,243 Cricsheet IPL matches);
- a wide with penalty runs (1 delivery).

A single type loses the split. On a no-ball with 2 byes, the bowler is charged only the 1 no-ball run and the 2 byes go to the byes column. With only `extras_type = noball, extras_runs = 3`, both the bowler's figures and the extras breakdown would differ from the official scorecard, which breaks US-B4 (scorecard parity).

## Decision

Keep every field of §4.5 unchanged and add one optional field:

```python
extras_detail: ExtrasDetail | None  # wides, noballs, byes, legbyes, penalty (runs each)
```

- If `extras_detail` is absent, it is derived from `extras_type` + `extras_runs` (one type only). Feeds that never combine extras need not send it.
- If present, it must agree with the other fields: its total equals `extras_runs`, its primary type equals `extras_type` (priority wide > noball > bye > legbye > penalty), and `legal_ball` is false exactly when it has wides or no-balls.

The domain `Ball` always carries the full breakdown (`Extras`).

## Consequences

- Scorecards stay exact for combined-extras deliveries.
- Existing consumers that read only `extras_type` / `extras_runs` keep working.
- One more consistency rule in the schema validator.
