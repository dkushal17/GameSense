# Cricket Live Insights — PRD & TRD

Dec 5, 2026 · @Vision

## 1. Overview

Cricket Live Insights is a live-match companion for hardcore cricket fans. It ships in two stages: a **Basic version** that matches the mainstream scorecard apps (Cricbuzz, ESPNcricinfo) and adds a live field view and a pressure index, then an **Advanced version** that explains *why* players and captains make their choices and predicts the next delivery.

### 1.1 Problem

Scorecard apps report what happened: runs, wickets, overs. They do not show where on the field runs are scored, how pressure is building, or why a bowler, batter or captain chose an option. Fans who want that depth have to piece it together from commentary text and TV pundits.

### 1.2 Vision

Show the match the way players and coaches read it: every ball placed on the field, the pressure on both sides in numbers, and plain-language reasons and predictions backed by historical data, conditions and venue.

### 1.3 Goals

| Version | Goal | Measure of success |
| --- | --- | --- |
| Basic | Feature parity with mainstream scorecards for live matches | Every ball appears within 5 s of the data feed; scorecard matches the official scorecard 100% |
| Basic | Live field view of where each ball went | ≥ 95% of scoring shots placed in a field zone |
| Basic | Pressure index per ball | Index updates within 1 s of each ball; fans can read why it moved |
| Advanced | Decision explainer for batters and bowlers | Each explanation cites ≥ 2 factors (history, venue, weather, pitch, ball) |
| Advanced | Captain tendency model | Next-bowler prediction top-1 accuracy ≥ 55% on held-out matches |
| Advanced | Next-ball and shot prediction from the field set | Calibrated probabilities (Brier score better than the baseline frequency model) |

### 1.5 Target users

| Persona | Who | Needs |
| --- | --- | --- |
| Hardcore fan | Follows every ball, knows players' records | Depth beyond the score, field placement, pressure, tactics |
| Fantasy player | Picks teams for fantasy leagues | Matchups, player form, venue patterns |
| Club player or coach | Plays or coaches the game | Tactical reasoning, captain patterns, field-based plans |
| Content creator | Writes or posts about cricket | Shareable insights and charts |

### 1.6 Formats covered

T20 first (most data, most live demand), then ODI, then Test. Every model is trained and shown per format; nothing is mixed across formats.

## 2. PRD — Basic version

The Basic version has 11 features (B1–B11). B1–B6 and B11 give parity with mainstream scorecard apps; B7 (Live Field View) and B8 (Pressure Index) are the differentiators that ship first.

### 2.1 Feature list

| ID | Feature | Priority | Summary |
| --- | --- | --- | --- |
| B1 | Match list | P0 | Live, upcoming and recent matches, grouped by series |
| B2 | Live score header | P0 | Score, overs, run rates, target, batters at the crease, bowler, this over |
| B3 | Ball-by-ball feed | P0 | Every delivery as a line of commentary, newest first |
| B4 | Full scorecard | P0 | Batting, bowling, extras, fall of wickets, yet to bat |
| B5 | Partnerships | P1 | Every partnership with runs, balls and each batter's share |
| B6 | Match charts | P1 | Manhattan, worm, run-rate graph |
| B7 | Live Field View | P0 | Field diagram showing where every ball was hit, with filters |
| B8 | Pressure Index | P0 | 0–100 score per ball with its components and an innings chart |
| B9 | Alerts | P2 | Push or in-app alerts for wickets, boundaries, milestones, pressure spikes |
| B10 | Player card | P2 | Tap a player for career and this-match stats |
| B11 | Match info | P1 | Venue, toss, playing XIs, umpires, weather |
| B12 | Win probability | P1 | Each side's chance of winning after every legal ball, from a transparent formula ([ADR 0005](./adr/0005-win-probability-formula.md)) |

### 2.2 B2 — Live score header

Shown at the top of every match screen and kept on screen while scrolling.

- Team names and short codes, innings score `runs/wickets`, overs as `O.B` (e.g. 14.3).
- Current run rate (CRR) = runs ÷ legal balls × 6, two decimals.
- In a chase: target, runs needed, balls left, required run rate (RRR) = runs needed ÷ balls left × 6.
- Striker (marked \*) and non-striker with runs and balls; current bowler with overs-maidens-runs-wickets.
- This over: one chip per delivery (`•` dot, `1`–`6`, `W`, `wd`, `nb`, `lb`, `b`).
- Current partnership: runs and balls.
- Match status line: toss result, "needs X off Y", or the result.

### 2.3 B3 — Ball-by-ball feed

- One row per delivery: over.ball, bowler to batter, outcome, short text.
- Text comes from the provider's commentary when present; otherwise it is generated from the event ("Bumrah to Kohli, FOUR, through cover").
- End-of-over summary row: runs in the over, score, batters, bowler figures.
- Wickets and boundaries are highlighted; tapping a ball opens it on the Field View.

### 2.4 B4 — Full scorecard

| Block | Columns |
| --- | --- |
| Batting | Batter, dismissal, R, B, 4s, 6s, SR |
| Bowling | Bowler, O, M, R, W, Econ, dots, wd, nb |
| Extras | b, lb, wd, nb, penalty, total |
| Fall of wickets | Score-wicket (batter, over) |
| Yet to bat | Names in batting order |

The totals must equal the official scorecard exactly (acceptance test against completed matches).

### 2.5 B5 — Partnerships

For each wicket: partnership runs, balls, run rate, each batter's runs and balls in it, and extras. Shown as horizontal split bars (batter A share | batter B share).

### 2.6 B6 — Match charts

- **Manhattan:** runs per over as bars, wickets marked as dots on the bar; both innings side by side.
- **Worm:** cumulative runs against overs for both innings on one chart, wickets marked.
- **Run-rate graph:** CRR per over and, in a chase, RRR per over.

### 2.7 B7 — Live Field View

A top-down cricket ground showing where every ball went.

**Field model**

- Ground drawn as an oval with the 30-yard circle and the pitch in the centre.
- 16 named zones by angle from the striker (e.g. third man, point, cover, extra cover, long-off, long-on, midwicket, square leg, fine leg) × 2 depths (inner ring, outfield).
- The field mirrors automatically for left-handed batters.

**Per ball**

- A line from the striker to the landing point; colour by outcome: dot (grey), 1–3 (blue), 4 (green), 6 (purple), wicket (red, caught position marked).
- New balls animate in as they arrive.

**Filters and views**

- Filter by batter, bowler, innings, over range, phase (powerplay 1–6, middle 7–15, death 16–20 for T20), outcome.
- Zone view: each zone shaded by runs, with runs and % of total.
- Tap a zone to list the balls in it.

**Data rule:** placement comes from the provider's shot coordinates or zone. If the feed has none, the commentary parser (TRD §4.6) maps phrases like "through cover" to a zone, and the ball is marked as *approximate*. Balls with no placement are counted but not drawn.

Prototype ([ADR 0009](./adr/0009-field-view-from-match-commentary.md)): placement is parsed from a commentary file supplied for the match, since Cricsheet has neither coordinates nor commentary.

### 2.8 B8 — Pressure Index

A 0–100 score of pressure on the batting side, recomputed after every legal delivery.

**Components** (each scaled to 0–1):

| Component | Symbol | Formula | Why it matters |
| --- | --- | --- | --- |
| Dot-ball streak | D | min(consecutive dots ÷ 6, 1) | Dots build pressure ball by ball |
| Boundary drought | B | min(balls since last boundary ÷ 18, 1) | Long gaps force risky shots |
| Rate gap | R | Chase: clamp((RRR − CRR) ÷ 6, 0, 1). Batting first: clamp((par RR − CRR) ÷ 4, 0, 1) | How far behind the needed or par scoring rate |
| Recent wickets | W | min(wickets in last 30 balls ÷ 3, 1) | Collapses raise pressure on new batters |

