# ADR 0012: Venue & Conditions (A0) for the Prototype Match Only

- **Status:** Accepted
- **Date:** 2026-12-06
- **Builds on:** [ADR 0011](./0011-advanced-features-on-the-prototype.md)

## Context

The product owner wants A0 (venue, pitch, weather, dew, ground, venue history, player venue records, tactical insights) for the one prototype match: the IPL 2026 final at Narendra Modi Stadium, Ahmedabad, 31 May 2026. The audit (micro-task 0) found ball timestamps in the ESPNcricinfo play-by-play (1st innings 19:32–21:18 IST, 2nd 21:45–23:26 IST), only 2 earlier matches at the venue in our data, no weather, no boundary sizes, no LLM infrastructure, and no rain interruption.

## Decision

- **One match, one venue.** No venue picker, no multi-match support, no format filters.
- **Venue history:** Cricsheet's IPL archive, kept to this ground under all its names (Sardar Patel Stadium, Motera, from 2008, and Narendra Modi Stadium), only matches before 31 May 2026. Stored under `backend/data/history/`. Attribution to Cricsheet.
- **Weather:** Open-Meteo historical weather (reanalysis), fetched once for the match evening and stored locally; labelled "observed (reanalysis)", never as a ground reading.
- **Ball clock:** ball timestamps from ESPNcricinfo map each replay `seq` to a time, so weather follows the replay. ESPNcricinfo-derived data stays local (as ADR 0009/0010).
- **Pitch and dew remarks:** shown once the replay reaches them; when no original pitch data is found for an observation field or full report, prototype defaults (`config/conditions.yaml`) fill the gap seamlessly. UI features never display `"hypothetical"` labels or external data-source attributions (sources remain documented in backend data files/ADRs only).
- **Boundaries and orientation:** sourced figures if found, otherwise the ground is labelled "Illustrative".
- **Insights:** rule-based from computed facts (what, data, why it matters, what could happen next), using only data up to the current ball. No LLM in this phase.
- **UI:** a new "Venue" tab (named "Conditions" in the first draft; renamed at the user's request).

## Consequences

- Venue figures describe one ground across eras (the 2020 rebuild changed the ground); sample sizes are always shown.
- Pace/spin splits depend on bowling styles found; unknown styles are counted as unknown, not guessed.
