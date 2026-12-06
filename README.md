# GameSense

GameSense is an AI-powered sports analytics platform that bridges the gap between watching live matches and following scorecards through interactive field visualizations, pressure analysis, environmental insights, and tactical decision explanations, making match-following more immersive and insightful.

Live cricket scorecard and insights app. **Current stage: prototype.** One real T20 match (IPL 2026 Final, from Cricsheet) is replayed ball by ball, from memory, into a mobile-first web UI. No Docker or database needed. See [ADR 0004](./docs/adr/0004-prototype-in-memory-single-match.md).

Prototype features: match list (B1), live score header (B2), ball-by-ball feed (B3), full scorecard (B4), partnerships (B5), charts (B6), Field View (B7), Pressure Index (B8), player card (B10), match info (B11), win probability (B12).

## Run it

You need **Python 3.12+** and **Node 20+**. Run each part in its own terminal (PowerShell):

```powershell
# 1. Backend API (http://localhost:8000)
cd backend
./tasks.ps1 install      # first time only: creates .venv and installs packages
./tasks.ps1 serve

# 2. Frontend (http://localhost:3000)
cd frontend
npm install              # first time only
npm run dev
```

Open <http://localhost:3000>, open the match, and use the control bar at the bottom of the screen:

| Control | What it does |
| --- | --- |
| ▶ / ❚❚ | Play or pause the live replay |
| Next ball | Bowl exactly one delivery (best for checking details) |
| Jump to end | Bowl every remaining ball at once |
| Restart | Clear the match and start again from the toss |
| Speed | 1× is real time (about 40 s a ball); 60× is about 0.7 s a ball |

Every screen updates live without reloading. Open the match in two tabs to see both stay in sync.

### Use a different match

Any Cricsheet T20 JSON file works. The 20 test fixtures are in `backend/tests/fixtures/cricsheet/`:

```powershell
$env:CRICINSIGHTS_MATCH_FILE = "C:\path\to\1529310.json"; ./tasks.ps1 serve
```

### Pressure Index and win chance

Both sit next to the score on every tab ([ADR 0007](./docs/adr/0007-header-only-insights-and-team-colours.md)): each side's **win chance** as a split bar in team colours, and a **Pressure meter** (0-100, coloured by band; hover it for why it last changed band). Teams are shown in their IPL jersey colours. The Live tab shows the ball-by-ball feed.

Win chance is a transparent formula from runs, balls and wickets left ([ADR 0005](./docs/adr/0005-win-probability-formula.md)), not a trained model. All numbers live in [config/pressure_v2.yaml](./config/pressure_v2.yaml) (IPL matches use an IPL-calibrated profile, [ADR 0006](./docs/adr/0006-pressure-competition-profiles.md)) and [config/win_probability_v1.yaml](./config/win_probability_v1.yaml). To check them against the 20 fixture matches:

```powershell
cd backend
.venv\Scripts\python -m cricinsights.entrypoints.cli.pressure_bands         # band spread
.venv\Scripts\python -m cricinsights.entrypoints.cli.win_probability_check  # Brier score vs 50/50
```

### Field View

The **Field** tab draws where every ball went on a top-down ground: a line per shot coloured and shaped by outcome, zones shaded by runs, filters (innings, batter, bowler, phase, outcome), tap a zone to list its balls, and a "Field" button on feed balls opens that ball on the ground. Left-handers' shots are mirrored. New balls appear as they are bowled.

On every tab, each new ball also **pops up on its own small ground** (bottom left; at the bottom on phones): only that delivery's shot (or a wicket at the stumps) and its outcome, such as "0.3 Four · Fine leg". It is the only pop-up. The next ball replaces it, and it disappears after 6 seconds (`FIELD_POPUP.showMs` in `frontend/src/shared/lib/config.ts`). A wide shows "No shot". A tag in the corner says **LHB** or **RHB** (left-handers' fields are mirrored; the Field tab shows it too when one batter is picked). When a ball pushes the Pressure Index into High or Extreme, the same card adds a "Pressure High" line in the band colour with the reason.