```latex
PI = 100 \times (0.25\,D + 0.25\,B + 0.35\,R + 0.15\,W)
```

- Weights and caps live in a versioned config file (`pressure_v1.yaml`), never in code.
- Par run rate in Phase 1 = format default (T20: 8.0); from Phase 3 it comes from the venue's historical average.
- Wides and no-balls do not reset the dot streak but do count as runs.
- **Competition profiles** ([ADR 0006](./adr/0006-pressure-competition-profiles.md), `pressure_v2.yaml`): a competition can override the par run rate and the dot/drought caps with values from its own statistics. IPL: par 10.3, drought cap 12, dot cap 3. Weights and bands never change per competition.

**Bands:** 0–30 Low, 31–55 Building, 56–75 High, 76–100 Extreme.

> **Prototype display ([ADR 0007](./adr/0007-header-only-insights-and-team-colours.md)):** only a compact meter (value + band, reason as tooltip) in the score header; the component bars and innings chart below are deferred.

**Display**

- A gauge with the number and band, and the four components as small bars so fans see why it moved.
- A line chart of the index across the innings with wickets marked.
- A one-line reason when it changes band: "Pressure High: 9 balls without a boundary, RRR 2.4 above CRR."

### 2.8a B12 — Win Probability

Each side's chance of winning, recomputed after every legal delivery. A transparent, config-driven formula (`win_probability_v1.yaml`), not a trained model; ML prediction stays in the Advanced phases.

- **Resources left:** expected further runs `E = balls left × runs per ball × (wickets in hand ÷ 10)^α`.
- **Chase:** margin `m = E − (runs needed − 0.5)`, spread `σ = s × √(balls left) + σ₀`; chasing side wins with probability `Φ(m ÷ σ)`.
- **Batting first:** projected total `T = runs + E`; the chase of a full innings is expected to make `E(all balls, 10 wickets)` with spread `σ_full`; batting side wins with `Φ((T + 0.5 − E_full) ÷ √(σ² + σ_full²))`.
- **Finished:** target reached → 100%; out of balls or wickets with runs still needed → 0% (scores level → 50%).
- Before the first ball: 50%. Runs per ball, `α`, `s` and `σ₀` per format live in config, never in code.

**Display:** in the score header next to the score, on every tab: a split bar in both teams' colours with their percentages ([ADR 0007](./adr/0007-header-only-insights-and-team-colours.md)).

### 2.9 B9–B11

- **B9 Alerts:** user follows a match; alerts for wicket, 4, 6, 50/100, five-for, and Pressure Index entering High or Extreme. Each alert type can be switched off.
  - Prototype ([ADR 0008](./adr/0008-prototype-alerts-in-browser.md)): the backend attaches each ball's alerts to the ball; the browser shows them as toasts (optional desktop notification), keeps follow and per-type switches in local storage, and fires only for balls that arrive live.
- **B10 Player card:** photo placeholder, role, batting and bowling style, this-match figures, career runs, average, strike rate, wickets, economy in this format.
- **B11 Match info:** venue and city, start time in the user's time zone, toss, playing XIs with roles, umpires, current weather (temperature, humidity, wind).

### 2.10 Screens

1. **Home:** live matches first, then upcoming, then recent.
2. **Match page** with the score header and tabs: Live (B3 feed) · Scorecard (B4, B5) · Field View (B7) · Charts (B6) · Info (B11). The Pressure Index (B8, as a compact meter) and win probability (B12, as a split bar) sit in the score header on every tab; the Live tab shows only the ball feed ([ADR 0007](./adr/0007-header-only-insights-and-team-colours.md)). Teams are shown in their jersey colours.
3. **Player card** as a bottom sheet over the match page.
4. **Settings:** alerts, theme (light/dark), time zone.

Mobile-first layout (360 px wide and up); desktop shows the Pressure Index and win probability side by side.

### 2.11 User stories and acceptance criteria

| ID | As a fan I want… | Acceptance criteria |
| --- | --- | --- |
| US-B1 | to see all live matches on opening the app | Live matches listed within 2 s of load; tapping opens the match page |
| US-B2 | the score to update without refreshing | New ball shown ≤ 5 s after the feed publishes it; no page reload |
| US-B3 | to read every ball's commentary | Every delivery present in order; end-of-over rows correct |
| US-B4 | an accurate scorecard | Totals equal the official scorecard on 20 completed test matches |
| US-B5 | to see where a batter scores | Field View filtered to that batter shows all their scoring shots with placement data |
| US-B6 | to see where a bowler is hit | Field View filtered by bowler shows runs conceded per zone |
| US-B7 | to understand pressure at a glance | Gauge, band and component bars update ≤ 1 s after each ball |
| US-B8 | to see how pressure changed over the innings | Pressure chart covers every legal ball, wickets marked |
| US-B9 | alerts only for what I care about | Each alert type can be toggled; no duplicate alerts for one event |
| US-B10 | the app to recover if my connection drops | On reconnect the app fetches missed balls and shows the correct state |

## 3. PRD — Advanced version

The Advanced version adds four features (A1–A4) that explain and predict decisions. All of them rest on one shared foundation, the **Conditions & Context service** (A0), which must ship first.

### 3.1 Feature list

| ID | Feature | Priority | Summary |
| --- | --- | --- | --- |
| A0 | Conditions & Context service | P0 (foundation) | Venue dimensions, live weather, dew risk, pitch and ball-age state, historical player data |
| A1 | Decision Explainer | P0 | Why a batter or bowler chose an option, with the factors behind it |
| A2 | Captain Tendencies | P0 | Habits of each captain in each game situation, and next-bowler prediction |
| A3 | Field-based shot and next-ball prediction | P1 | Where the batter is likely to hit given the field, and what the bowler is likely to bowl next |
| A4 | Post-innings analysis report | P2 | One page per innings that pulls A1–A3 together |

### 3.2 A0 — Conditions & Context service

| Factor | Data held | Source | Refresh |
| --- | --- | --- | --- |
| Ground dimensions | Boundary length in metres for 8 directions (straight, long-on, midwicket, square leg, fine leg, third man, point, cover, long-off), ground orientation (degrees from north) | Curated venue table, built once per venue and reviewed per season | Per match (boundary ropes move) |
| Wind | Speed (km/h), direction (degrees), converted to the ground: "helping hits to long-on" | Weather API (e.g. Open-Meteo) | Every 15 min |
| Dew | Dew point, temperature, humidity, start time, day/night flag → dew risk Low/Medium/High and estimated onset over | Weather API + rule model | Every 15 min |
| Pitch | Pre-match report text, venue history (avg 1st-innings score, pace vs spin wickets and economy), in-match trend (economy and wickets by bowler type, by innings) | Venue history from historical data + live match | Per over |
| Ball condition | Ball age (overs since new ball), historical swing/spin effectiveness by ball age at this venue (economy and wickets of pace vs spin by over band) | Derived | Per ball |
| Player history | Batter vs bowler type, vs specific bowler, by phase, by zone; bowler vs batter hand, by phase | Historical ball-by-ball data + placement data | Nightly |

### 3.3 A1 — Decision Explainer

Explains the choice behind a delivery, a shot or a bowling plan, using the A0 factors.

**When it appears**

- On tapping any ball in the feed or the Field View.
- As an end-of-over card ("Why that over went for 18").
- In the post-innings report (A4).

**What it explains**

