# Cricket Live Insights — Mandatory Project Rules

These rules govern **all** development in this repository. Every AI agent and developer **must** read and follow this file before writing code, running commands, or advancing tasks.

---

## 1. Source of Truth Documents

- Product & Technical requirements: [docs/prd-trd.md](./docs/prd-trd.md)
- System architecture: [docs/architecture.md](./docs/architecture.md)
- Execution plan & active checklist: [docs/phases.md](./docs/phases.md)

---

## 2. MVP-First & Simplicity Rules (Critical)

1. **Basic Version MVP Only (`B1`–`B11`):** Build only the Basic version features (`B1`–`B11`) first. Do **not** build any Advanced features (`A0`–`A4`), `ml/` package, weather clients, decision explainer, captain tendencies, or prediction models until Phase 6 MVP sign-off is complete. **Exception ([ADR 0011](./docs/adr/0011-advanced-features-on-the-prototype.md)):** Advanced features may be built on the single-match, in-memory prototype track (`docs/phases.md`, "Prototype Track — Advanced"); the `ml/` package with trained models stays locked.
2. **No Deployment or Complex Ops During MVP:** Do **not** create or configure cloud deployment pipelines (`deploy.yml`, `infra/deploy/`), Kubernetes/Terraform manifests, Prometheus/Grafana/Sentry stacks, or large-scale load-test harnesses during MVP. Keep everything simple and local-first (`docker-compose.yml` for Postgres + Redis, local Python API/workers, local Next.js).
3. **Avoid Over-Engineering:** Prefer the simplest solution that satisfies the current micro-task and architectural boundaries. Use the Cricsheet Replay Simulator behind `FeedPort` for local development and testing.

---

## 3. Strict Phase & Micro-Task Gating Rules

4. **One Micro-Task at a Time:** Work strictly in the order listed in [docs/phases.md](./docs/phases.md) (`Phase 0` → `Phase 1` → … → `Phase 6`, and `P0.1` → `P0.2` → …).
5. **Do Not Proceed Until Micro-Task Is Properly Complete:** You MUST **not** start the next micro-task until:
   - The current micro-task's full scope is implemented cleanly.
   - Its exact **Done Gate** checks/tests have been executed after the final edit and pass 100% (zero skipped or relaxed assertions).
   - All applicable quality gates (`ruff`, `mypy --strict`, `lint-imports`, `tsc --noEmit`, `eslint`) pass.
   - The micro-task's checkbox in [docs/phases.md](./docs/phases.md) is updated from `[ ]` to `[x]`.
6. **Phase Exit Gate:** Do **not** start Phase `N+1` until **every** micro-task in Phase `N` is `[x]` and the Phase Exit Gate passes.
7. **No Unplanned Scope:** Do not implement code for future phases or unlisted tasks without updating the plan first. Always identify the active Task ID (e.g., `P1.4`) before starting work.

---

## 4. Mandatory Backend Architecture Rules (Hexagonal)

8. **Inward Dependencies Only:** `entrypoints → adapters → application → domain`. Enforced by `backend/.importlinter`.
9. **Pure Domain (`domain/`):** Python stdlib **only**. Never import `fastapi`, `sqlalchemy`, `redis`, `httpx`, `pandas`, or perform I/O or read the system clock (`datetime.now()` is forbidden in `domain/`; pass timestamps in).
10. **Ports Only in `application/`:** `application/` interacts with external systems strictly through port interfaces in `application/ports/`.
11. **Single Composition Root:** Only `bootstrap.py` constructs concrete adapters and injects them into use cases. No other module creates its own DB session or Redis client.
12. **Canonical `BallEvent` Boundary:** Feed/provider-specific fields exist **only** inside `adapters/feeds/<provider>/`. Everything else operates exclusively on canonical `BallEvent`.
13. **Append-Only Event Log:** `ball_events` is immutable. Never `UPDATE` or `DELETE` rows; provider/replay amendments append a new row with `version + 1`.
14. **Write Before Publish:** Every event MUST be persisted to PostgreSQL before being published to Redis Streams.
15. **Deterministic Rebuild:** Every derived table (`innings_state`, `zone_stats`, `pressure_points`) must be rebuildable from `ball_events` + `config/*.yaml`, producing output identical to live processing.
16. **Config Over Code (No Magic Numbers):** All tunable numbers (Pressure weights, caps, bands, par rates, phase over ranges, 16-zone geometry, commentary phrases) live in versioned `config/*.yaml` files—never hardcoded in Python or TypeScript.
17. **One Use Case Per File:** Each file in `application/use_cases/` implements one action with one public class or function named after that action.

---

## 5. Mandatory Frontend Architecture Rules (Feature-Sliced)

18. **Strict Import Direction:** `app → features → entities / stores / shared`. A feature in `features/` MUST **never** import another feature; shared helpers move to `shared/`. Enforced by ESLint `boundaries`.
19. **Thin Routes:** Files in `app/` only compose features and layouts; zero data fetching or business logic in route files.
20. **Centralized Network & State:** Only `shared/api/` makes HTTP/WebSocket calls; only `stores/` holds live match state (`seq`-ordered with REST resync on `seq` gaps).
21. **Generated API Types:** TypeScript API types live in `frontend/src/entities/` generated from `docs/api/openapi.yaml`—never write duplicate manual copies.
22. **Accessibility & Mobile-First:** UI must work from `360 px` width up. In Field View, never rely on colour alone—pair outcomes with distinct line styles and an accessible list view.

---

## 6. Quality, Testing & Change Control

23. **Required Test Coverage:**
    - `domain/` unit + Hypothesis property tests: `≥ 95%` line coverage.
    - `application/` unit tests with fake ports: every use case (happy + failure paths).
    - Frontend `stores/` & `shared/lib/` Vitest coverage: `≥ 90%`.
24. **All Planning Lives in `docs/`:** Whenever planning any feature, phase update, technical design, or architectural decision, always place and maintain all planning documents inside `docs/` (e.g., `docs/prd-trd.md`, `docs/architecture.md`, `docs/phases.md`, `docs/adr/`, or `docs/plans/`). Never scatter planning files in the repository root or outside `docs/` (only `rules.md`, `AGENTS.md`, and `README.md` live at root).
25. **Change Control:** Changing any rule in Sections 4 or 5 requires writing an Architecture Decision Record (ADR) in `docs/adr/` first.
26. **Task-Prefixed Commits:** Use conventional commit messages prefixed with the active Task ID (e.g., `P1.4 feat: implement state_reducer apply logic`).
