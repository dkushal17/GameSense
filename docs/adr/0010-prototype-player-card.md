# ADR 0010: Prototype Player Card from Local Match Files

- **Status:** Accepted
- **Date:** 2026-12-05
- **Amends:** [ADR 0004](./0004-prototype-in-memory-single-match.md) (B10 was out of scope); `P6.3` for the prototype track

## Context

B10 asks for a player card: photo placeholder, role, batting and bowling style, this-match figures and career figures in the format. The prototype has no database and no player registry. Cricsheet gives names and a stable person key, but no role, bowling style, photo or career totals. The repository does hold 20 Cricsheet IPL 2026 matches (the replayed final and 19 earlier games).

## Decision

- **This match:** batting and bowling figures come from the replay's own timeline, so the card shows the match only up to the ball being replayed (no spoilers).
- **Before this match, not "career":** totals are aggregated from the match files in `backend/tests/fixtures/cricsheet/` (`CRICINSIGHTS_HISTORY_DIR`) of the same competition and season that were played before the replayed match. The card says how many matches that is ("IPL 2026 before this match, 4 matches in our data"); it never calls them career figures. Milestone thresholds come from `config/player_card.yaml`.
- **Unknown facts stay unknown:** batting hand comes from the commentary file (ADR 0009); role and bowling style are shown as "Not in data"; the photo is an initials placeholder.
- **API:** `GET /api/v1/players/{id}?match_id=...` (the PRD path, scoped to the open match); 404 when the player is not in that match's squads.
- **UI:** `features/player-card` is a bottom sheet (a side panel from `sm`), opened by tapping a player name in the score header, Scorecard or Info; which player is open lives in `stores/playerCardStore.ts` so features stay independent. The ball feed has names only and is not a trigger yet.

## Consequences

- "Before this match" covers only the matches in the folder, not a whole season or career. A real stats provider or the Postgres event log (`P1.7`+) replaces the file source without changing the API or UI.
- Person ids are stable across files because they are derived from Cricsheet's registry key.

## Addendum (2026-12-05): player profiles for the prototype match

The product owner asked for the missing player data for the one prototype match. `backend/data/players/1535465.yaml` holds, for its 24 players, the full name, playing role, batting hand, bowling style, captain and wicketkeeper, read by hand from ESPNcricinfo's match roster and player pages (local prototype use only; not redistributed). An optional loader (`CRICINSIGHTS_PLAYERS_DIR`) adds them to the players at start-up, like the commentary file (ADR 0009), and refuses to start if a batting hand contradicts the commentary file. This corrected three batting hands (N Sindhu, JR Hazlewood, K Rabada are left-handed), which also fixes their Field View mirroring. ESPN's career figures were not used: the available totals are Test figures, which would mislead on a T20 card, so "before this match" stays the honest source for numbers.