Alerts show **on that same card**: a badge for each alert the ball triggers (Wicket, Four, Six, Fifty, Hundred, Five-for, High/Extreme pressure), with the detail line for wickets, milestones and pressure. The **gear** next to the status badge opens **Settings**: follow or unfollow the match, show the pop-up for every ball, alert balls only, or never, switch each alert type, opt in to desktop notifications (alert balls, only while the tab is hidden), and pick the theme and the time zone used on Info. Settings are kept in this browser.

Cricsheet has no shot placement or commentary, so positions are read from **match commentary you supply** ([ADR 0009](./docs/adr/0009-field-view-from-match-commentary.md)): phrases such as "through extra cover" or "over long-on" are mapped to one of 16 zones ([config/commentary_phrases.yaml](./config/commentary_phrases.yaml), [config/zones.yaml](./config/zones.yaml)) and drawn dashed, as approximate.

[backend/data/commentary/1535465.txt](./backend/data/commentary/1535465.txt) is already filled in with the final's ball-by-ball commentary from ESPNcricinfo: 233 of 233 deliveries, 135 of 146 scoring shots placed (92%), and 39 of 43 boundaries. That text belongs to ESPNcricinfo. It is for local prototype use only, so don't publish or redistribute it.

To edit it, or to fill one in for another match:

1. The file has one line per delivery, already labelled (`0.3 | JA Duffy to B Sai Sudharsan, FOUR | <commentary>`).
2. Commentary goes after the last `|`. Lines you leave empty are skipped. Check the `left_handed:` line.
3. Check how many shots it can place, then restart the backend:

```powershell
cd backend
.venv\Scripts\python -m cricinsights.entrypoints.cli.commentary coverage
```

For another match, `... commentary template` writes an empty file for it.

### Player Card

Tap any player's name in the score header, Scorecard or Info to open their card (a bottom sheet on phones, a side panel on desktop): batting hand, this match so far (it updates as balls are bowled), and their totals from **earlier IPL 2026 matches in our data**: runs, average, strike rate, high score, 50s/100s, wickets, economy, best ([ADR 0010](./docs/adr/0010-prototype-player-card.md)). These come from the 19 earlier match files in `backend/tests/fixtures/cricsheet/`, so they are not career figures; the card says how many matches they cover. Cricsheet has no role, bowling style or full name, so for this match they come from [backend/data/players/1535465.yaml](./backend/data/players/1535465.yaml) (read from ESPNcricinfo's match roster and player pages: local prototype use only, do not publish). Without that file the card shows "Not in data".

## Innings report (Advanced, A4)

The **Report** tab shows one page per finished innings: the total and outcome, runs, wickets, run rate, dot balls and boundaries per phase, the Pressure Index curve with its peak, the five turning points (the balls that moved the win chance most; tap Field to see the shot), top batters and bowlers, the best partnership and where the runs came. Before an innings ends it says the report is on its way. **Share** makes a PNG of the innings (shared on phones, downloaded on desktop). Explained decisions, captain plans and prediction accuracy (A1–A3) are listed as coming later. Built on the prototype under [ADR 0011](docs/adr/0011-advanced-features-on-the-prototype.md).

## Venue tab (Advanced, A0)

The **Venue** tab covers this final only. **Venue overview** (PA.7) shows the ground (photo with credit, capacity, ends, outfield) and its IPL record from the 52 matches played there before 31 May 2026 (Motera and Narendra Modi Stadium, from Cricsheet): average 1st and 2nd innings, average powerplay, the highest successful chase, batting-first vs chasing wins, and pace vs spin (styles from ESPNcricinfo profiles, kept local). Every figure is labelled historical, and nothing from the final or later is counted. See [ADR 0012](docs/adr/0012-venue-and-conditions-for-the-prototype-match.md).

## Decision Explainer (Advanced, A1)

