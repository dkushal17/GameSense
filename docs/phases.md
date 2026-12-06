# Cricket Live Insights — MVP Phases & Micro-Tasks

> **Governing Rule:** Work strictly in phase and micro-task order. **Do NOT proceed to the next micro-task until the current micro-task is fully implemented, its Done Gate passes, and its checkbox is ticked `[x]`.**
> **Scope:** Basic Version MVP (`B1`–`B11`) running locally. No cloud deployment, no CI/CD deploy pipelines, no observability stacks, and no Advanced (`A0`–`A4` / ML) work during MVP.

---

## Phase Overview (MVP)

| Phase | Name | Basic Features Covered | Phase Exit Gate |
| --- | --- | --- | --- |
| **Phase 0** | Local Workspace & Guardrails | Foundation | Repo tree, lint/type/import-linter, Next.js build, local Postgres+Redis, Cricsheet fixtures ready |
| **Phase 1** | Cricket Domain Core & Event Log | Core for `B2`, `B4`, `B5`, `B6` | 20 Cricsheet matches import, rebuild deterministically, and match official scorecards 100% |
| **Phase 2** | Live Pipeline & API/WS Gateway | Backend for `B1`–`B6`, `B10`, `B11` | Replayed match streams end-to-end via Redis → FastAPI WS with p95 ≤ 1.5 s and gap resync |
| **Phase 3** | Scorecard Parity UI | `B1`, `B2`, `B3`, `B4`, `B5`, `B6`, `B11` | Mobile-first UI (360 px+) renders live replayed match across all scorecard tabs without reload |
| **Phase 4** | Live Field View | `B7` | 16-zone × 2-depth Field View + commentary fallback (`≥ 85%`) + filters + accessibility view working |
| **Phase 5** | Pressure Index | `B8` | Config-driven Pressure Index (`D, B, R, W`), reasons, gauge, bars, and innings chart verified |
| **Phase 6** | Alerts, Player Card & MVP Sign-Off | `B9`, `B10`, `US-B1`–`US-B10` | In-app alerts, Player Card bottom sheet, and all 10 Basic User Stories verified locally |

---

## Prototype Track (Active) — Single Match, No Docker

> **Decision:** [ADR 0004](./adr/0004-prototype-in-memory-single-match.md). Simplest testable prototype: one Cricsheet match replayed live from memory through FastAPI (REST + WebSocket) into a polished Next.js UI. No Docker, Postgres or Redis. Architecture rules in `rules.md` §4–§5 still apply; only the adapters are in-memory.
> **Reuses:** completed `P0.1`–`P0.4`, `P0.6`, `P0.7`, `P1.1`–`P1.6`. **Deferred until after prototype sign-off:** `P0.5`, `P1.7`–`P1.10`, `P2.x` persistence/Redis tasks.
> **Scope:** `B1` (single-match home), `B2`, `B3`, `B4`, `B5`, `B6`, `B11`. Extension after sign-off: `B8` Pressure Index (`PT.14`–`PT.19`). Not in prototype: `B7` (Cricsheet has no placement data), `B9`, `B10`.

- [x] **PT.1 — Prototype Plan & ADR**
  - **Scope:** Write ADR 0004 and this Prototype Track.
  - **Done Gate:** ADR 0004 and this section exist and agree with `rules.md` §4–§5.

- [x] **PT.2 — Cricsheet Match Loader (`adapters/feeds/replay/cricsheet_loader.py`)**
  - **Scope:** Map one Cricsheet JSON file into match metadata (teams, XIs, venue, toss, officials, result, player names) and an ordered list of canonical `BallEvent`s (deterministic UUIDv5 ids, `extras_detail`, wickets, retirements).
  - **Done Gate:** Contract test: every fixture match loads, every event validates, and replaying the events through `state_reducer` reproduces the manifest runs/wickets/overs/extras for both innings.

- [x] **PT.3 — Ports, In-Memory Adapters, `IngestBallEvent` & `bootstrap.py`**
  - **Scope:** `EventStorePort`, `PublisherPort`, `MatchCatalogPort` in `application/ports/`; `application/use_cases/ingest_ball_event.py` (idempotency on `(provider, provider_event_id, version)`, monotonic `seq`, store before publish); in-memory event store, catalog and asyncio broadcaster in `adapters/`; `bootstrap.py` as the only wiring root.
  - **Done Gate:** Unit tests with fake ports prove duplicates are ignored, `seq` is monotonic, and publish never runs when the store fails; `lint-imports` passes.

- [x] **PT.4 — Read Use Cases (`get_matches`, `get_match`, `get_scorecard`, `get_balls`, `get_charts`)**
  - **Scope:** One file per use case; rebuild innings state from the event log with the pure reducer and return typed DTOs (live header data, scorecard, partnerships, ball feed with generated commentary and end-of-over rows, chart series, match info).
  - **Done Gate:** Unit tests verify each use case, including a fully replayed fixture whose scorecard equals the manifest totals and `get_balls(since_seq)` returning only newer balls.

- [x] **PT.5 — FastAPI REST, WebSocket & Replay Controller**
  - **Scope:** `entrypoints/api/` with `/api/v1/matches`, `/matches/{id}`, `/scorecard`, `/balls?since_seq=`, `/charts`, replay controls (`start`, `pause`, `speed`, `reset`), and `/ws/matches/{id}` (`snapshot` on connect, ordered `ball` messages with `seq`, `heartbeat`).
  - **Done Gate:** API tests (FastAPI `TestClient`) verify every endpoint's status codes and schemas, and a WS test receives `snapshot` then `ball` messages in strict `seq` order during replay.

- [x] **PT.6 — OpenAPI Export & Generated TypeScript Entities**
  - **Scope:** CLI to export `docs/api/openapi.yaml`; generate `frontend/src/entities/api.ts` with `openapi-typescript`.
  - **Done Gate:** Both files exist and `npx tsc --noEmit` passes.

- [x] **PT.7 — Frontend Foundation: Design System, API Clients, `matchStore`**
  - **Scope:** Light/dark design tokens and shared UI primitives (`shared/ui`), formatters (`shared/lib`), `shared/api/rest.ts` and `ws.ts` (reconnect with backoff, `seq`-gap resync via `/balls?since_seq=`), Zustand `stores/matchStore.ts`.
  - **Done Gate:** Vitest covers the store and `shared/lib` at `≥ 90%`, including duplicate, out-of-order and gap `seq` handling.

- [x] **PT.8 — Home (`B1`), Match Layout & Sticky Live Header (`B2`), Replay Controls**
  - **Scope:** Home with the match card; match layout with sticky score header (score, overs, CRR, chase target/needed/RRR, batters, bowler, this over, partnership, status) and tab bar; replay control bar (play/pause, speed, restart).
  - **Done Gate:** Component tests verify header chase math display and chips; `eslint`, `tsc --noEmit` and `npm run build` pass.

- [x] **PT.9 — Live Tab: Ball-by-Ball Feed (`B3`)**
  - **Scope:** Newest-first deliveries with generated commentary, end-of-over summary rows, boundary/wicket highlights, live arrival animation.
  - **Done Gate:** Component tests verify order, end-of-over rows and highlight badges.

- [x] **PT.10 — Scorecard (`B4`) & Partnerships (`B5`) Tab**
  - **Scope:** Batting and bowling tables, extras, fall of wickets, yet to bat, partnership split bars, innings switcher.
  - **Done Gate:** Component tests verify required columns and split bar proportions.

- [x] **PT.11 — Charts Tab (`B6`)**
  - **Scope:** Manhattan with wicket markers, two-innings worm, CRR/RRR graph (Recharts).
  - **Done Gate:** Charts render with live data and `npm run build` passes with no type errors.

- [x] **PT.12 — Match Info Tab (`B11`)**
  - **Scope:** Venue/city, local start time, toss, playing XIs, officials, result.
  - **Done Gate:** Component test verifies timezone formatting and XI rendering.

- [x] **PT.13 — Prototype Sign-Off**
  - **Scope:** README run instructions; full backend and frontend quality gates; manual run of a full replay in the browser at `360 px` and desktop widths.
  - **Done Gate:** All gates green; a full match replays live in the browser across every tab without reload.

### Prototype Extension — Pressure Index (`B8`)