| Decision | Example explanation |
| --- | --- |
| Batter targets a zone | "Kohli hit 3 of 4 boundaries to long-on. That boundary is 64 m, the shortest at this ground, and the wind is behind it at 18 km/h." |
| Batter plays defensively | "Defending against Rashid: he averages 14 against wrist spin in the middle overs, and has been dismissed by him twice." |
| Bowler changes length | "Bowling short at the body: this batter scores at 98 SR against short balls vs 160 against full." |
| Spinners avoided | "No spin since over 12: dew risk High, spinners at this venue concede 2.1 more runs per over after over 12 in night games." |
| Pace on early | "Pace in overs 1–4: new ball, pace takes 62% of powerplay wickets at this venue." |

**How it works (product view)**

1. Each candidate factor is scored for how strongly it supports the observed choice (historical stat difference, sample size, current condition).
2. The top 2–3 factors with enough evidence are shown, strongest first, each as a factor card (icon, one line, the number behind it).
3. A one-sentence summary is built from templates using only the computed numbers.

**Rules**

- Every number shown has its sample size on tap ("n = 41 balls").
- A factor with fewer than 30 balls of history is not shown.
- Wording says "likely because" or "consistent with", never a claim of the player's actual intent.
- If no factor clears the evidence bar, show nothing rather than a weak reason.

### 3.4 A2 — Captain Tendencies

Models the habits of the fielding captain from past matches and the current one.

**Decisions modelled**

- Bowling changes: who comes on, when, and after what (expensive over, wicket, new batter, phase change).
- Bowler usage plan: when the strike bowlers are used (powerplay, middle, death), overs saved for the death.
- Field moves: fielders in or out of the ring, slip removed, deep fielders added (only where field data exists; see A3 data tiers).
- DRS use: reviews used, success rate, in which situations.

**What fans see**

- Tendency cards with the number and sample size: "Brings on a spinner straight after a 10+ run over: 78% (18 of 23)."
- Next-bowler prediction before each over: top 3 bowlers with probabilities.
- Death-over plan: which bowlers are likely to bowl overs 17–20, based on overs left and history.
- A "surprise" flag when the captain does something they rarely do (< 10% historical).

**Rules**

- A tendency needs ≥ 10 matching situations to be shown; always show n.
- Captain history is per format and covers the last 3 years by default.
- When the captain changes mid-match, the model switches to the new captain.

### 3.5 A3 — Field-based shot selection and next-ball prediction

Predicts where the batter will try to score given the field, and what the bowler is likely to bowl next.

**Data tiers** (the feature does as much as the data feed allows):

| Tier | Data needed | Predictions shown |
| --- | --- | --- |
| T1 | Ball-by-ball outcomes + shot placement | Outcome probabilities for the next ball (dot, 1, 2, 3, 4, 6, wicket); likely scoring zones for this batter vs this bowler type |
| T2 | T1 + line and length per delivery | Next delivery length (yorker, full, good, short) and line (off, middle, leg, wide) probabilities; bowler sequence patterns |
| T3 | T2 + fielder positions | Gaps in the current field matched to the batter's zones; shot direction given the field; "field is set for X" reading |

**What fans see**

- **Next ball card:** top outcome and delivery-type probabilities, refreshed before each ball.
- **Gap map (T3):** the Field View with fielders, the batter's strong zones and unprotected zones highlighted.
- **Shot prediction:** "If full: 55% drive through cover/long-off."
- **Called it:** after the ball, the card shows whether the most likely outcome happened.
- **Accuracy tracker:** the model's hit rate and calibration for this match and this season.

**Rules**

- Probabilities are calibrated: a shown 20% happens about 20% of the time (checked weekly).
- Never show a single outcome as certain; always the top 3 with numbers.
- No betting language, odds formats or links.

### 3.6 A4 — Post-innings analysis report

At the end of each innings, one scrollable page: key phases, the Pressure Index curve, top 5 explained decisions (A1), the captain's plan against their tendencies (A2), and how the predictions did (A3). Shareable as an image.

### 3.7 User stories and acceptance criteria

| ID | As a fan I want… | Acceptance criteria |
| --- | --- | --- |
| US-A1 | to know why a bowler changed his plan | Tapping a ball shows ≥ 2 factor cards with numbers and n, or a "no clear reason" note |
| US-A2 | to see how the ground and weather shape play | Info tab shows boundary lengths by direction, wind arrow relative to the ground, dew risk and onset over |
| US-A3 | to know what a captain usually does | Captain tab shows ≥ 5 tendencies, each with % and n |
| US-A4 | to guess who bowls next | Next-bowler top 3 shown ≥ 10 s before each over begins |
| US-A5 | to see where the batter will target | Field View shows likely scoring zones for the current batter vs current bowler type |
| US-A6 | to see the next-ball forecast | Next ball card updates before every delivery; accuracy tracker visible |
| US-A7 | a summary after each innings | Report available ≤ 2 min after the innings ends |

## 4. TRD — Technical requirements

The system is an event-driven modular monolith: one Python codebase with hexagonal (ports and adapters) layers, run as separate processes (ingestor, analytics worker, API/WebSocket gateway), with a Next.js web client. Every ball is stored once as an immutable event; everything the fan sees is derived from that event log.

### 4.1 Architecture

&#91;embedded content: System architecture · event flow for one ball\]

The ingestor writes each ball to the Postgres event log before publishing it; the analytics worker derives state, Pressure Index and zones; the API pushes updates to clients. The dashed box joins in the Advanced phases.

**Runtime processes**

| Process | Responsibility | Scales by |
| --- | --- | --- |
| `ingestor` | Polls or subscribes to the live feed, converts provider data to canonical `BallEvent`, validates, de-duplicates, stores, publishes | One instance per provider; matches sharded across instances |
| `analytics` | Consumes events, rebuilds match state, computes Pressure Index, Field View aggregates; later A0–A3 features and model inference | Consumer group on Redis Streams |
| `api` | REST for snapshots and history; WebSocket gateway pushing live updates | Horizontal, stateless |
| `scheduler` | Starts and stops ingestion per match, weather polling, nightly history and training jobs | Single instance (leader lock) |
| `web` | Next.js client | CDN + server instances |

**Event flow for one ball**

1. Provider publishes the delivery.
2. `ingestor` adapter maps it to `BallEvent` (canonical schema, §4.4), assigns `seq`, checks idempotency on `provider_event_id`.
3. Event is appended to `ball_events` in PostgreSQL, then published to Redis Stream `match:{id}:events`.
4. `analytics` reads the event, applies it to the match state (pure domain functions), computes derived values (scorecard, Pressure Index, zone totals).
5. Derived update is written to Postgres (snapshot tables) and published to `match:{id}:updates`.
6. `api` WebSocket gateway pushes the update to every subscribed client.
7. Client store applies the update; if `seq` has a gap, it calls the REST resync endpoint.

**Corrections:** providers often amend earlier balls. An amendment is a new event version with the same `provider_event_id`; analytics rebuilds that innings' state from the event log and sends a `correction` message with the full new state.

### 4.2 Layers inside the backend (hexagonal)

| Layer | Contains | May import | Must never import |
| --- | --- | --- | --- |
| `domain` | Entities (Match, Innings, Ball, Player), value objects (Overs, Score), pure rules (scoring, run rates, Pressure Index, zone mapping) | Python stdlib only | Frameworks, DB, HTTP, Redis, application, adapters |
| `application` | Use cases (`ApplyBallEvent`, `GetScorecard`, `ComputePressure`), port interfaces (`FeedPort`, `EventStorePort`, `PublisherPort`, `WeatherPort`) | `domain` | Adapters, frameworks |
| `adapters` | Implementations of ports: provider feed clients, Postgres repositories, Redis publisher, weather client, ML model loader | `application`, `domain` | `entrypoints` |
| `entrypoints` | FastAPI routes, WebSocket gateway, worker mains, CLI | All of the above | — |

