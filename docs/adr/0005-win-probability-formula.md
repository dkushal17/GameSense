# ADR 0005 — Win Probability (B12) as a Transparent Formula, on the Main Screen

- **Status:** Accepted
- **Date:** 2026-12-05

## Context

The product owner asked for win probability in the prototype, and for it and the Pressure Index to sit on the match's main screen instead of a separate Pressure tab. Win probability is not in the original Basic scope (`B1`–`B11`). `rules.md` §2 forbids prediction *models* (ML, `ml/` package) until MVP sign-off.

## Decision

- Add **B12 Win Probability** to the Basic scope ([prd-trd §2.8a](../prd-trd.md)) as a **closed-form, config-driven formula** in `domain/win_probability/`: resources left from balls and wickets, a normal approximation of the remaining runs, `math.erf` only. No training, no model files, no `ml/` package, so §2's ML rule is untouched.
- Every constant lives in `config/win_probability_v1.yaml`. The constants are checked (not trained) against the 20 fixture matches by a CLI that reports the Brier score against the 50/50 baseline.
- **Main screen:** the current Pressure Index and win probability travel in the match detail (`MatchDetailOut.insights`), so the score header shows them on every tab and they update with each `ball` message. Component bars and both charts go on the Live tab. The separate Pressure tab is removed; the `/pressure` endpoint and `pressure` WS message stay.

## Consequences

- Fans get a live win chance today; a learned model can replace the formula later behind the same read model (Advanced phases).
- 20 matches are too few to claim calibration; the CLI result is a sanity check, not a guarantee.