> Same rules as Phase 5 (`P5.1`–`P5.6`, [prd-trd §2.8](./prd-trd.md)), in-memory: readings are rebuilt from the event log + `config/pressure_v1.yaml` on read instead of stored in a `pressure_points` table. `P5.4` persistence stays deferred with the other Postgres tasks.

- [x] **PT.14 — Pressure Config (`config/pressure_v1.yaml`) & Loader**
  - **Scope:** Weights (`D=0.25, B=0.25, R=0.35, W=0.15`), caps (`dots=6, drought=18, rrr_gap=6, par_gap=4, wickets_window=30, wickets_cap=3`), bands (`Low 0-30`, `Building 31-55`, `High 56-75`, `Extreme 76-100`), par rates (`T20: 8.0`) and band-change reason phrases; typed loader in `config.py`, validation in the pure domain config.
  - **Done Gate:** Tests prove the loader rejects weights not summing to `1.0` and bands not covering `0–100` contiguously, and accepts the shipped file.

- [x] **PT.15 — Pure Pressure Calculation (`domain/pressure/pressure_index.py`, `bands.py`)**
  - **Scope:** `D`, `B`, `R`, `W` and `PI` per legal ball as a pure fold over the innings (wides/no-balls do not reset the dot streak but count as runs; a no-ball boundary ends the drought).
  - **Done Gate:** 15 hand-computed scenarios pass (chase vs batting first, wides, no-balls, boundary reset, wicket clusters, edge clamps, target reached, last ball) plus Hypothesis property tests (`0 ≤ PI ≤ 100`, components in `[0, 1]`, one reading per legal ball); domain coverage `≥ 95%`.

- [x] **PT.16 — Band-Change Reasons (`domain/pressure/reasons.py`)**
  - **Scope:** One plain-language line from the top 2 weighted components whenever the band changes (phrases from config).
  - **Done Gate:** Unit tests verify readable reasons for every band transition, the batting-first and chase rate phrases, and the no-driver fallback.

- [x] **PT.17 — `GetPressure`, REST `/pressure?innings=` & WS `pressure` Message**
  - **Scope:** `application/use_cases/get_pressure.py`; `GET /api/v1/matches/{id}/pressure?innings=`; `pressure` WS message after each legal ball (PI, components, band, reason); regenerate `openapi.yaml` and `entities/`.
  - **Done Gate:** API tests verify the REST series (one point per legal ball, unknown match/innings → 404) and that a `pressure` message follows each legal `ball` message over WS; rebuilt series equals the live one.

- [x] **PT.18 — Pressure Tab (`features/pressure/`: `Gauge.tsx`, `Components.tsx`, `PressureChart.tsx`)**
  - **Scope:** `app/matches/[id]/pressure/page.tsx` with 0–100 gauge, band badge and latest band-change reason, 4 component bars, innings Pressure line chart with wicket markers and band shading, innings switcher; live updates.
  - **Done Gate:** Vitest verifies gauge/band/reason, component bars and wicket markers; `eslint`, `tsc --noEmit`, `npm run build` pass; browser check at `360 px` and desktop shows live updates without reload.

- [x] **PT.19 — Fixture Sanity Check**
  - **Scope:** CLI computing the Pressure Index across the 20 fixture matches and printing the band distribution.
  - **Done Gate:** All 4 bands occur meaningfully across the 20 matches (none `< 2%` of legal balls) and no single band exceeds `70%`.
  - **Status (2026-12-05):** decided in ADR 0006 (IPL profile, `PT.24`). Before: `pressure_v1` exactly as specified gives, over 4,630 legal balls: Low `75.6%`, Building `20.0%`, High `3.9%`, Extreme `0.5%`. The formula is calibrated low: the PRD's own example ("9 balls without a boundary, RRR 2.4 above CRR") scores `26.5`, i.e. Low. Options: accept as-is and relax this gate, or add a `pressure_v2.yaml` calibration (PRD §2.8 change).


### Prototype Extension — Win Probability (`B12`) & Main-Screen Insights

> [ADR 0005](./adr/0005-win-probability-formula.md), [prd-trd §2.8a](./prd-trd.md). Transparent formula, no ML. Pressure Index and win probability move onto the main match screen; the Pressure tab is removed.

- [x] **PT.20 — Win Probability Config & Pure Formula (`domain/win_probability/`)**
  - **Scope:** `config/win_probability_v1.yaml` (T20 runs per ball, wicket exponent, spread) and loader; pure `win_probability(state, config)` for batting first, chase and finished innings.
  - **Done Gate:** Hand-computed cases pass (pre-match 50%, target reached 100%, out of balls 0%, tie 50%, known mid-chase values); Hypothesis properties (0–100%, more runs needed → lower chance, more wickets in hand → higher chance); domain coverage `≥ 95%`.

- [x] **PT.21 — Fixture Check CLI (Brier Score)**
  - **Scope:** CLI scoring the per-ball win probability over the 20 fixture matches against their results.
  - **Done Gate:** Brier score over all legal balls is better than the 50/50 baseline (`< 0.25`) and the final reading of every match names the winner.

- [x] **PT.22 — Read Models, REST & Live Header Data**
  - **Scope:** `GET /api/v1/matches/{id}/win-probability` (whole-match series, one point per legal ball plus the pre-match point); `MatchDetailOut.insights` with the current pressure reading, last band-change reason and both teams' win chance; regenerate `openapi.yaml` and `entities/`.
  - **Done Gate:** API tests verify the series, `404` for unknown matches, and that every `ball` WS message carries updated insights.

- [x] **PT.23 — Main-Screen Insights UI (remove Pressure tab)**
  - **Scope:** Score header shows PI + band and a two-team win-probability bar on every tab; Live tab shows the pressure gauge with components, the pressure chart and the win-probability chart above the ball feed; `/pressure` page redirects to the Live tab.
  - **Done Gate:** Vitest covers the header strip and win chart; `eslint`, `tsc --noEmit`, `npm run build` pass; browser check at `360 px` and desktop shows live updates across a full replay without reload.


### Prototype Extension — IPL Pressure Profile

> [ADR 0006](./adr/0006-pressure-competition-profiles.md). Unblocks `PT.19`.

- [x] **PT.24 — Pressure Competition Profiles (`config/pressure_v2.yaml`, IPL)**
  - **Scope:** `pressure_v2.yaml` (v1 values as default + IPL profile: par 10.3, drought cap 12, dot cap 3); domain `for_series()` selection by series-name prefix; use cases and CLI apply the match's profile; `PressureOut.profile` and a "calibrated for IPL" note in the UI.
  - **Done Gate:** Hand-computed IPL-profile cases pass; non-IPL matches keep v1 numbers; API/UI show the profile; `PT.19` gate passes on the 20 IPL fixtures.


### Prototype Extension — Header-Only Insights & Team Colours

> [ADR 0007](./adr/0007-header-only-insights-and-team-colours.md).

- [x] **PT.25 — Header Pressure Meter, Remove Live-Tab Cards, IPL Jersey Colours**
  - **Scope:** compact Pressure meter (shared UI) in the score header next to the win bar; remove the `pressure` and `win-probability` feature slices from the Live tab, store and session refresh; `shared/lib/teamColors.ts` jersey colours for the 10 IPL teams used by team marks, the win bar and chart series.
  - **Done Gate:** Vitest covers the meter, team colour lookup and fallback; `eslint`, `tsc --noEmit`, `npm run build` pass; browser check at `360 px` and desktop shows the meter and coloured win bar updating live, and the Live tab shows only the feed.

### Prototype Extension — Alerts (`B9`)

> [ADR 0008](./adr/0008-prototype-alerts-in-browser.md). Prototype version of `P6.1` / `P6.2`: no database, preferences in the browser.

- [x] **PT.26 — Domain Alert Detection + `config/alerts.yaml`**
  - **Scope:** pure domain function from (state before, ball, state after, pressure reading) to alerts: `wicket`, `four`, `six`, `fifty`, `hundred`, `five_for`, `pressure`; thresholds and wording from `config/alerts.yaml` (loader fails fast on bad config).
  - **Done Gate:** unit tests cover each type, no alert on ordinary balls, a milestone fires only on the ball that crosses it, five-for only on the fifth wicket, pressure only when entering High/Extreme from a lower band; `ruff`, `mypy --strict`, `lint-imports`, `pytest` pass.