Dependency rule: arrows point inward only (entrypoints → adapters → application → domain). This is enforced in CI with `import-linter` (§7.1).

### 4.3 Tech stack

| Area | Choice | Why |
| --- | --- | --- |
| Backend language | Python 3.12 | Same language for API, analytics and ML |
| Web framework | FastAPI + Uvicorn | Async, WebSockets built in, Pydantic validation |
| Validation / schemas | Pydantic v2 | One schema for feed, API and events |
| Database | PostgreSQL 16 | Relational match data, JSONB for flexible fields |
| ORM / migrations | SQLAlchemy 2.0 + Alembic | Typed queries, versioned migrations |
| Stream / pub-sub / cache | Redis 7 (Streams + pub/sub + cache) | Low latency fan-out, consumer groups |
| Frontend | Next.js 15 (App Router) + TypeScript + Tailwind CSS | SSR for match pages, PWA support |
| Client state | Zustand (live state) + TanStack Query (REST) | Small, predictable stores |
| Visualisation | D3 (field view, gauges) + visx/Recharts (charts) | Full control of the SVG ground |
| ML (Advanced) | pandas/Polars, scikit-learn, LightGBM, SHAP, MLflow | Tabular models, explanations, model registry |
| Testing | pytest, Hypothesis, Testcontainers; Vitest, Playwright | Unit, property, integration, end-to-end |
| Quality gates | Ruff, mypy (strict), import-linter; ESLint, TypeScript strict | Style, types, architecture rules |
| Packaging / run | Docker + Docker Compose (local), GitHub Actions (CI) | Same images local and cloud |
| Observability | structlog (JSON logs), Prometheus + Grafana, Sentry | Latency and error tracking per match |

### 4.4 Data sources

| Source | Use | Notes |
| --- | --- | --- |
| Live cricket data provider (choose in Phase 0: e.g. Sportradar, EntitySport, Roanuz, CricketData.org) | Live ball-by-ball, commentary, scorecard; shot placement if available | **Selection criterion #1: provides wagon-wheel coordinates or zones.** #2: line/length (for A3 T2). #3: price and rate limits. |
| Cricsheet (cricsheet.org) | Historical ball-by-ball for all formats | Free; no placement, line/length or fields. Used for history, captain models, outcome models |
| Replay simulator (built in-house) | Plays a Cricsheet match as a live feed at real or fast speed | Development and tests without a paid feed |
| Open-Meteo (or similar) | Temperature, humidity, dew point, wind speed and direction | Free tier enough for Basic + A0 |
| Venue table (curated) | Boundary lengths by direction, ground orientation, coordinates | Built by hand for the top 40 venues first |

### 4.5 Canonical event schema

Every provider is mapped into this one shape. Nothing downstream ever reads provider-specific fields.

```python
class BallEvent(BaseModel):
    event_id: UUID                # internal id
    provider: str                 # e.g. "entitysport"
    provider_event_id: str        # idempotency key
    version: int                  # 1, then +1 per correction
    match_id: UUID
    innings_no: int               # 1..4
    seq: int                      # strictly increasing per match
    over_no: int                  # 0-based over
    ball_in_over: int             # 1..n, includes extras
    legal_ball: bool              # False for wides / no-balls
    bowler_id: UUID
    striker_id: UUID
    non_striker_id: UUID
    runs_bat: int
    extras_type: Literal["none","wide","noball","bye","legbye","penalty"]
    extras_runs: int
    extras_detail: ExtrasDetail | None  # per-type split when extras combine (ADR 0003)
    is_boundary: bool
    wicket: Wicket | None         # kind, player_out_id, fielder_ids
    placement: Placement | None   # zone (1..16), depth (inner/outer), x,y (0..1), source: provider|parsed
    delivery: Delivery | None     # line, length, speed_kmh, type (Advanced T2)
    commentary: str | None
    occurred_at: datetime
    received_at: datetime
```

### 4.6 Commentary parser (placement fallback)

- A dictionary of phrases to zones ("through cover" → zone 5 cover, outfield if FOUR; "over long-on" → long-on, outer).
- Handles batter hand (mirror zones for left-handers).
- Rule-based in Phase 2; a small text classifier trained on provider-placed balls can replace it later.
- Every parsed placement has `source = parsed` and is drawn as approximate.
- Target: ≥ 85% of boundary balls placed correctly against provider-placed matches.

### 4.7 Database tables

| Table | Key columns | Notes |
| --- | --- | --- |
| `teams`, `players`, `venues`, `series` | ids, names, provider id maps; venues hold `boundary_m` (JSONB by direction), `orientation_deg`, lat/lon | Reference data |
| `matches` | id, series\_id, venue\_id, format, start\_time, status, toss, captain ids, provider ids |  |
| `match_players` | match\_id, team\_id, player\_id, batting\_order, role, is\_captain, is\_keeper | Playing XI |
| `ball_events` | full `BallEvent`; unique (`provider`,`provider_event_id`,`version`); index (`match_id`,`seq`) | Append-only, never updated |
| `innings_state` | match\_id, innings\_no, last\_seq, JSONB snapshot (score, batters, bowlers, partnerships, FoW) | Rebuilt from events |
| `pressure_points` | match\_id, innings\_no, seq, pi, d, b, r, w, config\_version | One row per legal ball |
| `zone_stats` | match\_id, innings\_no, player\_id, role (bat/bowl), zone, depth, runs, balls, boundaries | Field View aggregates |
| `weather_obs` | venue\_id, observed\_at, temp\_c, humidity, dew\_point\_c, wind\_kmh, wind\_deg | Advanced A0 |
| `field_settings` | match\_id, seq, fielder positions (JSONB) | Advanced A3 T3, only if the feed provides it |
| `captain_decisions` | match\_id, over\_no, captain\_id, decision\_type, chosen, context features (JSONB) | Derived for A2 |
| `predictions` | match\_id, seq, model\_name, model\_version, outputs (JSONB), actual (JSONB) | Every prediction logged with its outcome |
| `users`, `follows`, `alert_prefs` | user id, email, followed matches, alert toggles | Only personal data held |

### 4.8 API

