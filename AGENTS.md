# Workspace Agent Instructions

This repository enforces strict MVP-first, micro-task-gated, hexagonal/feature-sliced development rules defined in `rules.md`.

@[Project Rules](./rules.md)

## Mandatory Session Startup Protocol

1. Read `rules.md` and `docs/phases.md` before making any plan or edit.
2. Locate the **first unchecked `[ ]` micro-task** in `docs/phases.md` and work **only** on that micro-task.
3. **Never proceed** to the next micro-task until the current micro-task's Done Gate passes completely and its checkbox is marked `[x]` in `docs/phases.md`.
4. **Never add** deployment infrastructure, observability stacks, or Advanced (`A0`–`A4`) features while any MVP phase (`Phase 0`–`Phase 6`) remains incomplete. Exception: Advanced features on the single-match prototype track, per ADR 0011.