- [x] **PT.27 — Alerts on Every Ball (REST + WebSocket)**
  - **Scope:** `BallOut.alerts` built in the application layer using the match's pressure profile; OpenAPI + TS types regenerated.
  - **Done Gate:** integration test replays the fixture and finds the expected wickets, boundaries, milestones and pressure alerts on the right balls in REST and WS; backend gates pass.

- [x] **PT.28 — Frontend Alerts Feature (Toasts, Follow, Per-Type Switches)**
  - **Scope:** `features/alerts`: toast stack, follow toggle and per-type switches (in `localStorage`), optional browser Notification opt-in; fires only for live `ball` messages and gap resyncs, dedup by `(match_id, seq, type)`.
  - **Done Gate:** Vitest proves snapshot history does not alert, a live ball alerts once, a disabled type and an unfollowed match are silent, and preferences persist; `eslint`, `tsc --noEmit`, coverage and `npm run build` pass.

- [x] **PT.29 — Alerts Browser Check**
  - **Scope:** Playwright run against the real servers at `360 px` and desktop.
  - **Done Gate:** stepping the replay shows a boundary/wicket toast once; switching that type off silences it; reloading keeps the settings and does not replay old alerts.

### Prototype Extension — Field View from Commentary (`B7`)

> [ADR 0009](./adr/0009-field-view-from-match-commentary.md). Prototype version of Phase 4: placement parsed from a match commentary file (no provider coordinates).

- [x] **PT.30 — Field Zones Config + Domain Geometry**
  - **Scope:** `config/zones.yaml` (16 sectors for a right-hander, clockwise from straight; inner-ring radius; draw radii); `domain/fieldview/zones.py` (zone ↔ ground angle, left-hand mirroring, plot point with deterministic spread).
  - **Done Gate:** tests prove full non-overlapping 360° coverage, every zone's angle, RHB vs LHB mirroring, and that bad config fails fast; backend gates pass.

- [x] **PT.31 — Commentary Phrase Map + Parser**
  - **Scope:** `config/commentary_phrases.yaml` and `adapters/parsing/commentary_parser.py`: text → `(zone, depth)` with `source = parsed`; longest phrase wins, "between X and Y" splits the gap, boundaries always outfield.
  - **Done Gate:** accuracy test on a labelled set of commentary lines: `≥ 85%` exact zone on boundaries; lines with no position give no placement; backend gates pass.

- [x] **PT.32 — Commentary File Adapter, Template and Coverage CLIs**
  - **Scope:** file format (innings sections, over labels, `left_handed:` header); loader that enriches replay `BallEvent`s with commentary and placement and sets batting hands; template and coverage CLIs; optional file wired in `bootstrap`.
  - **Done Gate:** tests cover parsing, label matching (wides share labels), mismatched/unknown labels reported, enrichment of events, and the template round-trip; backend gates pass.

- [x] **PT.33 — Field View Use Case + `/fieldview` Endpoint**
  - **Scope:** `domain/fieldview/aggregates.py` (runs, balls, boundaries per zone), `GetFieldView` with `innings`, `batter`, `bowler`, `phase`, `outcome` and over-range filters; placed and unplaced counts; OpenAPI + TS types.
  - **Done Gate:** integration tests check each filter, zone totals equal the drawn balls, and percentages sum to 100; backend gates pass.

- [x] **PT.34 — Field Tab (Ground, Shot Lines, Zones, Filters, List)**
  - **Scope:** `features/fieldview`: SVG ground (boundary, 30-yard circle, pitch, zone lines), one line per placed ball coloured and dashed by outcome/approximation, newest ball animated, zone shading with tap-to-list, filters, accessible list view; Field tab; live refetch on new balls.
  - **Done Gate:** Vitest covers geometry, styles, filters and empty states; `eslint`, `tsc --noEmit`, coverage and `npm run build` pass.

- [x] **PT.35 — Field View Browser Check**
  - **Scope:** Playwright run at `360 px` and desktop with a commentary file loaded.
  - **Done Gate:** stepping the replay draws each placed shot live; filters and zone tap work; no overflow; without a file the tab shows the explanation.

- [x] **PT.36 — Per-Ball Field Pop-up**
  - **Scope:** on every tab, each live ball pops up a small card with a mini ground showing only that ball (its shot line, or a wicket at the stumps when no position is named), the over label, batter, bowler, zone and commentary. It vanishes after a set time or when the next ball replaces it; never for history (snapshot or resync); closable. Lives in `features/fieldview`, docked with the alert toasts by the match layout.
  - **Done Gate:** Vitest proves history never pops up, a live ball shows its own shot only, the next ball replaces it, it hides after the timeout and on close, an unplaced wicket is drawn at the stumps; `eslint`, `tsc --noEmit`, coverage and `npm run build` pass; browser check at `360 px` and desktop shows one pop-up per stepped ball with no overflow.

- [x] **PT.37 — One Pop-up Only: Field + Outcome**
  - **Scope:** the per-ball card shows only the mini ground and the outcome (over label, outcome, zone); remove the alert toasts, the bell and its settings from the UI (`features/alerts` deleted; the API keeps `BallOut.alerts`), per the product owner ([ADR 0008](./adr/0008-prototype-alerts-in-browser.md) addendum).
  - **Done Gate:** Vitest covers the slimmer card; no alert toast or bell is rendered; `eslint`, `tsc --noEmit`, coverage and `npm run build` pass; browser check at `360 px` and desktop shows exactly one pop-up per stepped ball and nothing else.

- [x] **PT.38 — Pressure Alert and Batting Hand on the Field Pop-up**
  - **Scope:** when a ball sends the Pressure Index into High or Extreme (its `pressure` alert, `config/alerts.yaml`), the per-ball card shows a band-coloured "Pressure High/Extreme" line with the reason, in the same pop-up; the ground shows an `LHB` / `RHB` tag whenever it is drawn for one batter (pop-up, and the Field tab with a batter picked), so mirroring is clear.
  - **Done Gate:** Vitest covers the pressure line (shown only for a pressure alert, coloured by band) and the LHB/RHB tag (pop-up, wide, Field tab with and without a batter); `eslint`, `tsc --noEmit`, coverage and `npm run build` pass; browser check finds the pressure line on the real match's first pressure ball and the right hand tag for left- and right-handers.

- [x] **PT.39 — Info Tab: Playing XI and Impact Player, No Result**
  - **Scope:** the loader reads Cricsheet `replacements` with `reason: impact_player` (team, in, out, delivery); `MatchInfoOut` lists each team's starting XI (the sheet without its impact player) and the impact player (who came in, for whom, innings and over) only once that delivery has been bowled, so the replay never gives it away early; the Info tab drops the Result card, shows "Playing XI" and an "Impact player" row ("not used yet" until it happens), and tags the replaced player.
  - **Done Gate:** loader test finds both impact substitutions in the fixture; integration test shows 11 players per team and no impact player before the substitution ball, then the right one after it; Vitest covers the Info tab (no result, XI, impact player and "not used yet"); backend and frontend gates pass; browser check on the Info tab before and after the substitution.

### Prototype Extension — Player Card (`B10`)

> [ADR 0010](./adr/0010-prototype-player-card.md). Prototype version of `P6.3`: this-match figures from the replay, "before this match" totals from the local IPL 2026 match files.

- [x] **PT.40 — Player Stats Domain + `GET /players/{id}`**
  - **Scope:** `config/player_card.yaml` (milestones); `domain/players/stats.py` (batting and bowling totals from per-innings lines: innings, not outs, highest, average, strike rate, 50s/100s, wickets, economy, bowling average, best); history loader for earlier same-season match files; `GetPlayerCard` use case (this match up to the replayed ball + before this match) and `GET /api/v1/players/{id}?match_id=`; OpenAPI + TS types.
  - **Done Gate:** unit tests for the totals (averages with no dismissals, best figures, milestones); integration test checks a batter's and a bowler's figures against the fixture scorecards, that this-match figures follow the replay, and 404s for unknown player or match; backend gates pass.