**REST (prefix `/api/v1`)**

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/matches?status=live\|upcoming\|recent` | Match list (B1) |
| GET | `/matches/{id}` | Match info + current state snapshot with `seq` (B2, B11) |
| GET | `/matches/{id}/scorecard` | Scorecard and partnerships (B4, B5) |
| GET | `/matches/{id}/balls?innings=&since_seq=` | Ball list for the feed and resync (B3) |
| GET | `/matches/{id}/fieldview?innings=&batter=&bowler=&phase=&outcome=` | Placed balls + zone totals (B7) |
| GET | `/matches/{id}/pressure?innings=` | Pressure series (B8) |
| GET | `/matches/{id}/charts` | Manhattan, worm, run-rate series (B6) |
| GET | `/players/{id}` | Player card (B10) |
| GET | `/matches/{id}/conditions` | A0 conditions |
| GET | `/matches/{id}/explain?seq=` | A1 factor cards |
| GET | `/captains/{id}/tendencies?format=` | A2 tendencies |
| GET | `/matches/{id}/predictions/next` | A2 next bowler + A3 next ball |

**WebSocket `/ws/matches/{id}`** — server messages, each with `type`, `match_id`, `seq`, `ts`, `payload`:

| type | When | Payload |
| --- | --- | --- |
| `snapshot` | On subscribe | Full current state |
| `ball` | Each delivery | BallEvent + new state delta |
| `pressure` | Each legal ball | PI value, components, band, reason |
| `correction` | Provider amends a ball | Full innings state |
| `prediction` | Before each ball/over (Advanced) | Next-ball and next-bowler probabilities |
| `heartbeat` | Every 15 s | Last `seq` |

Client rule: if a message's `seq` is not last `seq` + 1, call `GET /balls?since_seq=` and replay before applying.

### 4.9 ML and analytics pipeline (Advanced)

1. **Feature build (nightly):** from `ball_events` + Cricsheet history into feature tables per model (batter-vs-bowler-type, venue phase stats, captain situations).
2. **Training (weekly or on demand):** LightGBM models, time-based split (train on older seasons, test on the latest season; never random split).
3. **Calibration:** isotonic calibration on a validation season.
4. **Registry:** MLflow stores model, metrics, feature list and data window; the analytics worker loads the model marked `production`.
5. **Online inference:** in `analytics`, under 100 ms per ball; predictions logged to `predictions`.
6. **Monitoring:** daily job compares predictions with outcomes (log loss, Brier, top-k accuracy, calibration curve); alert if worse than the frequency baseline.

| Model | Target | Key features | Metric to beat |
| --- | --- | --- | --- |
| Next bowler (A2) | Which bowler bowls next over | Overs left per bowler, figures today, phase, score state, batter hands, captain history | Top-1 ≥ 55%, top-3 ≥ 85% |
| Next-ball outcome (A3 T1) | dot/1/2/3/4/6/W | Batter vs bowler type, phase, balls faced, pressure components, venue | Log loss below frequency baseline |
| Delivery type (A3 T2) | Length and line class | Bowler sequence (last 6 balls), batter, phase, previous outcome | Log loss below bowler-frequency baseline |
| Shot zone (A3) | Zone of the next scoring shot | Batter zone history, bowler type, length (T2), field gaps (T3) | Top-3 zone accuracy ≥ 60% |
| Decision factors (A1) | Factor scores, not a model | Statistical difference vs baseline with sample size, plus SHAP from the models above | Reviewed by hand on 50 balls |

### 4.10 Non-functional requirements

| Area | Requirement |
| --- | --- |
| Latency | Feed received → client updated: p95 ≤ 1.5 s inside our system |
| Availability | 99.5% during live matches |
| Scale | Basic: 5,000 concurrent WebSocket clients per match; design for 50,000 with horizontal `api` instances |
| Correctness | Scorecard equals official on 100% of test matches; state rebuild from events is deterministic |
| Durability | No accepted event is lost; Postgres is written before Redis publish |
| Security | HTTPS only; provider keys in a secret manager, never in the repo; rate limiting on public API |
| Privacy | Only email and preferences stored; no tracking beyond product analytics with consent |
| Accessibility | WCAG 2.1 AA; colour is never the only signal in the Field View (shape and labels too) |
| Cost | Basic runs on one small Postgres, one Redis, 2 API instances |

## 5. Project structure

One monorepo with four top-level parts: `backend/` (Python, hexagonal), `frontend/` (Next.js, feature-sliced), `ml/` (offline training, Advanced only) and `config/` (all tunable numbers). Folders marked `(A)` are created only when the Advanced phases start.

### 5.1 Repository tree

```text
cricket-live-insights/
├── README.md                       # setup, run, architecture summary
├── Makefile                        # make up | test | lint | migrate | replay
├── .env.example                    # every env var, no secrets
├── .github/workflows/
│   ├── ci.yml                      # lint, types, import rules, tests, build
│   └── deploy.yml
├── docs/
│   ├── prd-trd.md                  # combined PRD & TRD document
│   ├── adr/                        # architecture decision records, one per decision
│   │   ├── 0001-hexagonal-architecture.md
│   │   ├── 0002-event-log-as-source-of-truth.md
│   │   └── 0003-data-provider-choice.md
│   ├── api/openapi.yaml            # generated from FastAPI, committed
│   └── runbooks/                   # match-day operations, incident steps
├── config/
│   ├── pressure_v1.yaml            # weights, caps, bands, par rates by format
│   ├── zones.yaml                  # 16 zones: names, angle ranges, depth radius
│   ├── commentary_phrases.yaml     # phrase -> zone map for the parser
│   ├── phases.yaml                 # powerplay/middle/death overs per format
│   └── venues/                     # one YAML per venue: boundaries, orientation, lat/lon
├── backend/
│   ├── pyproject.toml
│   ├── .importlinter               # layer contracts (§7.1)
│   ├── alembic.ini
│   ├── alembic/versions/           # one migration per schema change
│   ├── src/cricinsights/
│   │   ├── domain/                 # PURE: no I/O, no frameworks
│   │   │   ├── models/             # match.py innings.py ball.py player.py venue.py
│   │   │   ├── values/             # overs.py score.py zone.py run_rate.py
│   │   │   ├── scoring/            # state_reducer.py scorecard.py partnerships.py charts.py
│   │   │   ├── pressure/           # pressure_index.py bands.py reasons.py
│   │   │   ├── fieldview/          # zones.py mirroring.py aggregates.py
│   │   │   ├── conditions/   (A)   # wind_relative.py dew_risk.py ball_age.py pitch_trend.py
│   │   │   ├── tendencies/   (A)   # situations.py captain_stats.py
│   │   │   ├── explain/      (A)   # factors.py scoring.py templates.py
│   │   │   └── errors.py
│   │   ├── application/
│   │   │   ├── ports/              # feed_port.py event_store_port.py state_repo_port.py
│   │   │   │                       # publisher_port.py weather_port.py model_port.py clock_port.py
│   │   │   ├── use_cases/          # ingest_ball_event.py apply_ball_event.py rebuild_innings.py
│   │   │   │                       # get_match.py get_scorecard.py get_fieldview.py get_pressure.py
│   │   │   │                       # (A) get_conditions.py explain_ball.py predict_next.py
│   │   │   └── dto/                # read models returned by use cases
│   │   ├── adapters/
│   │   │   ├── feeds/
│   │   │   │   ├── base.py         # shared mapping helpers
│   │   │   │   ├── <provider>/     # client.py mapper.py (one folder per provider)
│   │   │   │   └── replay/         # cricsheet_loader.py replay_feed.py
│   │   │   ├── parsing/            # commentary_parser.py
│   │   │   ├── persistence/        # db.py orm.py repositories/*.py
│   │   │   ├── messaging/          # redis_streams.py redis_pubsub.py
│   │   │   ├── weather/      (A)   # open_meteo.py
│   │   │   └── ml/           (A)   # mlflow_model_loader.py
│   │   ├── entrypoints/
│   │   │   ├── api/
│   │   │   │   ├── main.py         # FastAPI app factory
│   │   │   │   ├── routers/        # matches.py scorecard.py fieldview.py pressure.py charts.py players.py
│   │   │   │   ├── ws/             # gateway.py messages.py
│   │   │   │   └── schemas/        # API request/response models
│   │   │   ├── workers/            # ingestor.py analytics.py scheduler.py
│   │   │   └── cli/                # load_cricsheet.py replay_match.py seed_venues.py
│   │   ├── config.py               # pydantic-settings: env + config/*.yaml
│   │   └── bootstrap.py            # wires ports to adapters (the only place that does)
│   └── tests/
│       ├── unit/domain/            # pure rule tests + Hypothesis properties
│       ├── unit/application/       # use cases with fake ports
│       ├── contract/feeds/         # provider JSON fixtures -> expected BallEvent
│       ├── integration/            # Postgres + Redis via Testcontainers
│       ├── e2e/                    # replay a full match, compare scorecard to official
│       └── fixtures/               # cricsheet samples, provider samples, official scorecards
├── ml/                       (A)
│   ├── pyproject.toml
│   ├── notebooks/                  # exploration only; never imported
│   ├── src/cricml/
│   │   ├── features/               # build_matchup.py build_captain.py build_venue.py
│   │   ├── train/                  # next_bowler.py next_ball.py delivery_type.py shot_zone.py
│   │   ├── evaluate/               # metrics.py calibration.py backtest.py
│   │   └── registry.py             # MLflow helpers
│   └── tests/
├── frontend/
│   ├── package.json  next.config.ts  tailwind.config.ts  tsconfig.json
│   ├── src/
│   │   ├── app/                    # routes only, thin
│   │   │   ├── page.tsx            # Home: match list
│   │   │   └── matches/[id]/
│   │   │       ├── layout.tsx      # score header + tabs + WS subscription
│   │   │       ├── page.tsx        # Live tab
│   │   │       └── scorecard/ fieldview/ pressure/ charts/ info/ (A) insights/
│   │   ├── features/               # one folder per feature: components/ hooks/ utils/ index.ts
│   │   │   ├── match-list/  score-header/  ball-feed/  scorecard/  partnerships/
│   │   │   ├── fieldview/          # Ground.tsx BallLines.tsx ZoneLayer.tsx Filters.tsx
│   │   │   ├── pressure/           # Gauge.tsx Components.tsx PressureChart.tsx
│   │   │   ├── charts/  alerts/  player-card/  match-info/
│   │   │   └── (A) explainer/  captain/  predictions/  conditions/  innings-report/
│   │   ├── entities/               # TS types generated from openapi.yaml
│   │   ├── stores/                 # matchStore.ts (applies WS messages, seq check)
│   │   └── shared/
│   │       ├── api/                # rest.ts ws.ts (reconnect, resync)
│   │       ├── ui/                 # buttons, tabs, sheets, chips
│   │       └── lib/                # formatting (overs, rates), constants
│   └── tests/                      # unit (Vitest) and e2e (Playwright)
└── infra/
    ├── docker/                     # backend.Dockerfile frontend.Dockerfile
    ├── docker-compose.yml          # postgres redis api ingestor analytics scheduler web
    ├── monitoring/                 # prometheus.yml grafana dashboards
    └── deploy/                     # cloud manifests
