# Cricket Live Insights — System Architecture

> Derived from [prd-trd.md](./prd-trd.md).
> Governed by [rules.md](../rules.md) and delivered strictly through [phases.md](./phases.md).

---

## 1. Scope Policy: Simple MVP First

This architecture defines the **Basic Version MVP (`B1`–`B11`)** running locally. All deployment pipelines, cloud manifests, observability stacks, load-testing suites, and Advanced ML features (`A0`–`A4`) from the PRD/TRD are **explicitly deferred** until every MVP phase is complete and verified.

| Dimension | Included in MVP | Deferred (Post-MVP) |
| --- | --- | --- |
| **Product Features** | `B1`–`B11` (Match list, Live header, Ball feed, Scorecard, Partnerships, Charts, Live Field View, Pressure Index, In-app Alerts, Player Card, Match Info) | `A0`–`A4` (Conditions/Weather, Decision Explainer, Captain Tendencies, Shot/Next-Ball ML Predictions, Innings Report) |
| **Data Feeds** | Cricsheet Replay Simulator (primary local feed) + `FeedPort` abstraction for a live provider adapter | Live Open-Meteo weather polling, venue boundary/orientation tables for A0, nightly ML feature builds |
| **Runtime & Infra** | Local Docker Compose (`postgres` + `redis`) + local Python workers (`ingestor`, `analytics`, `api`) + local Next.js (`web`) | Cloud deployment (`infra/deploy/`), `deploy.yml`, Prometheus, Grafana, Sentry, k6 5k-client load testing |
| **Code Directories** | `backend/`, `frontend/`, `config/`, `docs/` | `ml/`, `domain/conditions/`, `domain/tendencies/`, `domain/explain/`, `adapters/weather/`, `adapters/ml/` |

---

## 2. Core Architectural Principles

1. **Event-Driven Modular Monolith:** One Python codebase (`backend/src/cricinsights/`) split by clean hexagonal boundaries and executed as focused local processes (`ingestor`, `analytics`, `api`, `cli`), paired with one Next.js frontend (`frontend/`).
2. **Append-Only Event Log as Source of Truth:** Every delivery is stored once in PostgreSQL (`ball_events`) as an immutable `BallEvent`. Match state, scorecards, partnerships, charts, Field View zone stats, and Pressure Index points are **100% deterministically derived** from `ball_events` + `config/*.yaml`.
3. **Write-Before-Publish Durability:** An event MUST be committed to PostgreSQL before it is published to Redis Streams.
4. **Pure Domain Isolation:** All cricket rules (scoring, strike rotation, overs, run rates, field zone mapping, Pressure Index math) live in `domain/` with zero external I/O or framework imports.
5. **Config-Driven Parameters:** All tunable numbers (Pressure weights, caps, bands, format par rates, 16-zone geometry, phase over ranges, commentary phrase maps) live in versioned `config/*.yaml` files—never hardcoded.

---

## 3. Runtime Topology & Event Flow

### 3.1 Ball Lifecycle Diagram

```mermaid
flowchart LR
    Feed["Feed Source (Cricsheet Replay / Live Provider)"] --> Ingestor["ingestor worker"]
    Ingestor -->|"1. Map to BallEvent + assign seq + dedupe"| PG_Events[("PostgreSQL: ball_events")]
    PG_Events -->|"2. Write committed, then publish"| Redis_Stream["Redis Stream: match:{id}:events"]
    Redis_Stream -->|"3. Consumer group read"| Analytics["analytics worker"]
    Analytics -->|"4. Pure domain reducer + FieldView + Pressure"| PG_State[("PostgreSQL: innings_state, zone_stats, pressure_points")]
    PG_State -->|"5. Publish derived delta"| Redis_PubSub["Redis Pub/Sub: match:{id}:updates"]
    Redis_PubSub -->|"6. Subscribe & fan-out"| API["FastAPI REST + WS Gateway"]
    API -->|"7. WS push / REST resync"| Web["Next.js Client (matchStore)"]
```

### 3.2 Step-by-Step Event Flow

1. **Ingest:** `ingestor` reads a raw delivery from a `FeedPort` implementation (Cricsheet replay simulator in MVP; provider adapter optional via same port).
2. **Canonicalize & Deduplicate:** The feed adapter converts raw data to canonical `BallEvent`. `IngestBallEvent` checks `(provider, provider_event_id, version)` for idempotency and assigns the strictly monotonic `seq` per match.
3. **Persist First:** `EventStorePort` appends the `BallEvent` to `ball_events` in PostgreSQL.
4. **Stream Publish:** `PublisherPort` publishes the event to Redis Stream `match:{id}:events`.
5. **Derive State:** `analytics` consumes from `match:{id}:events`, loads current `InningsState` via `StateRepoPort`, runs pure `domain` functions:
   - `state_reducer.apply(state, event)`
   - `zones.resolve_placement(...)` / `commentary_parser` fallback (`source = "parsed"`)
   - `pressure_index.compute(state, pressure_config)` (on legal balls)