- [x] **PT.41 — Player Card Sheet + Name Triggers**
  - **Scope:** `stores/playerCardStore.ts`; `features/player-card` bottom sheet (side panel from `sm`): initials avatar, team, batting hand, "Not in data" for role and bowling style, this-match batting and bowling, before-this-match totals with the match count; names in the score header, Scorecard and Info open it; Escape, backdrop and close button dismiss it.
  - **Done Gate:** Vitest covers loading, figures, empty states (did not bat, did not bowl, no earlier matches), open/close and the triggers; `eslint`, `tsc --noEmit`, coverage and `npm run build` pass.

- [x] **PT.42 — Player Card Browser Check**
  - **Scope:** Playwright at `360 px` and desktop.
  - **Done Gate:** opening the card from the Scorecard shows the same figures as the scorecard row and the API; it updates as balls are bowled; no overflow; keyboard close works.

- [x] **PT.43 — Player Profiles for the Prototype Match**
  - **Scope:** `backend/data/players/<match>.yaml` (ESPNcricinfo roster data for the 24 players: full name, playing role, batting hand, bowling style, captain, wicketkeeper); optional loader in `bootstrap` that enriches players (fails fast on unknown names, bad hands, or a batting hand that contradicts the commentary file); the commentary file's `left_handed:` line corrected to the same 10 left-handers; Player Card shows full name, role and bowling style; Info shows C/WK.
  - **Done Gate:** tests cover loading, enrichment, every error case and that the shipped file fits the match and agrees with the commentary hands; API returns role, style and full name; Vitest covers the new card fields; backend and frontend gates pass; browser check of the card and Info tab.

### Prototype Extension — Single-Match MVP Completion

> The remaining MVP scope (`P3`–`P6`) for the one prototype match, without Postgres or Redis ([ADR 0004](./adr/0004-prototype-in-memory-single-match.md)). The multi-match list (`P3.3`) follows after.

- [x] **PT.44 — Pressure Breakdown and Innings Chart (`B8`, `P5.5`)**
  - **Scope:** on the Charts tab: the current Pressure Index with its four components (dots, boundary drought, run-rate gap, wickets) as bars, and the innings Pressure line chart with band shading and wicket markers, live-updating; uses the existing `/pressure` endpoint.
  - **Done Gate:** Vitest covers the component bars, the chart (points, wicket markers, bands, innings switch) and empty states; `eslint`, `tsc --noEmit`, coverage and `npm run build` pass; browser check at `360 px` and desktop.

- [x] **PT.45 — Feed Names Open the Player Card (`B10`, `P6.3`)**
  - **Scope:** `BallOut` gains batter and bowler ids; names in the ball feed open the Player Card.
  - **Done Gate:** API test checks the ids; Vitest checks the feed triggers; backend and frontend gates pass.

- [x] **PT.46 — Alerts in the Field Pop-up + Settings (`B9`, `P6.1`, `P6.2`)**
  - **Scope:** the per-ball field pop-up stays the only pop-up; it shows a badge for each switched-on alert the ball triggers (wicket, four, six, fifty, hundred, five-for, pressure High/Extreme) from `BallOut.alerts`, with the detail line for wickets, milestones and pressure; a pop-up mode (every ball, alert balls only, off); a Settings sheet (gear in the header) to follow/unfollow the match, set the mode, switch each alert type, opt in to desktop notifications while the tab is hidden, pick the theme (light, dark, system) and the time zone used on Info; settings persist in the browser; one pop-up per `(match, seq)` and never for history.
  - **Done Gate:** Vitest proves each badge, switched-off types hidden, "alert balls only" skips plain balls, unfollowed match and mode off are silent, preferences persist, notifications only when hidden and opted in, time zone applied to Info, theme switch; gates pass; browser check toggles a type and the mode and sees the pop-up follow.

- [x] **PT.47 — Ball Corrections in the Live View (`P3.2`)**
  - **Scope:** the WebSocket sends a `correction` message when a delivery is re-ingested with a higher version; the store replaces that ball in place and the score, feed, scorecard and charts refresh.
  - **Done Gate:** integration test ingests a correction and receives the message; Vitest covers in-place replacement and idempotency; gates pass.

- [x] **PT.48 — Committed E2E Suite and Single-Match MVP Sign-off (`P3.10`, `P4.7`, `P5.5`, `P6.4`)**
  - **Scope:** `@playwright/test` and Playwright tests in `frontend/tests/e2e/` against the real servers (`1535465.json` single-match simulation): Home → Match page; live replay updates header and feed without reload; Scorecard, Charts (Manhattan/worm/run-rate + Pressure breakdown/chart), Info tabs; Field View filters, zone tap and feed-ball highlight; Player Card from Scorecard and Ball Feed; alerts settings + per-ball field pop-up; reconnect/resync after a dropped connection (`US-B10`); `360 px` mobile viewport.
  - **Done Gate:** the full backend and frontend suites plus the committed Playwright e2e suite pass green on a clean replay; each user story `US-B1`–`US-B10` is mapped to a passing test.

### Prototype Track — Advanced (ADR 0011)

Advanced features on the single-match prototype, before PT.49. In memory, no Docker, no trained models.

- [x] **PA.1 — Record the Advanced Override (ADR 0011)**
  - **Scope:** ADR 0011; exception noted in `rules.md` and `AGENTS.md`; this section.
  - **Done Gate:** documents updated and consistent.

- [x] **PA.2 — Innings Report Config + Pure Domain (`A4`)**
  - **Scope:** `config/report.yaml` (number of turning points, top performers, top zones); pure `domain/report` functions: per-phase summary (runs, wickets, run rate, dot-ball %, fours, sixes) using `config/phases.yaml`; turning points = balls with the largest win-probability swing; top batters (runs, then fewer balls) and bowlers (wickets, then fewer runs).
  - **Done Gate:** unit tests with hand-made balls prove each function, ties and empty innings; config fails fast on bad values; backend gates pass.

- [x] **PA.3 — `GetInningsReport` + `GET /matches/{id}/report?innings=` (`A4`)**
  - **Scope:** the report for a completed innings only (the 1st once the 2nd has started, the 2nd once the match is over; 409 before that): summary line, phases, Pressure Index curve with peak and time in High/Extreme, turning points with ball text and win-chance change, top performers, best partnership, top scoring zones, and a "coming later" list for A1–A3; OpenAPI and TS entities regenerated.
  - **Done Gate:** integration tests on the replayed final check totals and phase sums against the scorecard and the Cricsheet file, the 409 before completion, and 404s; backend gates pass.

- [x] **PA.4 — Report Tab (`A4`)**
  - **Scope:** a "Report" tab that lists completed innings and shows the report page: summary, phase table, pressure curve, turning points (tap opens the ball on the Field View), top performers (tap opens the Player Card), best partnership, zones, coming-later note; "available when the innings ends" before that.
  - **Done Gate:** Vitest covers every section, empty states and the not-yet state; frontend gates pass.

- [x] **PA.5 — Share the Report as an Image (`A4`)**
  - **Scope:** "Share" draws a summary card (teams, total, phases, top performers, turning point) to a PNG in the browser, no new dependency; uses the Web Share API with the file when the device supports it, otherwise downloads it.
  - **Done Gate:** Vitest checks the card content and the share/download choice; browser check opens the PNG; an e2e test covers the Report tab; all suites pass.

### Prototype Track — Venue & Conditions (A0, ADR 0012)

Only for the prototype match (IPL 2026 final, Narendra Modi Stadium). One micro-task at a time; the product owner approves each before the next.

- [x] **PA.6 — Venue & Conditions Plan (ADR 0012) (`A0`)**
  - **Scope:** ADR 0012; this list; audit findings recorded.
  - **Done Gate:** documents updated.

- [x] **PA.7 — Venue Overview (`A0`)**
  - **Scope:** Cricsheet IPL history for this ground (Motera 2008 onwards and Narendra Modi Stadium) before the final; venue file (location, coordinates, photo with credit); averages for 1st and 2nd innings, highest successful chase, batting-first vs chasing wins, average powerplay, pace vs spin summary (styles where known), matches considered; `GET /matches/{id}/venue`; Venue tab with the overview.
  - **Done Gate:** tests check every figure against the raw files and the cut-off date; gates pass; browser check.

- [x] **PA.8 — Match Pitch Report (`A0`)**
  - **Scope:** Pitch remarks for this final; missing original fields or missing reports fall back seamlessly to prototype defaults (`config/conditions.yaml`) without "Hypothetical" or "Not reported" text or external source attributions on the UI; interpretation for both teams.
  - **Done Gate:** tests and browser check; gates pass.

