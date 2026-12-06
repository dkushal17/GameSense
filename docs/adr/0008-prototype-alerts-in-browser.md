# ADR 0008 — Prototype Alerts: Detected in the Domain, Delivered in the Browser

- **Status:** Accepted
- **Date:** 2026-12-05
- **Amends:** `P6.1` / `P6.2` for the prototype track ([ADR 0004](./0004-prototype-in-memory-single-match.md)); PRD §2.9 B9

## Context

B9 asks for alerts on wicket, 4, 6, a batter reaching 50 or 100, a bowler's five-for, and the Pressure Index entering High or Extreme. Each type can be switched off and one event never alerts twice. `P6.1` plans Alembic tables for follows and preferences and web push. The prototype has no database, no accounts and one match (ADR 0004).

## Decision

- **Detection is domain logic.** A pure function compares the innings state before and after each ball (and the pressure reading for legal balls) and returns the alerts that ball triggers. Thresholds (milestones `50`, `100`; five-for `5`; pressure bands `High`, `Extreme`) live in `config/alerts.yaml`.
- **Alerts travel with the ball.** `BallOut.alerts` lists `{type, title, text}` for that ball, so REST feeds, snapshots and live `ball` messages all carry them. Pressure alerts use the match's competition profile (ADR 0006).
- **Delivery and preferences are in the browser.** `features/alerts` shows toasts and, if the user opts in, a browser Notification. The follow toggle and per-type switches are kept in `localStorage` (no backend tables, no web push in the prototype). A match is followed by default; the bell next to the status badge opens the switches. At most two toasts show at once.
- **No duplicates, no history spam.** Alerts fire only for balls that arrive in live `ball` messages or gap resyncs after the page is open, never for the snapshot loaded on connect or after a reset. Each fired alert is remembered by `(match_id, seq, type)`.

## Consequences

- Preferences are per browser, not per user; `P6.1`'s tables and web push remain for the MVP track.
- Restarting the replay clears the dedup memory for that match, so replayed events alert again (they are new deliveries).

## Addendum (2026-12-05): alert toasts removed from the UI

The product owner wants a single pop-up per ball: the per-ball Field View card (ADR 0009 addendum), showing the ground and the outcome only. The alert toasts, the bell, its per-type switches and desktop notifications are removed from the frontend (`features/alerts` deleted). The backend still computes `BallOut.alerts` (PT.26, PT.27), so alerts can return later without API changes.

## Addendum (2026-12-06): alerts return inside the field pop-up (PT.46)

The product owner chose to bring alerts back **inside the per-ball field pop-up**, not as separate toasts. The pop-up stays the only pop-up:

- It shows one badge per alert the ball triggers (wicket, four, six, fifty, hundred, five-for, pressure High/Extreme), with the alert text for wickets, milestones and five-fors, and the band-coloured pressure line.
- A **Settings** sheet (gear by the status badge) holds: follow this match, the pop-up mode (every ball, alert balls only, off), a switch per alert type, desktop notifications (opt-in; only for alert balls and only while the tab is hidden), theme (light, dark, system) and the time zone used on Info.
- Preferences are in `localStorage` (`stores/settingsStore.ts`, key `cricinsights-settings`); the theme keeps its own key so the pre-paint script can read it. A switched-off type gets no badge and does not count as an alert ball.
- Each `(match, seq)` pops up once; history (snapshot, resync) never pops up; a replay restart clears the memory, as before.