6. **Persist Snapshots & Broadcast:** `analytics` saves updated `innings_state`, `zone_stats`, and `pressure_points` to PostgreSQL, then publishes the derived update message to Redis Pub/Sub `match:{id}:updates`.
7. **Deliver to UI:** The FastAPI WebSocket gateway (`/ws/matches/{id}`) pushes `ball` and `pressure` messages to subscribed clients.
8. **Resync & Gap Recovery:** If the client receives a message whose `seq != last_seq + 1`, `matchStore` pauses applying live deltas and calls `GET /api/v1/matches/{id}/balls?since_seq={last_seq}` to replay missed events cleanly.

### 3.3 Provider / Replay Corrections

When an earlier delivery is amended:
1. A new `BallEvent` row is appended with the same `(provider, provider_event_id)` and `version + 1` (never `UPDATE` or `DELETE`).
2. `analytics` detects `version > 1` and invokes `RebuildInnings` from the full `ball_events` log for that innings.
3. `analytics` replaces snapshot tables (`innings_state`, `zone_stats`, `pressure_points`) and emits a `correction` WebSocket message containing the authoritative full innings state.

---

## 4. Backend Architecture (Hexagonal)

Root package: `backend/src/cricinsights/`

```text
entrypoints  ──▶  adapters  ──▶  application  ──▶  domain
```

### 4.1 Layer Responsibilities & Import Rules

| Layer | Directory | Allowed Dependencies | Forbidden Dependencies |
| --- | --- | --- | --- |
| **Domain** | `domain/` | Python stdlib only | `fastapi`, `sqlalchemy`, `redis`, `httpx`, `pydantic` (except via `application` DTOs if kept pure dataclasses), I/O, `datetime.now()` |
| **Application** | `application/` | `domain/`, `pydantic` (for `BallEvent` / DTOs) | `adapters/`, `entrypoints/`, SQLAlchemy, Redis, FastAPI |
| **Adapters** | `adapters/` | `application/`, `domain/`, DB/Redis/HTTP libs | `entrypoints/` |
| **Entrypoints** | `entrypoints/` | `application/`, `adapters/`, `domain/`, FastAPI, CLI | — |

- **`bootstrap.py`** is the **single composition root** that instantiates adapters and injects them into application use cases.
- **`config.py`** loads environment settings (`pydantic-settings`) and versioned YAML files from `config/`.
- **Enforcement:** `backend/.importlinter` enforces both layer direction and forbidden-module contracts on every test/lint run.

### 4.2 Module Map (MVP)

- `domain/`
  - `models/`: `match.py`, `innings.py`, `ball.py`, `player.py`, `venue.py`
  - `values/`: `overs.py`, `score.py`, `zone.py`, `run_rate.py`
  - `scoring/`: `state_reducer.py`, `scorecard.py`, `partnerships.py`, `charts.py`
  - `fieldview/`: `zones.py`, `mirroring.py`, `aggregates.py`
  - `pressure/`: `pressure_index.py`, `bands.py`, `reasons.py`
  - `errors.py`
- `application/`
  - `ports/`: `feed_port.py`, `event_store_port.py`, `state_repo_port.py`, `publisher_port.py`, `clock_port.py`
  - `use_cases/` *(one file = one action)*: `ingest_ball_event.py`, `apply_ball_event.py`, `rebuild_innings.py`, `get_match.py`, `get_matches.py`, `get_scorecard.py`, `get_balls.py`, `get_charts.py`, `get_fieldview.py`, `get_pressure.py`, `get_player.py`
  - `dto/`: typed response models for API/read views
- `adapters/`
  - `feeds/base.py`, `feeds/replay/` (`cricsheet_loader.py`, `replay_feed.py`)
  - `parsing/commentary_parser.py`
  - `persistence/`: `db.py`, `orm.py`, `repositories/`
  - `messaging/`: `redis_streams.py`, `redis_pubsub.py`
- `entrypoints/`
  - `api/`: `main.py`, `routers/`, `ws/gateway.py`, `ws/messages.py`, `schemas/`
  - `workers/`: `ingestor.py`, `analytics.py`
  - `cli/`: `load_cricsheet.py`, `replay_match.py`

---

## 5. Frontend Architecture (Feature-Sliced)

Root: `frontend/src/`

```text
app/  ──▶  features/  ──▶  entities/ | stores/ | shared/
```

### 5.1 Layer Rules

- **`app/`**: Next.js App Router pages and layouts only. Thin composition; zero business or fetch logic.
  - `/` (`page.tsx`): Match list (`B1`)
  - `/matches/[id]/layout.tsx`: Sticky Live Score Header (`B2`), Tab Bar, WebSocket subscription
  - `/matches/[id]/page.tsx`: Live Ball Feed (`B3`)
  - `/matches/[id]/scorecard/`: Full Scorecard (`B4`) + Partnerships (`B5`)
  - `/matches/[id]/fieldview/`: Live Field View (`B7`)
  - `/matches/[id]/pressure/`: Pressure Index (`B8`)
  - `/matches/[id]/charts/`: Manhattan, Worm, Run-Rate (`B6`)
  - `/matches/[id]/info/`: Match Info (`B11`)