- [ ] **PA.9 — Match Weather (`A0`)**
  - **Scope:** Open-Meteo hourly weather for the match evening stored locally; ball clock from timestamps; weather at the current ball.
  - **Done Gate:** tests; gates pass.

- [ ] **PA.10 — Weather Timeline (`A0`)**
  - **Scope:** Timeline synced with the replay, innings bands, dew period, no rain interruption marker unless real.
  - **Done Gate:** Vitest and browser check; gates pass.

- [x] **PA.11 — Dew Impact (`A0`)**
  - **Scope:** Explainable dew-risk estimate per innings, beside timestamped observations.
  - **Done Gate:** unit tests for the rule; gates pass.

- [ ] **PA.12 — Ground Visualization (`A0`)**
  - **Scope:** Top-down ground with boundaries (sourced or labelled illustrative), wind arrow mapped to the ground, zones with tactical notes; shares the Field View ground.
  - **Done Gate:** Vitest and browser check; Field View unchanged; gates pass.

- [ ] **PA.13 — Venue Bowling Trends (`A0`)**
  - **Scope:** Pace vs spin economy, strike rate, wicket share, dots, boundaries, by phase; this match compared as it progresses.
  - **Done Gate:** tests vs raw data; gates pass.

- [ ] **PA.14 — Phase Benchmarks (`A0`)**
  - **Scope:** Venue phase averages vs this match, live.
  - **Done Gate:** tests; gates pass.

- [ ] **PA.15 — Player Venue Records (`A0`)**
  - **Scope:** Records at this ground for this match's players; matchups when players come in.
  - **Done Gate:** tests vs raw data; gates pass.

- [ ] **PA.16 — Tactical Insights (`A0`)**
  - **Scope:** Rule-based insights from data up to the current ball only, four parts each.
  - **Done Gate:** tests prove no future data is used; gates pass.

- [ ] **PA.17 — Rain Risk Indicator (`A0`)**
  - **Scope:** Compact rain-risk indicator (no DLS: no interruption in this match).
  - **Done Gate:** tests; gates pass.

- [ ] **PA.18 — Venue Tab Polish (`A0`)**
  - **Scope:** Section order, progressive disclosure, mobile and dark mode.
  - **Done Gate:** browser check; gates pass.

- [ ] **PA.19 — Venue Tab E2E and Sign-off (`A0`)**
  - **Scope:** Playwright tests for the tab, replay sync, no future leakage, mobile.
  - **Done Gate:** all suites pass.

### Prototype Track — Retrospective Decision Explainer (A1, ADR 0013)

Only for the prototype match. Explains decisions already taken; never predicts or recommends. On 2026-12-06 the product owner moved A1 ahead of the open Venue tasks (PA.9, PA.10, PA.12–PA.19); they resume after PA.23. One micro-task at a time; the product owner approves each before the next.

- [x] **PA.20 — A1 Micro-tasks 1–5: Audit, Detection, Feature Tables, Factor Scoring, Explanations (`A1`)**
  - **Scope:** data audit; decision detection (`domain/decisions/detector.py`); `ml/` scaffold and pre-cut-off feature tables (`ml/data/features_1535465.json`, ADR 0013); deterministic factor scoring with `n ≥ 30` (`scorer.py`); structured explanations with guardrails and an optional narrator port (`explainer.py`, `adapters/llm/`). Built in an earlier session.
  - **Done Gate:** unit tests for detector, scorer and explainer; `ml` tests; backend gates pass.

- [x] **PA.21 — Decision Explainer Visual Integration (`A1`, Micro-task 6)**
  - **Scope:** build the decision inputs from the replay timeline; `GET /matches/{id}/decisions` (decisions up to the replayed ball); Field: the decision ball's shot, zone, boundary distance (labelled illustrative), commentary-verified gaps and delivery cues; bowler: line/length from commentary, batter strengths and weaknesses, historical effectiveness (`n ≥ 30` or "insufficient"); captain: selected bowler, matchup, phase and quota, verified field mentions; expandable evidence; motion only where it explains a factor (the separate Crucial decisions header card was later removed per user request).
  - **Done Gate:** integration tests on the real match; Vitest; browser check (mobile, desktop, dark); gates pass.

- [ ] **PA.22 — Decision Explainer Replay Sync (`A1`, Micro-task 7)**
  - **Scope:** an explanation appears only once its ball is replayed; rewind removes later ones; reasoning uses the pre-decision state, "what happened" uses that ball only, statistics come from pre-cut-off history.
  - **Done Gate:** tests prove no later ball, later performance or result changes an explanation; e2e rewind test; gates pass.

- [ ] **PA.23 — Decision Explainer 50-Ball Review (`A1`, Micro-task 8)**
  - **Scope:** 50 representative balls across both innings (batter, bowler, captain decisions and ordinary balls) reviewed for detection accuracy, relevance, statistics, sample-size rule, field/boundary representation, observation vs inference, leakage and invented intentions; results and failure cases documented.
  - **Done Gate:** review document; fixes or recorded limitations; all suites pass.

- [ ] **PT.49 — Multi-Match List (`B1`, `P3.3`, Post-Single-Match)**
  - **Scope:** Expand `InMemoryMatchCatalog` and `ReplayController` to serve all 20 Cricsheet matches from `history_dir` once single-match MVP sign-off (`PT.48`) is complete.
  - **Done Gate:** Backend and frontend tests verify all 20 matches on Home and per-match replay.

---

## Phase 0 — Local Workspace & Guardrails

**Phase Exit Gate:** Backend lint/types/import-linter/tests pass, frontend builds cleanly, local Postgres + Redis run via Docker Compose, and Cricsheet T20 fixtures exist locally.

- [x] **P0.1 — Initialize MVP Repository Skeleton**
  - **Scope:** Create MVP directories per `docs/architecture.md`: `config/`, `backend/src/cricinsights/{domain,application,adapters,entrypoints}`, `backend/tests/{unit,contract,integration,e2e,fixtures}`, `frontend/`, `docs/adr/`, `.env.example`, `README.md`.
  - **Done Gate:** All package `__init__.py` / placeholder structure exists; no Advanced (`ml/`, `conditions/`, `deploy/`) folders created.

- [x] **P0.2 — Configure Backend Tooling & Quality Gates**
  - **Scope:** Create `backend/pyproject.toml` (Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, redis, pyyaml, pydantic-settings, Ruff, mypy strict, pytest, Hypothesis) and local command runner (`Makefile` or PowerShell scripts).
  - **Done Gate:** `ruff check`, `mypy --strict`, and `pytest` execute and exit `0` on the starter package.

- [x] **P0.3 — Enforce Hexagonal Layer Boundaries (`import-linter`)**
  - **Scope:** Create `backend/.importlinter` enforcing `entrypoints -> adapters -> application -> domain` and forbidding framework/DB/HTTP/pandas imports in `domain`.
  - **Done Gate:** `lint-imports` passes; temporarily introducing a forbidden import causes `lint-imports` to fail (verified and reverted).

- [x] **P0.4 — Scaffold Frontend (`Next.js` + `TypeScript` + `Tailwind` + `ESLint Boundaries`)**
  - **Scope:** Initialize `frontend/` with Next.js 15 App Router, TypeScript strict mode, Tailwind CSS, ESLint `boundaries` plugin enforcing `app -> features -> entities/stores/shared` (and no feature-to-feature imports), and Vitest setup.
  - **Done Gate:** `npm run lint`, `npx tsc --noEmit`, and `npm run build` pass cleanly.

- [ ] **P0.5 — Local PostgreSQL 16 & Redis 7 via Docker Compose**
  - **Scope:** Create `infra/docker-compose.yml` running local `postgres:16` and `redis:7` with healthchecks and `.env.example` connection strings.
  - **Done Gate:** `docker compose up -d` starts both services healthy and accepts connections from localhost.

- [x] **P0.6 — Record Core Architecture Decisions & Config Stubs**
  - **Scope:** Write `docs/adr/0001-hexagonal-architecture.md` and `docs/adr/0002-event-log-as-source-of-truth.md`; add `config/phases.yaml`.
  - **Done Gate:** ADRs and `config/phases.yaml` exist, are valid YAML/Markdown, and align with `docs/architecture.md`.

