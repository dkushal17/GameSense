# ADR 0009 — Prototype Field View from a Match Commentary File

- **Status:** Accepted
- **Date:** 2026-12-05
- **Amends:** [ADR 0004](./0004-prototype-in-memory-single-match.md) (B7 was out of scope); Phase 4 (`P4.1`–`P4.7`) for the prototype track

## Context

The product owner wants B7, the Live Field View, in the prototype, placed from commentary. Cricsheet has no shot placement and no commentary: the feed text in the app is generated from runs and wickets, so it contains no direction. Real commentary must come from outside the data we have. Scraping Cricbuzz or ESPNcricinfo is not allowed by their terms, so the app does not fetch commentary itself.

## Decision

- **Commentary file per match:** `backend/data/commentary/<cricsheet id>.txt`, one entry per delivery keyed by innings and the over label shown in the feed (`0.3`; a wide and the re-bowled ball share a label and are matched in order). A header line `left_handed:` names left-handed batters. A CLI writes a template with every delivery's label, so the text only needs pasting in. The file is optional; without it the Field tab explains what is missing.
- **Placement from text (PRD §4.6):** `config/commentary_phrases.yaml` maps fielding positions and phrases ("through cover", "over long-on", "fine leg", "down the ground") to one of 16 zones and a depth (inner ring or outfield). The parser lives in `adapters/parsing/` and marks every placement `source = parsed` (drawn as approximate). Fours and sixes always reach the rope.
- **Enrichment at load:** the file adapter adds `commentary` and `placement` to the replayed `BallEvent`s and the batting hand to players before ingest, so the event log stays the single source of truth (ADR 0002) and the feed shows the real commentary.
- **Zones in config, geometry in the domain:** `config/zones.yaml` defines the 16 sectors for a right-hander (clockwise from straight, keeper's view) and the ring radius; `domain/fieldview` maps zones to ground angles, mirrors them for left-handers and totals runs per zone.
- **Live:** `GET /matches/{id}/fieldview` with `innings`, `batter`, `bowler`, `phase` and `outcome` filters; the Field tab refetches it as balls arrive, so each shot appears about a second after it is bowled in the replay.

## Consequences

- Placement is zone-level and approximate, never an exact landing point. Balls whose text names no position are counted but not drawn (PRD rule).
- Accuracy depends on the commentary supplied; the coverage CLI reports how many scoring shots were placed.
- A licensed provider with coordinates (`P0.8`) later replaces the file adapter without changing the domain, API or UI.

## Addendum (2026-12-06): clubbed inside the ball-by-ball feed, vanishes on next ball

At the product owner's request, the per-ball Field View card (`ShotPopup`) is rendered inline inside the latest delivery's row in `BallFeed` (composed in `app/matches/[id]/page.tsx` via a slot prop so `ball-feed` and `fieldview` stay decoupled) instead of floating over the corner of every tab. It has no auto-hide timer and stays visible until the next delivery is played (when it moves to the new delivery or vanishes if settings suppress the new delivery).

## Addendum (2026-12-05): per-ball pop-up

The product owner wants the Field View to appear for each ball on its own, not only as the accumulated Field tab. Each live ball (never history) pops up a small card on every tab with a mini ground showing only that delivery: its shot line, or a wicket at the stumps when the commentary names no position. It is replaced by the next ball and hides after `FIELD_POPUP.showMs`. It reads the same `/fieldview` endpoint (no API change) and is docked beside the alert toasts by the match layout, so the two features stay independent. The commentary in `backend/data/commentary/1535465.txt` was copied by hand from ESPNcricinfo for local use only; the app still never fetches commentary itself.
