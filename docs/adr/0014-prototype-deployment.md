# ADR 0014 — Deploy the prototype (Render + Vercel)

- **Status:** Accepted (owner decision, 2026-12-06)
- **Supersedes in part:** `rules.md` rule 2 ("No deployment during MVP") and the local-only data note in ADR 0009, for this prototype only.

## Context

The owner declared the MVP done and asked for the easiest public deployment as a prototype showcase, keeping all data. The UI shows no data-source names.

## Decision

- **Backend:** FastAPI on Render (free web service, `render.yaml`), one instance, in memory, as locally. Built with `pip install -e ./backend` so the app reads `config/`, `ml/data` and `backend/data` from the repo.
- **Frontend:** Next.js on Vercel (root directory `frontend`) with `NEXT_PUBLIC_API_URL` pointing at the Render service. WebSockets follow the API address (`https` becomes `wss`).
- **CORS:** `CRICINSIGHTS_CORS_ORIGINS` on Render lists the Vercel address.
- **No** Docker, CI/CD pipelines, observability stacks or databases are added.

## Consequences

- **Known risk, accepted by the owner:** third-party text in the data is visible to anyone with the link.
- **Raw API:** responses still carry the data files' source fields; the UI does not show them.
- **One shared replay:** all visitors see and control the same replay.
- **Free-tier sleep:** the backend sleeps when idle, so the first visit after a quiet spell takes about 30–60 s, and a restart resets the replay.