- [x] **P0.7 — Download Cricsheet T20 Test Fixtures**
  - **Scope:** Fetch/store 20+ completed Cricsheet T20 JSON matches (with known official scorecard totals) into `backend/tests/fixtures/cricsheet/` and document fixture manifest.
  - **Done Gate:** At least 20 valid Cricsheet JSON match files are present locally and parseable by a smoke check.

---

## Phase 1 — Cricket Domain Core & Event Log

**Phase Exit Gate:** Pure domain logic passes unit + Hypothesis tests (`≥ 95%` domain coverage), `ball_events` & `innings_state` exist in Postgres, Cricsheet matches import cleanly, and 20 replayed scorecards match official totals 100%.

- [x] **P1.1 — Domain Value Objects (`Overs`, `Score`, `RunRate`)**
  - **Scope:** Implement immutable value objects in `domain/values/` (`overs.py`, `score.py`, `run_rate.py`, `errors.py`) with pure Python stdlib only (e.g., `14.3` overs = `87` legal balls, CRR/RRR formatting).
  - **Done Gate:** Unit tests cover boundary cases (`0.0`, `0.6` rollover, `0` balls CRR) and pass; `lint-imports` passes.

- [x] **P1.2 — Domain Models (`Match`, `Innings`, `Player`, `Ball`, `Wicket`, `Placement`)**
  - **Scope:** Implement pure dataclasses/entities in `domain/models/` (`match.py`, `innings.py`, `ball.py`, `player.py`, `venue.py`) representing match state, batters, bowlers, extras, and fall of wickets.
  - **Done Gate:** Unit tests verify model construction and invariants; `mypy --strict` and `lint-imports` pass.

- [x] **P1.3 — Canonical `BallEvent` Schema**
  - **Scope:** Implement `BallEvent`, `Wicket`, `Placement`, `Delivery` Pydantic v2 models in `application/dto/ball_event.py` matching `docs/prd-trd.md` §4.5 (`provider_event_id`, `version`, `seq`, `legal_ball`, `extras_type`, etc.).
  - **Done Gate:** Schema validation tests cover every `extras_type`, wicket, placement (`provider`/`parsed`), and invalid payload rejection.

- [x] **P1.4 — Pure `state_reducer.apply(state, event)`**
  - **Scope:** Implement `domain/scoring/state_reducer.py` handling runs off bat, all extras (`wide`, `noball`, `bye`, `legbye`, `penalty`), legal ball counting, strike rotation (odd runs, end-of-over), wickets, and retirements.
  - **Done Gate:** Comprehensive unit tests verify single deliveries, over boundaries, wides/no-balls with runs, run-outs, and non-striker dismissals.

- [x] **P1.5 — Hypothesis Property-Based Cricket Invariants**
  - **Scope:** Add `backend/tests/unit/domain/test_scoring_properties.py` testing randomized delivery sequences: total score == `runs_bat + extras`, legal balls per completed over == 6, batter balls faced never include wides, bowling overs match legal balls.
  - **Done Gate:** Hypothesis runs ≥ 200 generated innings examples with zero failures; `domain/` coverage ≥ 95%.

- [x] **P1.6 — Pure Derived Views (`scorecard.py`, `partnerships.py`, `charts.py`)**
  - **Scope:** Implement pure derivation functions in `domain/scoring/` producing full scorecard tables (`B4`), partnership split data (`B5`), and Manhattan/worm/run-rate chart series (`B6`) from `InningsState`.
  - **Done Gate:** Unit tests verify batting SR, bowling Econ/maidens, extras breakdown, FoW strings, partnerships, and per-over chart series.

- [ ] **P1.7 — Database Schema & Alembic Initial Migration**
  - **Scope:** Define SQLAlchemy 2.0 ORM tables in `adapters/persistence/orm.py` and Alembic migration for `teams`, `players`, `venues`, `series`, `matches`, `match_players`, `ball_events` (unique `(provider, provider_event_id, version)`, index `(match_id, seq)`), and `innings_state`.
  - **Done Gate:** `alembic upgrade head` runs cleanly against local Docker Postgres; `alembic downgrade` + re-upgrade succeeds.

- [ ] **P1.8 — Application Ports & Postgres Repositories**
  - **Scope:** Define `EventStorePort` and `StateRepoPort` in `application/ports/`; implement Postgres repositories in `adapters/persistence/repositories/` ensuring `ball_events` is strictly append-only (no `UPDATE`/`DELETE`).
  - **Done Gate:** Integration tests against local Postgres verify append-only storage, idempotency conflict handling, and snapshot save/load.

- [ ] **P1.9 — Cricsheet Importer & `RebuildInnings` Use Case**
  - **Scope:** Build `adapters/feeds/replay/cricsheet_loader.py`, `entrypoints/cli/load_cricsheet.py`, and `application/use_cases/rebuild_innings.py` (deterministic state rebuild from `ball_events`).
  - **Done Gate:** Importing a fixture match and running `rebuild_innings` twice produces byte-for-byte identical `innings_state`.

- [ ] **P1.10 — 20-Match Official Scorecard E2E Verification**
  - **Scope:** Create `backend/tests/e2e/test_scorecard_accuracy.py` importing 20 completed Cricsheet T20 matches, rebuilding innings, and asserting batting/bowling/extras/total/FoW equal official match totals 100%.
  - **Done Gate:** All 20/20 matches pass with zero discrepancies (`pytest tests/e2e/test_scorecard_accuracy.py`).

---

## Phase 2 — Live Pipeline & API/WebSocket Gateway

**Phase Exit Gate:** Replaying a Cricsheet match streams balls through `ingestor` → Postgres → Redis Streams → `analytics` → Redis Pub/Sub → FastAPI WS gateway with `p95 ≤ 1.5 s`, handles corrections cleanly, and exports `openapi.yaml` + TS types.

- [ ] **P2.1 — `FeedPort`, `PublisherPort`, `ClockPort` & `bootstrap.py`**
  - **Scope:** Define port interfaces in `application/ports/` and create `bootstrap.py` as the sole wiring root injecting adapters into use cases.
  - **Done Gate:** Unit tests with fake in-memory ports run without Postgres or Redis; `lint-imports` passes.

- [ ] **P2.2 — Cricsheet Replay Feed Adapter**
  - **Scope:** Implement `adapters/feeds/replay/replay_feed.py` implementing `FeedPort` with configurable speed factor (`1x`, `10x`, `60x`) and `entrypoints/cli/replay_match.py`.
  - **Done Gate:** Contract/unit test verifies deterministic `BallEvent` emission sequence at accelerated speed.

- [ ] **P2.3 — `IngestBallEvent` Use Case (Validation, Dedupe, `seq`, Corrections)**
  - **Scope:** Implement `application/use_cases/ingest_ball_event.py`: validate `BallEvent`, enforce idempotency on `(provider, provider_event_id, version)`, assign monotonic `seq`, persist to `ball_events` **before** publishing to `PublisherPort`.
  - **Done Gate:** Unit tests prove duplicate events are ignored, `version=2` corrections append cleanly, and publish never runs if DB write fails.

- [ ] **P2.4 — Redis Streams & Pub/Sub Adapters**
  - **Scope:** Implement `adapters/messaging/redis_streams.py` (`match:{id}:events` producer + consumer group) and `redis_pubsub.py` (`match:{id}:updates`).
  - **Done Gate:** Integration test against local Redis verifies stream publish, consumer group ack, and pub/sub delivery.

- [ ] **P2.5 — `ingestor` Worker Entrypoint**
  - **Scope:** Implement `entrypoints/workers/ingestor.py` reading from `FeedPort` (Replay in MVP) and executing `IngestBallEvent` with graceful shutdown (`SIGINT`/`SIGTERM`).
  - **Done Gate:** Running `ingestor` against a replay match appends all balls to `ball_events` and publishes to Redis Streams without errors.

- [ ] **P2.6 — `ApplyBallEvent` Use Case & `analytics` Worker**
  - **Scope:** Implement `application/use_cases/apply_ball_event.py` and `entrypoints/workers/analytics.py`: consume stream event, update `InningsState` via `state_reducer`, save snapshot to `innings_state`, publish update to `match:{id}:updates`.
  - **Done Gate:** Running `analytics` alongside `ingestor` updates `innings_state` in real time and handles duplicate delivery safely.

