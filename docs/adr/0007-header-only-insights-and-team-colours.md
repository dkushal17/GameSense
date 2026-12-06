# ADR 0007 — Header-Only Insights and IPL Team Colours

- **Status:** Accepted
- **Date:** 2026-12-05
- **Amends:** [ADR 0005](./0005-win-probability-formula.md) (display), PRD §2.8 / §2.8a display and §2.10 screens

## Context

After trying the prototype, the product owner preferred the compact insights next to the score and asked to remove the Pressure and Win chance cards (gauge, component bars, charts) from the Live tab, show a pressure meter in the header instead, and colour teams by their IPL jersey colours.

## Decision

- **Score header only:** the win-chance split bar and a compact Pressure meter (0-100 semicircle with band colours, value and band; band-change reason as its tooltip) sit next to the score on every tab. The Live tab shows only the ball feed.
- The frontend `pressure` and `win-probability` feature slices are removed. The backend keeps `/pressure`, `/win-probability` and the `pressure` WS message, documented and tested, for later use.
- **Team colours:** a design-token table (`shared/lib/teamColors.ts`, like the CSS tokens) maps team names to jersey colours (primary, secondary). Team marks use a primary-to-secondary gradient; the win bar and two-team chart series use each team's primary. Unknown teams fall back to the existing name-hashed hue.

## Consequences

- Less on screen: no pressure components or charts in the UI for now (PRD §2.8 display items deferred).
- Team colours are presentation data, not tunable numbers, so they live with the other design tokens rather than in `config/*.yaml`.