- **`features/`**: Self-contained vertical UI modules (`match-list`, `score-header`, `ball-feed`, `scorecard`, `partnerships`, `fieldview`, `pressure`, `charts`, `alerts`, `player-card`, `match-info`). **A feature never imports another feature.** Cross-feature utilities live in `shared/`.
- **`entities/`**: TypeScript types generated directly from `docs/api/openapi.yaml` (never hand-written duplicates).
- **`stores/`**: `matchStore.ts` (Zustand) manages live match state, sequence-ordered updates (`seq`), gap detection, and in-app alert triggers (`B9`).
- **`shared/`**:
  - `api/rest.ts` (TanStack Query / fetch wrapper) & `api/ws.ts` (WebSocket client with exponential backoff & resync)
  - `ui/` (reusable primitives: tabs, chips, bottom sheets)
  - `lib/` (overs/rate formatters, color/line-style accessibility constants)

### 5.2 Key Visual Components (MVP Differentiators)

- **Live Field View (`B7`):** SVG top-down oval (`Ground.tsx`) with 30-yard circle, pitch, 16 angular zones × 2 depths (`inner`, `outer`), auto-mirrored for left-handed batters. `BallLines.tsx` renders color + accessible line style per outcome and dashed/approximate markers for `source = "parsed"`. `ZoneLayer.tsx` renders run density shading and click-to-inspect ball lists.
- **Pressure Index (`B8`):** `Gauge.tsx` displays `0–100` score + band (`Low`, `Building`, `High`, `Extreme`) + one-line band-change reason. `Components.tsx` shows normalized `D`, `B`, `R`, `W` bars. `PressureChart.tsx` plots per-legal-ball PI across the innings with wicket markers.

---

## 6. Configuration Files (`config/`)

All domain constants live in YAML files loaded at startup and passed into pure domain functions:

| File | Contents |
| --- | --- |
| `config/phases.yaml` | Format phase boundaries (e.g., T20 Powerplay `1–6`, Middle `7–15`, Death `16–20`) |
| `config/zones.yaml` | 16 named cricket field zones, angle ranges (`0°–360°`), inner/outer radius thresholds, left-hand mirror pairs |
| `config/commentary_phrases.yaml` | Phrase-to-zone and depth mapping rules for fallback placement parsing |
| `config/pressure_v1.yaml` | Weights (`D=0.25, B=0.25, R=0.35, W=0.15`), caps (`dots=6, drought=18, rrr_gap=6, par_gap=4, wickets_window=30, wickets_cap=3`), bands (`0–30, 31–55, 56–75, 76–100`), format par rates (`T20: 8.0`) |

---

## 7. Data & API Contracts Summary

### 7.1 PostgreSQL Tables (MVP)

- Reference: `teams`, `players`, `venues`, `series`
- Match setup: `matches`, `match_players`
- Immutable log: `ball_events` (`UNIQUE(provider, provider_event_id, version)`, `INDEX(match_id, seq)`)
- Derived snapshots: `innings_state`, `zone_stats`, `pressure_points`
- Local user preferences: `follows`, `alert_prefs`

### 7.2 Redis Channels

- Stream: `match:{id}:events` (durable ordered `BallEvent` queue consumed by `analytics`)
- Pub/Sub: `match:{id}:updates` (low-latency fan-out to `api` WebSocket gateway)

### 7.3 REST & WebSocket Endpoints (MVP)

- REST (`/api/v1`):
  - `GET /matches?status=live|upcoming|recent`
  - `GET /matches/{id}`
  - `GET /matches/{id}/scorecard`
  - `GET /matches/{id}/balls?innings=&since_seq=`
  - `GET /matches/{id}/fieldview?innings=&batter=&bowler=&phase=&outcome=`
  - `GET /matches/{id}/pressure?innings=`
  - `GET /matches/{id}/charts`
  - `GET /players/{id}`
- WebSocket (`/ws/matches/{id}`):
  - Messages: `snapshot`, `ball`, `pressure`, `correction`, `heartbeat`

---

## 8. Quality Gates & Architectural Verification

Every micro-task is verified against the following local checks before advancing:

- **Backend:** `ruff check`, `mypy --strict`, `lint-imports` (`import-linter`), `pytest` (unit + Hypothesis property + integration + 20-match scorecard E2E).
- **Frontend:** `tsc --noEmit` (strict), `eslint` (including `boundaries` plugin), `vitest`, `playwright` (live replay E2E), `npm run build`.
- **Reproducibility Check:** Running `rebuild_innings` from `ball_events` must produce output identical to live-streamed `innings_state`, `zone_stats`, and `pressure_points`.