- [ ] **P2.7 — Live Correction Rebuild & Broadcast**
  - **Scope:** Extend `ApplyBallEvent` so `version > 1` triggers `RebuildInnings` from `ball_events`, replaces derived snapshots, and emits a `correction` message containing full authoritative state.
  - **Done Gate:** Integration test injects a `version=2` ball amendment mid-innings and verifies rebuilt scorecard and `correction` message match expected state.

- [ ] **P2.8 — FastAPI Read Endpoints (`/api/v1`)**
  - **Scope:** Implement `entrypoints/api/main.py`, routers (`matches.py`, `scorecard.py`, `charts.py`, `players.py`), and read use cases (`get_matches`, `get_match`, `get_scorecard`, `get_balls`, `get_charts`, `get_player`).
  - **Done Gate:** API integration tests verify `/matches`, `/matches/{id}`, `/scorecard`, `/balls?since_seq=`, `/charts`, and `/players/{id}` schemas and status codes.

- [ ] **P2.9 — WebSocket Gateway (`/ws/matches/{id}`)**
  - **Scope:** Implement `entrypoints/api/ws/gateway.py` and `messages.py`: subscribe to `match:{id}:updates`, send initial `snapshot`, stream `ball` & `correction` events with `seq`, and emit `heartbeat` every `15 s`.
  - **Done Gate:** Integration test connects a WS client, replays a match, verifies ordered `seq`, `snapshot` on connect, and latency `p95 ≤ 1.5 s`.

- [ ] **P2.10 — Export `openapi.yaml` & Generate Frontend TypeScript Entities**
  - **Scope:** Add script/CLI to export FastAPI OpenAPI schema to `docs/api/openapi.yaml` and generate TypeScript types into `frontend/src/entities/`.
  - **Done Gate:** `docs/api/openapi.yaml` and generated `frontend/src/entities/` files exist and `npx tsc --noEmit` passes.

---

## Phase 3 — Scorecard Parity UI (`B1`–`B6`, `B11`)

**Phase Exit Gate:** A replayed match updates the mobile-first Next.js UI (`360 px`+) live without page reload across Home, Live feed, Scorecard, Partnerships, Charts, and Match Info, and Playwright E2E passes.

- [ ] **P3.1 — Frontend REST & WebSocket Clients (`shared/api/`)**
  - **Scope:** Implement `frontend/src/shared/api/rest.ts` (TanStack Query / fetch) and `ws.ts` (auto-reconnect with exponential backoff, heartbeat tracking, `seq` gap detection triggering `/balls?since_seq=`).
  - **Done Gate:** Vitest unit tests verify reconnect backoff and automatic REST resync when a `seq` gap occurs.

- [ ] **P3.2 — Live Match Store (`stores/matchStore.ts`)**
  - **Scope:** Implement Zustand store applying `snapshot`, `ball`, and `correction` messages idempotently in `seq` order, storing `thisOver`, batters, bowler, and feed items.
  - **Done Gate:** Vitest tests achieve `≥ 90%` coverage on `matchStore.ts` including duplicate `seq`, out-of-order `seq`, and `correction` replacement.

- [ ] **P3.3 — Home Page: Match List (`B1`)**
  - **Scope:** Implement `features/match-list/` and `app/page.tsx` showing Live matches first, then Upcoming, then Recent, grouped by series, with loading/error/empty states.
  - **Done Gate:** Component test + manual check against local API lists replayed/loaded matches and navigates to `/matches/[id]`.

- [ ] **P3.4 — Match Layout & Sticky Live Score Header (`B2`)**
  - **Scope:** Implement `app/matches/[id]/layout.tsx` and `features/score-header/` showing team codes, `runs/wickets (O.B)`, CRR, chase target/needed/balls/RRR, striker (`*`) & non-striker, current bowler figures, `This over` chips, current partnership, status line, and tab navigation.
  - **Done Gate:** Vitest tests verify CRR/RRR display, chase math, and sticky header rendering at `360 px` width.

- [ ] **P3.5 — Live Tab: Ball-by-Ball Feed (`B3`)**
  - **Scope:** Implement `features/ball-feed/` and `app/matches/[id]/page.tsx` showing newest-first deliveries, fallback generated commentary when provider text is absent, end-of-over summary rows, and boundary/wicket highlights.
  - **Done Gate:** Component tests verify delivery order, end-of-over summary insertion, and boundary/wicket badge rendering.

- [ ] **P3.6 — Scorecard Tab (`B4`) & Partnerships (`B5`)**
  - **Scope:** Implement `features/scorecard/`, `features/partnerships/`, and `app/matches/[id]/scorecard/page.tsx` with batting table, bowling table, extras breakdown, Fall of Wickets, Yet to Bat, and horizontal split partnership bars.
  - **Done Gate:** Component tests verify all required columns (`R, B, 4s, 6s, SR` and `O, M, R, W, Econ, dots, wd, nb`) and split bar proportions.

- [ ] **P3.7 — Charts Tab (`B6`: Manhattan, Worm, Run-Rate)**
  - **Scope:** Implement `features/charts/` and `app/matches/[id]/charts/page.tsx` using Recharts/visx for side-by-side Manhattan bars with wicket markers, dual-innings Worm line chart, and CRR/RRR graph.
  - **Done Gate:** Charts render cleanly with sample and live-updated innings data without console/type errors.

- [ ] **P3.8 — Match Info Tab (`B11`)**
  - **Scope:** Implement `features/match-info/` and `app/matches/[id]/info/page.tsx` displaying venue/city, start time in user's local timezone, toss, playing XIs with roles/captain/keeper, and umpires (no weather yet—deferred to Post-MVP).
  - **Done Gate:** Component test verifies timezone formatting and XI role rendering.

- [ ] **P3.9 — Mobile-First Responsive Polish & Light/Dark Theme**
  - **Scope:** Implement light/dark theme toggle (Settings drawer/page) and verify all Phase 3 screens at `360 px` mobile and `1280 px` desktop breakpoints with loading/error states.
  - **Done Gate:** ESLint `boundaries`, `tsc --noEmit`, and `npm run build` pass with zero errors.

- [ ] **P3.10 — Playwright Live Replay E2E Test**
  - **Scope:** Add `frontend/tests/e2e/live-match.spec.ts` driving a replayed match and verifying Home → Match Page → Live header & feed update automatically without reload, plus Scorecard, Charts, and Info tabs.
  - **Done Gate:** Playwright test passes green against local backend + frontend.

---

## Phase 4 — Live Field View (`B7`)

**Phase Exit Gate:** Live Field View places ≥ 95% of provider-placed shots and ≥ 85% of commentary-parsed boundary shots accurately, supports all filters, mirrors for left-handers, and renders accessible shapes/list views.

- [ ] **P4.1 — Field Zone Config (`config/zones.yaml`)**
  - **Scope:** Define the 16 named cricket field zones, angle sectors (`0°–360°`), inner-ring vs outfield depth radius threshold, and left-hand mirror mapping in `config/zones.yaml`.
  - **Done Gate:** Config schema validation test loads `zones.yaml` and verifies complete `360°` non-overlapping coverage.

- [ ] **P4.2 — Pure Domain Zone Mapping & Left-Hand Mirroring**
  - **Scope:** Implement `domain/fieldview/zones.py`, `mirroring.py`, and `aggregates.py` converting `(x, y)` or `(angle, distance)` to `(zone_id, depth)` and mirroring for left-handed batters.
  - **Done Gate:** Unit tests cover every zone boundary angle, inner/outer depth threshold, and RHB vs LHB mirroring.

- [ ] **P4.3 — Commentary Phrase Map & Parser Fallback**
  - **Scope:** Create `config/commentary_phrases.yaml` and `adapters/parsing/commentary_parser.py` mapping commentary text (e.g. `"through cover"`, `"over long-on"`) to `(zone, depth)` with `source = "parsed"`.
  - **Done Gate:** Accuracy test against labeled/provider-placed boundary commentary fixtures achieves `≥ 85%` exact zone match.