```

### 5.2 What each key file does

| File | Responsibility | Must not |
| --- | --- | --- |
| `domain/scoring/state_reducer.py` | `apply(state, event) -> state`: the single function that turns a ball into a new match state | Read the DB, the clock or config files |
| `domain/pressure/pressure_index.py` | `compute(state, config) -> PressureReading` with D, B, R, W and total | Hold weights as constants (they come from `config`) |
| `domain/fieldview/zones.py` | Angle/depth or phrase → zone id; mirror for left-handers | Know about providers |
| `application/use_cases/ingest_ball_event.py` | Validate, de-duplicate, store, publish one event | Contain cricket rules (domain does) |
| `application/use_cases/apply_ball_event.py` | Load state, call reducer, compute pressure and zones, save, publish update | Talk to Redis or Postgres directly (ports only) |
| `adapters/feeds/<provider>/mapper.py` | Provider JSON → `BallEvent`; the only place provider fields are read | Leak provider types past the adapter |
| `adapters/feeds/replay/replay_feed.py` | Implements `FeedPort` from Cricsheet files with a speed factor | Be used in production config |
| `entrypoints/api/ws/gateway.py` | Subscriptions, fan-out, heartbeats | Compute anything (it forwards updates) |
| `bootstrap.py` | Build adapters and inject them into use cases per process | Be imported by domain or application |
| `frontend/src/stores/matchStore.ts` | Hold live match state; apply messages in `seq` order; trigger resync on gaps | Fetch directly (uses `shared/api`) |
| `frontend/src/features/fieldview/Ground.tsx` | Draw the ground, ring and pitch from `zones.yaml` geometry | Contain filter or data-fetch logic |

## 6. Delivery plan

The work runs in 12 phases: Phases 0–6 build and launch the Basic version, Phases 7–11 add the Advanced features one at a time. A phase starts only when the previous phase's exit gate is met. Durations assume 1–2 developers and are estimates.

| Phase | Name | Version | Estimate | Exit gate |
| --- | --- | --- | --- | --- |
| 0 | Foundations | Basic | 2 weeks | Repo, CI and architecture checks green; provider chosen |
| 1 | Data core | Basic | 3 weeks | Replayed matches produce scorecards equal to official |
| 2 | Live pipeline | Basic | 3 weeks | A replayed match streams to a test client end to end, p95 ≤ 1.5 s |
| 3 | Scorecard parity UI | Basic | 3 weeks | B1–B6, B11 usable on mobile with live updates |
| 4 | Live Field View | Basic | 2 weeks | B7 complete; ≥ 95% scoring shots placed (provider data) |
| 5 | Pressure Index | Basic | 2 weeks | B8 complete; values match hand-computed test cases |
| 6 | Hardening and Basic launch | Basic | 3 weeks | Load test passed; beta with real live matches |
| 7 | Conditions & Context (A0) | Advanced | 3 weeks | Conditions shown for top 40 venues |
| 8 | Decision Explainer (A1) | Advanced | 3 weeks | 50-ball manual review: ≥ 80% rated sensible |
| 9 | Captain Tendencies (A2) | Advanced | 3 weeks | Next-bowler top-1 ≥ 55% on latest season |
| 10 | Shot and next-ball prediction (A3) | Advanced | 4 weeks | Models beat baselines and are calibrated |
| 11 | Innings report (A4) and polish | Advanced | 2 weeks | Report ≤ 2 min after innings end |

Each mini task below is small enough for one pull request. Tick it when its done criterion is met.

### Phase 0 — Foundations

- [ ] P0.1 Create the monorepo with the exact tree in §5.1 (empty modules with `__init__.py` / `index.ts`).
- [ ] P0.2 Backend tooling: `pyproject.toml`, Ruff, mypy strict, pytest; `make lint test` passes on empty code.
- [ ] P0.3 Write `.importlinter` with the four layer contracts (§7.1); CI fails on a deliberate bad import.
- [ ] P0.4 Frontend scaffold: Next.js + TypeScript strict + Tailwind + ESLint boundaries rule; `npm run build` passes.
- [ ] P0.5 `docker-compose.yml` with Postgres and Redis; `make up` starts them.
- [ ] P0.6 GitHub Actions `ci.yml`: lint, types, import rules, tests, frontend build on every PR.
- [ ] P0.7 Write ADR 0001 (hexagonal) and ADR 0002 (event log as source of truth).
- [ ] P0.8 Evaluate 3 live data providers against §4.4 criteria (placement, line/length, price, latency, licence for display); record the choice in ADR 0003.
- [ ] P0.9 Download Cricsheet T20 data (IPL + T20I) into `tests/fixtures` samples and a local data folder.

### Phase 1 — Data core (domain + event log)

- [ ] P1.1 Domain value objects: `Overs`, `Score`, `RunRate` with unit tests (e.g. 14.3 overs = 87 balls).
- [ ] P1.2 Domain models: `Match`, `Innings`, `Player`, `Ball`, `Wicket`, `Placement`.
- [ ] P1.3 `BallEvent` Pydantic schema exactly as §4.5.
- [ ] P1.4 `state_reducer.apply(state, event)` for runs, extras (wide, no-ball, bye, leg-bye, penalty), strike rotation, end of over, wickets, retirements.
- [ ] P1.5 Hypothesis property tests: total = bat runs + extras; legal balls per over = 6; batter balls never count wides.
- [ ] P1.6 `scorecard.py`, `partnerships.py`, `charts.py` (Manhattan, worm, run-rate series) as pure functions of state.
- [ ] P1.7 Alembic migration for reference tables, `matches`, `match_players`, `ball_events`, `innings_state`.
- [ ] P1.8 Postgres repositories implementing `EventStorePort` and `StateRepoPort`.
- [ ] P1.9 Cricsheet loader CLI: imports a match file into `ball_events`.
- [ ] P1.10 `rebuild_innings` use case: state from the event log, deterministic.
- [ ] P1.11 E2E test: 20 Cricsheet matches → scorecards equal the official totals.

### Phase 2 — Live pipeline

- [ ] P2.1 `FeedPort` interface (start, stop, next events) and `PublisherPort`.
- [ ] P2.2 Replay feed adapter: plays a Cricsheet match as live with a speed factor (1×, 10×, 60×).
- [ ] P2.3 Provider adapter: `client.py` (auth, polling or push, retries, rate limits) + `mapper.py`; contract tests with saved provider JSON.
- [ ] P2.4 `ingest_ball_event` use case: validation, idempotency on `provider_event_id`, versioned corrections, `seq` assignment.
- [ ] P2.5 Redis Streams adapter: publish to `match:{id}:events`, consumer group for analytics.
- [ ] P2.6 `ingestor` worker main with graceful shutdown and health endpoint.
- [ ] P2.7 `apply_ball_event` use case + `analytics` worker: update state, save snapshot, publish to `match:{id}:updates`.
- [ ] P2.8 Correction handling: rebuild innings and publish a `correction` message.
- [ ] P2.9 FastAPI app factory, `/matches`, `/matches/{id}`, `/scorecard`, `/balls?since_seq`, `/charts` routes.
- [ ] P2.10 WebSocket gateway: subscribe, `snapshot`, `ball`, `correction`, `heartbeat`; message schemas in `ws/messages.py`.
- [ ] P2.11 `scheduler`: starts ingestion 30 min before start time, stops after result.
- [ ] P2.12 Latency metric (feed received → WS sent) in Prometheus; integration test replays a match and checks p95 ≤ 1.5 s.
- [ ] P2.13 Export `openapi.yaml`; generate TypeScript types into `frontend/src/entities`.

### Phase 3 — Scorecard parity UI

- [ ] P3.1 `shared/api/rest.ts` and `ws.ts` (reconnect with backoff, resubscribe, resync on `seq` gap).
- [ ] P3.2 `matchStore.ts`: apply `snapshot`, `ball`, `correction` in order; unit tests for gaps and duplicates.
- [ ] P3.3 Home page: live / upcoming / recent lists (B1).
- [ ] P3.4 Match layout: sticky score header (B2) and tab bar.
- [ ] P3.5 Live tab: ball-by-ball feed with over summaries and highlights (B3).
- [ ] P3.6 Scorecard tab: batting, bowling, extras, FoW, yet to bat (B4) + partnerships bars (B5).
- [ ] P3.7 Charts tab: Manhattan, worm, run-rate graph (B6).
- [ ] P3.8 Info tab: venue, toss, XIs, umpires (B11; weather added in Phase 7).
- [ ] P3.9 Light/dark themes, mobile layout from 360 px, loading and error states.
- [ ] P3.10 Playwright test: replayed match updates the header and feed without reload.

### Phase 4 — Live Field View (B7)

- [ ] P4.1 `config/zones.yaml`: 16 zones with angle ranges, inner/outer radius.
- [ ] P4.2 Domain `zones.py`: (x, y) or (angle, distance) → zone + depth; left-hand mirroring; unit tests for every zone edge.
- [ ] P4.3 Map provider placement fields into `Placement` in the mapper; contract tests.
- [ ] P4.4 Commentary parser + `commentary_phrases.yaml`; accuracy test ≥ 85% on provider-placed boundaries.
- [ ] P4.5 `zone_stats` table + aggregation in analytics worker per batter, bowler, innings.
- [ ] P4.6 `/fieldview` endpoint with filters (batter, bowler, innings, phase, outcome).
- [ ] P4.7 `Ground.tsx`: oval, 30-yard circle, pitch, zone outlines, labels.
- [ ] P4.8 `BallLines.tsx`: one line per ball coloured by outcome, approximate style for parsed placements, animate new balls.
- [ ] P4.9 `ZoneLayer.tsx`: shaded zones with runs and %, tap a zone to list its balls.
- [ ] P4.10 `Filters.tsx` + link from feed: tapping a ball highlights it on the ground.
- [ ] P4.11 Accessibility: outcomes also shown by line style and a list view.

### Phase 5 — Pressure Index (B8)

- [ ] P5.1 `config/pressure_v1.yaml` with weights, caps, bands, par rates.
- [ ] P5.2 Domain `pressure_index.py`: D, B, R, W and total; 15 hand-computed test cases.
- [ ] P5.3 `reasons.py`: one-line reason when the band changes, from the top 2 components.
- [ ] P5.4 `pressure_points` table; analytics worker writes one row per legal ball with `config_version`.
- [ ] P5.5 `/pressure` endpoint and `pressure` WS message.
- [ ] P5.6 `Gauge.tsx` + `Components.tsx` (four bars) + band label.
- [ ] P5.7 `PressureChart.tsx`: innings line with wickets marked.
- [ ] P5.8 Backfill pressure for historical matches; check the distribution of bands is sensible (not stuck in one band).

### Phase 6 — Hardening and Basic launch

- [ ] P6.1 Alerts (B9): follow a match, alert preferences, web push; no duplicate alerts per event.
- [ ] P6.2 Player card (B10) bottom sheet.
- [ ] P6.3 Load test: 5,000 WS clients on one replayed match; p95 latency and error rate within §4.10.
- [ ] P6.4 Grafana dashboard: events per minute, lag per match, WS clients, errors; Sentry on all processes.
- [ ] P6.5 Runbook: what to do when the feed stops, lags or sends bad data.
- [ ] P6.6 Security pass: secrets in manager, rate limits, CORS, dependency scan.
- [ ] P6.7 Deploy to cloud; closed beta on 5 live matches; fix list; public launch.

### Phase 7 — Conditions & Context (A0)

- [ ] P7.1 Venue YAML for the top 40 venues: boundaries by 8 directions, orientation, lat/lon; `seed_venues` CLI.
- [ ] P7.2 `WeatherPort` + Open-Meteo adapter; `weather_obs` table; 15-minute polling in scheduler.
- [ ] P7.3 Domain `wind_relative.py`: wind direction → "helping hits to long-on" using ground orientation.
- [ ] P7.4 Domain `dew_risk.py`: rule model (night match, temp − dew point gap, humidity) → Low/Medium/High + onset over.
- [ ] P7.5 Domain `ball_age.py` and `pitch_trend.py`: overs since new ball; in-match economy by bowler type and innings.
- [ ] P7.6 Venue history job: average scores, pace vs spin wickets and economy by phase; par run rate replaces the format default in pressure config v2.
- [ ] P7.7 `/conditions` endpoint; Info tab shows boundaries diagram, wind arrow, dew risk.

### Phase 8 — Decision Explainer (A1)

- [ ] P8.1 `ml/` package scaffold and MLflow (local) for feature tables.
- [ ] P8.2 Feature tables: batter vs bowler type, vs bowler, by phase, by zone, by length (when available).
- [ ] P8.3 Domain `factors.py`: factor definitions (history, boundary size, wind, dew, pitch trend, ball age) with evidence score and n.
- [ ] P8.4 Domain `scoring.py`: rank factors, apply the n ≥ 30 rule, return top 2–3 or none.
- [ ] P8.5 Domain `templates.py`: sentence templates per factor; "likely because" wording.
- [ ] P8.6 `explain_ball` use case + `/explain?seq=` endpoint; end-of-over explanation in analytics worker.
- [ ] P8.7 Frontend `explainer/` feature: factor cards on ball tap and end-of-over card.
- [ ] P8.8 Manual review of 50 balls by 2 cricket-literate reviewers; fix templates until ≥ 80% rated sensible.

### Phase 9 — Captain Tendencies (A2)

- [ ] P9.1 Derive `captain_decisions` from history: bowling change events with context (over, phase, last-over runs, wicket, new batter, overs left per bowler).
- [ ] P9.2 Domain `situations.py` (situation buckets) + `captain_stats.py` (rates with n ≥ 10 rule).
- [ ] P9.3 Next-bowler model in `ml/train/next_bowler.py`; time-based split; top-1/top-3 report.
- [ ] P9.4 Register model; `ModelPort` adapter loads it; inference before each over; log to `predictions`.
- [ ] P9.5 `/captains/{id}/tendencies` and `prediction` WS message.
- [ ] P9.6 Frontend `captain/` feature: tendency cards, next-bowler top 3, death-over plan, surprise flag.
- [ ] P9.7 Field-move tendencies only if the provider gives field data (else parsed "field change" commentary, marked approximate).

### Phase 10 — Shot and next-ball prediction (A3)

- [ ] P10.1 Baselines: outcome frequency by phase and by bowler; these are the bars to beat.
- [ ] P10.2 Next-ball outcome model (T1); calibration; backtest on the latest season.
- [ ] P10.3 Shot-zone model from placement history (batter, bowler type, phase).
- [ ] P10.4 Delivery-type model (T2) only if the feed has line/length.
- [ ] P10.5 Gap map (T3) only if the feed has fielder positions: batter's strong zones vs unprotected zones.
- [ ] P10.6 Online inference before each ball; `prediction` messages; `predictions.actual` filled after the ball.
- [ ] P10.7 Frontend `predictions/` feature: next ball card, called-it result, accuracy tracker.
- [ ] P10.8 Daily monitoring job: log loss, Brier, calibration; alert if below baseline.

### Phase 11 — Innings report (A4) and polish

- [ ] P11.1 `innings-report` use case assembling pressure curve, top 5 explained decisions, captain plan vs tendencies, prediction accuracy.
- [ ] P11.2 Report page and share-as-image.
- [ ] P11.3 Performance pass on Advanced inference (≤ 100 ms per ball).
- [ ] P11.4 Update docs, ADRs and runbooks for Advanced features.

## 7. Architecture rules, testing and risks

The architecture must be followed strictly: every rule below is checked in CI or in code review, and a pull request that breaks one is not merged. Changing a rule needs a new ADR in `docs/adr/` first.

### 7.1 Mandatory architecture rules

**Backend**

1. Dependencies point inward only: `entrypoints → adapters → application → domain`. Enforced by `import-linter` contracts in CI.
2. `domain/` is pure Python: no imports of FastAPI, SQLAlchemy, Redis, httpx, pandas, or any I/O; no reading the clock (time is passed in).
3. `application/` talks to the outside world only through interfaces in `application/ports/`.
4. Only `bootstrap.py` creates adapters and injects them. No module creates its own DB session or Redis client.
5. Provider-specific fields exist only inside `adapters/feeds/<provider>/`. Everything else uses `BallEvent`.
6. `ball_events` is append-only. Corrections are new versions; no `UPDATE` or `DELETE` on it.
7. Postgres write happens before the Redis publish for every event.
8. Every derived value (state, pressure, zones) can be rebuilt from `ball_events` + `config/`; rebuild output must equal live output.
9. Every tunable number (weights, thresholds, overs per phase, zone angles, minimum sample sizes) lives in `config/*.yaml` with a version; no magic numbers in code.
10. Each use case is one file with one public class or function, named after the action.
11. Every new model or model version is registered in MLflow and logged with its predictions; no model file is loaded from an ad-hoc path.

**Frontend**

12. Import direction: `app → features → entities / stores / shared`. A feature never imports another feature; shared code moves to `shared/`. Enforced with ESLint `boundaries`.
13. Route files in `app/` only compose features; no data logic.
14. Only `shared/api/` performs network calls; only `stores/` holds live state.
15. API types come from the generated `entities/` types, never hand-written copies.

**Process**

16. One mini task = one pull request, with tests, passing CI and one review.
17. A new feature must state which phase and task ID it belongs to; no work outside the current phase without a plan update.
18. Conventional commits (`feat:`, `fix:`, `refactor:`), and every PR title starts with its task ID (e.g. `P4.2 feat: zone mapping`).

Import-linter contracts:

```ini
[importlinter]
root_package = cricinsights

[importlinter:contract:layers]
name = Hexagonal layers
type = layers
layers =
    cricinsights.entrypoints
    cricinsights.adapters
    cricinsights.application
    cricinsights.domain

[importlinter:contract:pure-domain]
name = Domain is pure
type = forbidden
source_modules = cricinsights.domain
forbidden_modules =
    fastapi
    sqlalchemy
    redis
    httpx
    pandas
```

### 7.2 Testing strategy

| Level | What | Tool | Required coverage |
| --- | --- | --- | --- |
| Unit — domain | Scoring, pressure, zones, factors, dew, wind | pytest + Hypothesis | ≥ 95% lines of `domain/` |
| Unit — application | Use cases with in-memory fake ports | pytest | Every use case, happy path + failures |
| Contract | Provider JSON fixtures → expected `BallEvent` | pytest | Every provider message type, incl. corrections |
| Integration | Repositories, Redis streams, API routes | Testcontainers | Every port implementation |
| End to end (backend) | Replay 20 matches, compare to official scorecards | pytest | 100% match |
| Frontend unit | Store logic, formatters, zone geometry | Vitest | Store and utils ≥ 90% |
| Frontend e2e | Replay match drives the UI live | Playwright | Home → match → every tab |
| Load | WebSocket fan-out | k6 or Locust | 5,000 clients, p95 ≤ 1.5 s |
| ML | Backtests, calibration, baseline comparison | `ml/evaluate` | Every model before `production` tag |

### 7.3 Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Provider has no shot placement | Field View (B7) weak | Choose provider on this criterion (P0.8); commentary parser fallback marked approximate |
| No line/length or fielder data | A3 T2/T3 unavailable | Tiered design: ship T1, enable T2/T3 when data exists |
| Feed licence forbids some displays or storage | Legal | Read licence in P0.8; store only what the licence allows |
| Feed delays or outages on match day | Stale app | Lag alert, runbook, "data delayed" banner from heartbeat |
| Provider corrections reorder balls | Wrong state | Event versions + deterministic rebuild + `correction` message |
| Small samples give misleading insights | Lost trust | n thresholds (30 balls, 10 situations), n always visible |
| Explanations read as fact about intent | Lost trust | "Likely because" wording; manual review gate in P8.8 |
| Model drift between seasons | Bad predictions | Daily monitoring vs baseline; retrain weekly |

### 7.4 Glossary

| Term | Meaning |
| --- | --- |
| CRR / RRR | Current run rate / required run rate (runs per 6 legal balls) |
| Legal ball | A delivery that is not a wide or no-ball |
| Phase | Powerplay, middle or death overs, defined per format in `phases.yaml` |
| Wagon wheel / Field View | Diagram of where each shot went |
| Zone | One of 16 field sectors × inner/outer depth |
| Par run rate | Expected scoring rate at the venue for the format |
| Dew | Moisture on the grass in night games, making the ball wet and hard to grip |
| Port / adapter | Interface the application needs / its concrete implementation |
| ADR | Architecture decision record |
| Calibration | Predicted probabilities match observed frequencies |