Under the dew card, every tab shows **Crucial decisions**: only the balls that turned the match, not every ball. A ball counts when it took a wicket, moved the estimated win chance by at least 5 points, or brought a boundary under high pressure; the toss and Impact Player calls always count (thresholds under `crucial:` in `config/decision_explainer.yaml`). The latest stays up until the next one, with earlier ones listed below. Each says what happened ("V Kohli cleared the rope for SIX"), the call behind it, the win-chance swing (a **model estimate**), badges such as *Game flipped*, *Sealed it* or *Biggest swing so far*, a possible reason labelled by what it rests on (a verified record, a historical figure, or the situation), and a historical figure only where at least 30 earlier deliveries back it. Everything comes from the balls replayed so far. Tap one to see the full explanation: the situation just before it, a mini ground with the shot and that side's rope distance (illustrative), gaps the commentary mentions, the line and length the commentary describes, the bowler chosen and their quota, historical figures only where at least 30 earlier deliveries back them, the trade-offs, and what happened, kept apart from the reasoning. "Show evidence" lists every factor with its source. The Field tab explains the highlighted ball. Explanations never claim a player's intention or predict anything. See [ADR 0013](docs/adr/0013-retrospective-decision-explainer-features.md).

## Checks

```powershell
cd backend;  ./tasks.ps1 check                   # ruff, mypy --strict, import-linter, pytest
cd frontend; npm run lint; npx tsc --noEmit; npm run coverage; npm run build
cd backend;  ./tasks.ps1 openapi                 # after API changes: regenerate openapi.yaml + TS types
cd backend;  ./tasks.ps1 e2e                     # build, then Playwright against the real servers (frontend/tests/e2e)
```

The e2e suite starts both servers itself (or reuses ones already on ports 8000 and 3000), runs at a 360 px phone width, and resets the replay before each test. Each user story has a test:

| Story | Test |
|---|---|
| US-B1 match list | `live.spec.ts` · Home lists the match within 2 s and opens it |
| US-B2 live score | `live.spec.ts` · the header and feed update without a reload |
| US-B3 commentary | `live.spec.ts` · every ball is in the feed, in order, with end-of-over rows |
| US-B4 scorecard | `tabs.spec.ts` · totals equal the official scorecard (from the Cricsheet file) |
| US-B5 batter Field View | `field.spec.ts` · filtered to a batter, every placed shot is drawn |
| US-B6 bowler Field View | `field.spec.ts` · filtered to a bowler, runs per zone; zone tap |
| US-B7 pressure at a glance | `tabs.spec.ts` · header gauge follows the Pressure Index within 1 s |
| US-B8 pressure over the innings | `tabs.spec.ts` · chart has every legal ball, wickets marked |
| US-B9 alerts | `alerts.spec.ts` · types and mode switch, one pop-up per ball, settings persist |
| US-B10 reconnect | `reconnect.spec.ts` · gap fetched over REST; dropped socket reconnects |
| A4 innings report | `report.spec.ts` · waits for the innings, sections, Field/Player Card links, PNG share |

Also covered: Charts, Info, the feed-to-Field highlight, the Player Card from the Scorecard and the feed, and no sideways scroll on any tab at 360 px.

## Documentation

- Rules every contributor must follow: [rules.md](./rules.md)
- Product & technical requirements: [docs/prd-trd.md](./docs/prd-trd.md)
- System architecture: [docs/architecture.md](./docs/architecture.md)
- Phases and micro-task checklist: [docs/phases.md](./docs/phases.md)
- Architecture decision records: [docs/adr/](./docs/adr/)
- API schema (generated): [docs/api/openapi.yaml](./docs/api/openapi.yaml)

## Repository layout

```text
config/      versioned YAML for every tunable number
backend/     Python package `cricinsights` (hexagonal: entrypoints -> adapters -> application -> domain)
frontend/    Next.js app (feature-sliced: app -> features -> entities/stores/shared)
docs/        all planning documents
```

Match data: [Cricsheet](https://cricsheet.org), licensed ODC-By 1.0.