- [ ] **P4.4 — `zone_stats` Persistence & Analytics Aggregation**
  - **Scope:** Add Alembic migration for `zone_stats` table (`match_id, innings_no, player_id, role, zone, depth, runs, balls, boundaries`), update `analytics` worker to compute/store placement & zone totals (and rebuild them on `RebuildInnings`).
  - **Done Gate:** Integration test verifies live `zone_stats` totals equal `RebuildInnings` totals; `ball` WS payload includes `placement`.

- [ ] **P4.5 — Field View Endpoint (`/api/v1/matches/{id}/fieldview`)**
  - **Scope:** Implement `get_fieldview` use case and FastAPI route supporting filters: `innings`, `batter`, `bowler`, `phase` (`powerplay`/`middle`/`death`), and `outcome`; regenerate `openapi.yaml` and `entities/`.
  - **Done Gate:** API integration tests verify each filter parameter and zone run/percentage calculations.

- [ ] **P4.6 — SVG Ground, Ball Lines & Animations (`Ground.tsx`, `BallLines.tsx`)**
  - **Scope:** Build `features/fieldview/Ground.tsx` (oval, 30-yard circle, pitch, 16 zone lines/labels, RHB/LHB mirror indicator) and `BallLines.tsx` (outcome color + distinct accessible line style, dashed style for `approximate`/`parsed` placements, smooth entry animation for live balls).
  - **Done Gate:** Vitest geometry tests and visual/DOM assertions verify line styles, colors, and approximate indicators.

- [ ] **P4.7 — Zone Shading, Filters, Feed Link & Accessible List View**
  - **Scope:** Build `ZoneLayer.tsx` (heatmap shading by runs + `%` of total + tap zone to list balls), `Filters.tsx` (batter, bowler, innings, over range, phase, outcome), ball-feed-to-field-view click highlight, and accessible text/table fallback view.
  - **Done Gate:** Playwright E2E test filters Field View by batter/bowler, taps a zone, taps a ball in feed to highlight on ground, and checks accessible list view.

---

## Phase 5 — Pressure Index (`B8`)

**Phase Exit Gate:** Pressure Index matches 15 hand-computed test cases 100%, computes live in `< 1 s` per legal ball, emits `pressure` WS updates, and renders Gauge, Component bars, Band reasons, and Innings chart.

- [ ] **P5.1 — Pressure Config (`config/pressure_v1.yaml`)**
  - **Scope:** Create `config/pressure_v1.yaml` defining weights (`D=0.25, B=0.25, R=0.35, W=0.15`), caps (`dots=6, drought=18, rrr_gap=6, par_gap=4, wickets_window=30, wickets_cap=3`), bands (`Low 0-30`, `Building 31-55`, `High 56-75`, `Extreme 76-100`), and MVP format par rates (`T20: 8.0`).
  - **Done Gate:** Config loader validates weights sum to `1.0` and bands cover `0–100` contiguously.

- [ ] **P5.2 — Pure Pressure Calculation & 15 Hand-Computed Cases**
  - **Scope:** Implement `domain/pressure/pressure_index.py` and `bands.py` computing `D`, `B`, `R`, `W`, and `PI` per legal ball (verifying wides/no-balls do not reset dot streak).
  - **Done Gate:** `test_pressure_index.py` passes all 15 hand-computed scenarios (chase vs batting first, wides, boundary reset, wicket clusters, edge clamps).

- [ ] **P5.3 — Band-Change Reason Generator (`reasons.py`)**
  - **Scope:** Implement `domain/pressure/reasons.py` emitting a plain-language one-line explanation from the top 2 driving components whenever PI changes band.
  - **Done Gate:** Unit tests verify accurate, human-readable reasons across all band transitions.

- [ ] **P5.4 — `pressure_points` Persistence, Worker & API/WS**
  - **Scope:** Add Alembic migration for `pressure_points` table, update `analytics` worker to persist per-legal-ball PI + `config_version` and publish `pressure` WS messages, add `GET /api/v1/matches/{id}/pressure?innings=`, and update `openapi.yaml` + `entities/`.
  - **Done Gate:** Integration test verifies `pressure_points` rows, `RebuildInnings` parity, `/pressure` REST response, and `pressure` WS event delivery (`< 1 s`).

- [ ] **P5.5 — Frontend Pressure Tab (`Gauge.tsx`, `Components.tsx`, `PressureChart.tsx`)**
  - **Scope:** Implement `features/pressure/` and `app/matches/[id]/pressure/page.tsx` with 0–100 Gauge + band badge + band-change reason, 4 horizontal component bars (`D, B, R, W`), and innings Pressure line chart with wicket markers (side-by-side with Field View on desktop).
  - **Done Gate:** Vitest + Playwright tests verify live PI updates on legal balls and wicket marker rendering.

- [ ] **P5.6 — Historical Backfill Sanity Check**
  - **Scope:** Run a local CLI script computing Pressure Index across the 20 fixture Cricsheet matches and inspect band distribution (`Low`, `Building`, `High`, `Extreme`).
  - **Done Gate:** All 4 pressure bands occur meaningfully across the 20 matches (not stuck in a single band).

---

## Phase 6 — Remaining MVP Features (`B9`, `B10`) & Full Local Verification

**Phase Exit Gate:** All 11 Basic features (`B1`–`B11`) and all 10 Basic User Stories (`US-B1`–`US-B10`) pass end-to-end verification locally. MVP is complete.

- [ ] **P6.1 — Match Follows & Alert Preferences (`B9` Backend + Store)**
  - **Scope:** Add Alembic migration for `follows` and `alert_prefs` (keyed by local user/client profile ID), REST endpoints to toggle follow & per-event alert preferences (`wicket`, `4`, `6`, `50/100`, `five-for`, `pressure_high_extreme`), and event deduplication logic keyed by `(match_id, event_id, alert_type)`.
  - **Done Gate:** Tests prove alert preferences persist, events fire once per `event_id` (no duplicates on reconnect/resync), and disabled alert types are suppressed.

- [ ] **P6.2 — In-App Alerts UI & Settings Screen (`B9`)**
  - **Scope:** Implement `features/alerts/` (toast/banner notifications + follow toggle + browser Notification API opt-in if supported) and Settings view (alert toggles, light/dark theme, timezone).
  - **Done Gate:** Playwright test toggles alerts on/off, triggers a wicket/boundary/pressure spike during replay, and verifies expected alerts appear without duplicates.

- [ ] **P6.3 — Player Card Bottom Sheet (`B10`)**
  - **Scope:** Implement `GET /api/v1/players/{id}` aggregation (this-match batting/bowling + career format stats from local `ball_events`) and `features/player-card/` bottom sheet triggered by tapping any player name in Header, Feed, Scorecard, or Info.
  - **Done Gate:** API + Playwright test opens Player Card bottom sheet from Scorecard and verifies accurate match & career figures.

- [ ] **P6.4 — Full MVP Acceptance Suite (`US-B1` to `US-B10`)**
  - **Scope:** Run full backend suite (`ruff`, `mypy --strict`, `lint-imports`, `pytest` unit/contract/integration/20-match E2E) and full frontend suite (`eslint`, `tsc --noEmit`, `vitest`, `playwright` including reconnect/resync test `US-B10` and `360 px` mobile viewport).
  - **Done Gate:** 100% of checks pass green on a clean local replay run; MVP sign-off achieved.

---

## Post-MVP Backlog (Locked Until Phase 6 Sign-Off)

Do **not** implement any item below during MVP development:

- **Deployment & Ops:** Cloud deployment (`deploy.yml`, `infra/deploy/`), Prometheus + Grafana dashboards, Sentry integration, k6 5,000-client load testing, live paid feed provider integration & on-call runbooks.
- **Advanced Features (`A0`–`A4`):**
  - **Phase 7 (`A0`):** Conditions & Context (Top-40 venue boundaries, Open-Meteo weather polling, dew risk, ball age, pitch trend, venue par run rate v2).
  - **Phase 8 (`A1`):** Decision Explainer (`ml/` scaffold, feature tables, `n ≥ 30` factor scoring, templates, 50-ball review).
  - **Phase 9 (`A2`):** Captain Tendencies (bowling changes, `n ≥ 10` situations, LightGBM next-bowler prediction, MLflow registry).
  - **Phase 10 (`A3`):** Shot & Next-Ball Prediction (T1/T2/T3 models, calibration, gap map, accuracy tracker).
  - **Phase 11 (`A4`):** Post-Innings Analysis Report & shareable summary.
