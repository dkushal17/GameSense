# Google Stitch prompt — GameSense

## Product and scope

Design GameSense, a premium cricket match companion for hardcore fans following one T20 match. Fans should find the score immediately and be able to investigate over momentum, changes in win chance, batting pressure, individual performance and scoring areas. Combine the clarity of a broadcast score strip with the detail of an analyst’s workspace.

Use only the **IPL 2026 Final, Gujarat Titans (GT) vs Royal Challengers Bengaluru (RCB), 31 May 2026, Narendra Modi Stadium, Ahmedabad, India**. GameSense replays the recorded match ball by ball as a live-style simulation. Label the transport “Match replay”. Start with the known toss and unlock scores, deliveries, substitutions, estimates and reports when they become available in the replay. Use the exact example data below at the specified checkpoints. The descriptions of balls in this brief are original factual summaries. The app uses locally supplied commentary and player profile sources, so keep their original text out of external mockups and the export.

The layout is **Home → Live / Field / Scorecard / Charts / Report / Venue / Info**. Design all seven match views, their shared shell, desktop and phone variants, Player Card, Settings, the live-ball Field pop-up, and the portrait report PNG. Each table below specifies the current feature, the fan problem, the available data and updates, and the recommended design. Match all designs to these existing capabilities.

| Status | Scope |
| --- | --- |
| Implemented | Single-match Home, replay, shared score and crease panels, commentary feed and filters, Field diagram and drill-down, scorecard and partnerships, three over-based charts, Pressure Index and win chance, completed-innings report and PNG share, Venue overview, Info, timed impact substitutions, Player Card, settings, alerts and connection recovery. |
| Partially surfaced | Field has API support for an inclusive over range. The UI exposes innings, batter, bowler, phase and outcome. Win chance has an API time series. The current UI exposes the latest split and selected historical swings in the report. Design these existing controls and surfaces. |
| Partial data coverage | Commentary-derived positions only exist for some balls. Player profile fields are optional and player history is a sample of earlier IPL 2026 matches in the local data. The scheduled time of the final is absent from the match feed. |
| Partial advanced module | Venue & Conditions currently shows the ground and historical IPL overview. Pitch, weather, live conditions and other planned work are listed separately at the end. |

## Information architecture and shared shell

Place a GameSense wordmark linked to Home, a quick light/dark toggle and a match back link. The compact score strip stays sticky across all seven tabs. The crease panel sits immediately below it and scrolls with the page. Keep the bottom replay dock available across the match. Navigation order is Live, Field, Scorecard, Charts, Report, Venue, Info. Partnerships belongs within Scorecard. The Pressure meter sits in the score strip, with its detailed view in Charts. The legacy Pressure route returns to Live.

On desktop at 1280–1440 px, use a wide central reading area and secondary panels where they convey related information. On Live, make the feed dominant and keep the crease detail nearby, in a shallow row or beside the timeline. Give Field the widest plot area with the zone tables alongside. Pair the two XIs in Info and the two leader lists in Report. On phones at 360–430 px, stack content, wrap Field filters, and use a horizontal tab strip that brings the active label into view. Preserve the score, win chance and pressure without a sticky header that consumes most of the screen. Dense scorecard tables can scroll inside their own surfaces, with the player column pinned where needed. The page itself should fit the viewport. Account for safe areas and reserve clearance beneath the content for the replay dock. Show Player Card and Settings as scrollable bottom sheets on phones and side panels on larger screens. Give the live-ball pop-up a fixed position above the dock, lower left on desktop and centered low on phones.

### Home

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Match entry — find the final and resume the simulation | Series, venue, date, team names/codes, status badge and status line, and available runs/wickets/overs by team. “Yet to bat” for an absent innings. Home polls every 4 seconds. Its one card moves between Upcoming, Live (including innings break) and Recent as the match progresses. Click the card to open Live. | Clickable match card in a status group → one clear fixture panel with team-color monograms, two aligned team rows and an obvious entry affordance. Render the populated group only. |
| Theme shortcut — change contrast quickly | Sun/moon button flips light/dark from current appearance and persists browser preference. The System choice lives in Settings. | Icon button → labelled keyboard-accessible shortcut synced with Settings. |
| Home states — understand service and fixture availability | First-load skeleton, empty “No matches yet,” initial failure “Match server not reachable,” and recovery on later polls. | Skeleton and state panels → preserve the shape of the match card while loading, with plain-language empty/error messages. |

### Match score, crease and live insights

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Sticky scoreboard — orient instantly from any tab | Series, venue, team marks, batting side, runs/wickets, overs, CRR, and first innings score/overs once the chase starts. Gear opens Settings. Status badge and text represent Upcoming, Live, Innings break and Result. The pre-match state shows both teams and toss. Live header follows each ordered delivery. | Sticky score strip → broadcast-style score hierarchy with the batting team and tabular runs/wickets dominant, then overs, prior total and status. |
| Toss, innings break and chase equation — know what is required | Before play show the toss and Play/Next ball guidance. During the chase show target, runs needed, legal balls remaining and RRR. At the break show first innings and target. Put the final result in the shared status line after the chase settles. | Toss block and tinted chase row → one compact sentence with runs and balls emphasized and CRR/Target/RRR grouped where they can be compared. |
| Current batters — know who is facing | Striker and non-striker names and IDs, runs, balls, fours, sixes. Striker has a bat icon and asterisk. Strike and names change as the match advances. Tap a name for Player Card. Support “New batters coming in…” when empty. | Two stat rows → a compact crease table with R/B/4s/6s and a named strike cue. |
| Current bowler — judge the current spell | Name/ID, overs, maidens, runs, wickets and economy. Tap name for Player Card. Appears when a bowler has figures. | One bowling row with O–M–R–W and Econ → keep visually separate from the batting mini-table. |
| This over and current stand — read the immediate pattern | Ordered chips for dot, runs, four, six, wicket and extras, and current partnership runs/balls when available. Append a chip with each delivery, including wides, and start a fresh sequence in a new over. | Color-coded chips and a short stand label → distinct shapes/text, subtle latest-chip motion, and a wrapping partnership label when needed. |
| Win chance — compare the sides’ outlook | Both team codes and complementary percentages, 50/50 at the toss. The transparent T20 formula estimates using score, balls and wickets in hand, with a batting-first projection and a chase calculation against the target. Headline values are whole percentages summing to 100. Estimates update with replay and resolve with the result. | Team-colored split bar → keep direct team labels at both ends and offer a short “Formula estimate” explanation on hover, focus or tap. |
| Pressure at a glance — understand stress on the batting side | Latest 0–100 index and named band, last band-change reason, and the cricket over of that change where used. Recalculates after legal balls, with the previous reason carried until the next change. Empty before a legal ball. | Small segmented arc with hover reason → compact numeric meter with named band and the reason available by keyboard and touch as well as hover. |

### Replay transport and connection

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Replay progress — place the moment in the match | Idle, playing, paused, finished. Position counts recorded deliveries including wides, **233** in total. Scoreboard overs count legal balls. Start at “Ball 0 / 233” and show “Replay complete” at finish. The backend also exposes seconds per ball. | Read-only progress strip → slim progress track and explicit count. Keep it non-draggable. The ball feed and plots are the existing timelines for inspection. |
| Replay actions — advance, inspect or begin again | Play/Pause, Next ball (one delivery while idle or paused), Jump to end (all remaining deliveries), Restart (clear to toss and retain current speed), and 1×, 10×, 30×, 60×, 120× speed choices. Default 10× with 40 seconds per delivery at 1×. Disable conflicting controls during commands. At finish disable Play, Next ball and Jump to end while keeping Restart available. Display command failure in the dock. | Fixed icon bar and dropdown → primary Play/Pause with clearly labelled secondary icons and distinct pending, paused and complete states. The prototype has no drag-to-seek, rewind or previous-ball action. |
| Connection and continuity — recover without losing context | One replay shared by viewers on the same server. Reconnect automatically and backfill missing deliveries, keeping confirmed data visible. Ignore duplicates, replace corrected delivery and rebuild dependent views. Catch-up, reset or fast finish may deliver a complete snapshot. | Connection banner → concise “Connection lost — reconnecting and catching up on missed balls…” status that clears when recovered. Historical arrivals and corrections should settle without new-ball motion or alert badges. |

Innings break is a match state. Playback can continue into the chase. Tab switches, innings selections in analysis panels, Player Card and Field shot inspection leave the replay position alone. Restart takes score, feed, placements and reports back to the toss state. Browser preferences and fixed historical venue/player data persist.

### Live — ball-by-ball timeline

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Feed — see what happened on each ball | Newest first, with innings and unique sequence, cricket over.ball label, outcome chip, running score, bowler and batter names/IDs, supplied commentary or generated scoring summary, outcome flags and placement availability. A label can repeat for wides. | Delivery rows with boundary/wicket badges → use a consistent timeline grid, an aligned score edge and a strong but brief visual accent for wicket/four/six. |
| Innings and over summaries — scan the rhythm of play | 1st/2nd innings labels and end-of-over rows with number, runs/wickets that over, running score, batter summary and bowler figures. In All balls mode the summary sits above its completed over’s deliveries. | Tinted divider and summary rows → distinct timeline landmarks with readable score and secondary figures. |
| Filters and drill-through — focus on important events | All balls, Boundaries (fours and sixes), Wickets. Filtered modes retain innings labels and hide over summaries. Tap batter/bowler names for Player Card. A Field action for a placed ball opens the matching innings and highlights that sequence. | Pills, clickable names and Field actions → compact filter group with visible active state, recognizable player links and small labelled Field buttons. For an empty filter use “No wickets yet” or “No boundaries yet.” |

Provide row skeletons and “No balls bowled yet” before the first delivery. Animate only a newly arrived row with a short slide/fade. Keep older rows readable while the user scrolls.

### Field — shot paths and scoring zones

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Cricket ground — see where runs came from | Top-down schematic, boundary rope, 30-yard ring, pitch and striker crease, bowler’s end up. Sixteen sectors at inner-ring or outfield depth. Each faced ball provides sequence, innings/label, batter/bowler IDs and names, batter runs, outcome, handedness, placement flag and text. Placed balls also carry named zone, plotted ground sector, angle, normalized distance and approximation flag. Wides are outside the faced-ball dataset. | Interactive ground with SVG shots → draw paths from the striker and shade zones with a single sequential runs scale. Use dashed paths for inferred placement and distinct endpoint shapes for dots, runs, fours, sixes and wickets. Fours reach the rope and sixes can extend beyond it. The diagram is illustrative. |
| Handedness — read off side and leg side correctly | Left-handers’ shots mirror on the ground. A single selected batter exposes LHB/RHB and the corresponding labels. Mixed-batter legend explains the mirroring. A tooltip’s batter-relative zone can differ from the fixed ground sector name in the mixed view. | Hand tag and legend note → preserve a visible orientation cue and keep named and plotted locations understandable. |
| Filters — isolate a player, phase or outcome | Started innings, All batters or one batter, All bowlers or one bowler, All overs or Powerplay 1–6 / Middle 7–15 / Death 16–20, and All outcomes / 1–3 runs / Boundaries / Fours / Sixes / Wickets / Dots. Only players who have appeared in the relevant dataset are offered. Changing innings clears batter/bowler. Changing a filter clears the selected zone and recomputes map, totals and deliveries. Default to latest innings or the linked ball’s innings. | Tabs and selects → use labelled controls compact enough to wrap at 360 px. Preserve useful rendered content while an update is in flight. |
| Shot detail — inspect one ball from a plot, feed or report | Hover or tap reveals label, outcome, batter/bowler, zone, approximate status and commentary where present. A Field link carries the unique sequence, selects the ball’s innings and highlights that path above the others. | Tooltip and thicker path → strong persistent highlight with an accessible detail reveal. This inspection leaves the current replay time in place. |
| Coverage and runs by zone — judge the strength of the pattern | Outcome legend, placed/total balls in the filter context, and unplaced batting runs where nonzero. Ranked table of occupied sectors with zone name, runs, percent of placed batting runs and number of boundaries. API also supplies balls for each zone. | Legend plus ranked table → coordinate labels with the wedges and keep the placed-run denominator near the shares. |
| Zone details and accessible list — get the underlying result | Tap a wedge or a table row. Show selected zone, runs, share, balls and boundaries plus newest-first rows with label, outcome, players, approximate zone or “No position in commentary.” “All zones” exits the detail. “Show as list”/“Hide list” toggles the complete filtered list, including unplaced deliveries. | Zone side panel and collapsible list → accessible text alternative with focusable zone actions, stable selection and short descriptive rows. |

The right-hand reference sectors clockwise from straight are **Straight, Long-off, Extra cover, Cover, Point, Backward point, Third man, Slips, Behind the keeper, Fine leg, Long leg, Backward square leg, Square leg, Mid-wicket, Cow corner, Long-on**. Animate the newest laid path once from the crease. Make “Starts with the first ball,” “No commentary for this match,” “No placed balls for these filters” and request failure visually distinguishable. Leave unplaced deliveries in the list without an invented trajectory.

### Scorecard — batting, bowling and partnerships

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Innings selection — review both sides | Show started batting teams with runs/wickets and overs. Latest is the default and explicit selection drives every scorecard section together. Figures follow replayed deliveries up to innings completion. | Team-score switch → segmented innings selection with active treatment and score context. |
| Batting, extras and total — assess contributions and dismissals | Player with dismissal or not out, R, B, 4s, 6s, SR. Names open Player Card. Extras total and byes, leg byes, wides, no-balls and penalties. Total runs/wickets, overs and RR. Conditional Yet to bat list. | Batting table and summary footer → aligned columns and quiet dismissal line, with the total clear at a glance and extra types shown together. |
| Fall of wickets — locate collapses | Wicket number, score at fall, batter and cricket overs. Appears at the first wicket, then fills as wickets fall. | Event chips → compact chronological wicket strip or wrapping list. |
| Bowling — compare the spell figures | Bowler and O, M, R, W, Econ, Dots, Wd, Nb. Names open Player Card. Figures update as deliveries are bowled. | Wide table with sticky bowler name → accessible table and abbreviation help, with local scroll on phones. |
| Partnerships — see how a stand accumulated | Wicket ordinal, runs, legal balls, RR, batter names, their runs, balls and batting-run shares, and unbroken state. Stand total includes extras and an extras count is available. Bars scale to the largest stand. | Two-tone split bars → one row per stand with player figures printed directly and distinct portions for each batter. Show extras separately when needed. Render when a stand exists. |

Show a scorecard skeleton on first load and “No scorecard yet” before play.

### Charts — runs, pace and pressure

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Manhattan — find big overs and wicket clusters | Per-over runs/wickets for both started innings, with the active over updated as it unfolds. Over number on X and runs on Y. | Grouped team-colored bars with a dot per wicket → direct team labels and over/team/runs/wickets tooltip details. |
| Worm — compare cumulative progress | Cumulative runs by over, starting at 0 for each available innings, with wickets where they fell. Available points also carry cumulative wickets. | Dual lines with wicket dots → comparison plot with over/team/cumulative score context and readable wicket markers. |
| Run rate — track pace against the chase equation | GT CRR, plus RCB CRR and RRR once the chase starts. Rate units are runs per over. | Team CRR lines and dashed RRR → direct labels and a readable over tooltip. Leave unavailable and unplayed points blank. |
| Pressure breakdown — understand what drove the reading | Selected batting innings, IPL profile, latest PI/band, cricket overs and last band-change reason. Four normalized levels and facts. Dots (cap 3, weight 25%), boundary drought (cap 12, weight 25%), rate gap (weight 35%, capped at 4 runs per over below IPL par 10.3 batting first or 6 above CRR in the chase), wickets (cap 3 in last 30 legal balls, weight 15%). The rate level is zero if the gap does not add pressure. | Reading and four component bars → keep name, percent of cap and fact in one scannable explanatory block. |
| Pressure history — locate spikes and wickets | Per legal ball. Show 0–100 on Y and innings overs on X, with cricket notation in detail. Bands Low 0–30, Building 31–55, High 56–75, Extreme 76–100. Wicket crosses, band shading and a tooltip with overs, value, band, wicket if applicable and reason for that point if available. Innings switch appears once both have readings, defaulting to the latest. | Banded line chart → label bands clearly, keep chart marks distinct and offer a touch/keyboard equivalent for inspection. |

Keep the breakdown beside its pressure curve where space permits. Use comparable X axes across the three over-based charts and leave overs 19 and 20 empty for the shortened chase. Start with skeletons, and distinguish “No chart data yet,” “No Pressure Index yet” and a pressure section request failure. The other charts can remain usable if pressure fails.

### Report — completed-innings analysis and sharing

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Availability, innings switch and summary — understand the completed innings | Report appears as soon as an innings completes, including at the first-innings break. Latest finished innings is the default. When both are ready, switch between the two. Show innings number, batting/bowling teams, runs/wickets, overs, RR, extras and an outcome line (first-innings target or final result). | Waiting state, toggle and summary card → clear match editorial header with the outcome and Share action. Pending copy is “The report is ready when the innings ends.” Distinguish it from loading or request failure. |
| Phase table — compare Powerplay, Middle and Death | For each phase, name, configured over range, actual overs played, runs, wickets, RR, dot-ball %, fours and sixes. Actual overs can end early. The current table says “Not reached” for a phase with no legal balls. | Six-column table including a combined 4s/6s column → compact comparison table with the phase range beside or under its name. Indicate shortened play where relevant. |
| Pressure recap — pinpoint the innings’ hardest stretch | Per-legal-ball PI, band and wicket flag, threshold bands, peak value/band/overs, and percentage of legal balls in High or Extreme. Current compact chart shows band shading and a PI/overs/band tooltip. | Small shaded line → one readable trend with peak readout and ball-share sentence. Keep the full diagnostic component breakdown in Charts. |
| Turning points — find the largest shifts in modeled outcome | Up to five deliveries selected by absolute win chance swing and presented in match order. Each shows over.ball, commentary, players, running score, batting team’s before/after win chance and signed change in percentage points. Before/after are rounded to whole percentages in the current rows, and change to one decimal from the underlying model. | Event list with deltas and optional Field action → a ranked-by-impact selection presented chronologically, with aligned before/after values and an up/down cue plus signed change. Tapping player names opens Player Card. Placed deliveries link to a highlighted Field path. Preserve the win chance perspective of the batting side for the selected report. |
| Top performers — identify the leading contributors | Up to three batting leaders by runs, then fewer balls. Rows show name, runs, not-out marker, balls and strike rate. Up to three bowling leaders by wickets, then fewer runs conceded. Rows show name, wickets/runs, overs and economy. The underlying rows also carry the corresponding full scorecard fields. | Two leader lists → paired editorial sections, stacked on phones, with player names opening Player Card. |
| Best partnership — explain the strongest stand | Highest runs, then fewer balls, then earlier wicket. Current row shows runs, balls and two linked names. The backend also supplies the wicket ordinal, RR, extras, contribution splits and unbroken flag. | Short highlight row → score-and-names feature, with the familiar partnership bar visual if room allows. |
| Where the runs came — summarize the most productive sectors | Up to three ranked sectors, zone name, runs, placed-run share, number of balls and boundaries. Current rows show runs, boundaries and proportion bars. Show “No shot placement in the data for this innings” when appropriate. | Ranked bars → label the shares and maintain the Field plot’s interpretation of ground sectors in the all-batter view. |
| Coming later note — understand the limits of analysis | Current Report lists top decisions explained, captain plans against tendencies, and shot/next-ball prediction performance as coming later. | Simple list at the end of the report → small informational note with no action or empty feature cards. |
| Share a report — send a digest of a finished innings | Create a 1080 × 1350 portrait PNG with innings label, batting team, total and overs, target/result, phase scores and run rates, best batter, best bowler, pressure peak and High/Extreme share, largest turning point with players, score and signed win swing, and a prototype footer. Device share sheet when file sharing is supported, otherwise download. | Share button and browser-generated card → consistent GameSense product styling, high-contrast typography and a readable exported hierarchy. Include Preparing…, Shared, Image saved and failure feedback. Closing the share sheet returns to idle. Keep the export to names, event facts, computed stats and the GameSense prototype footer. |

Provide separate frames for report pending, first-innings report ready, and both innings ready. If a section has no data, omit the empty turning-point/pressure/partnership section as appropriate. The report is anchored at the completed innings while the shared header may show the chase.

### Venue — historical overview for the ground

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Ground facts — understand the venue at a glance | Name, city/country, image with caption/credit/licence/source link, capacity, opening or rebuild detail, bowling ends, outfield surface and center-square pitch count. Coordinates are available in the venue response. | Photo with credit and fact rows → compact stadium image plus a labelled fact rail. Show only available facts. Keep the photo source accessible. |
| Venue scoring history — establish a baseline | Prior IPL sample, date cutoff and seasons, average first and second innings, average powerplay runs and wickets (overs 1–6), highest successful chase with teams, date and score. Source and sample caveats accompany it. | Four stat tiles → a compact comparison panel grouping first and second innings averages together, with a powerplay line and one record highlight. |
| Bat first vs chase — know how earlier games resolved | Counts and shares of batting-first and chase wins, with score sample size and tie, no-result and rain caveats when applicable. Exclude super overs. | Split bar with count and percent labels → direct labels and clear method note. |
| Pace vs spin — compare bowling types | Columns Pace, Spin and Style unknown when applicable. Overs, wickets, economy, bowling strike rate, dot-ball %, boundary %, distinct bowlers, style coverage and small-sample flag. Available data also includes balls, runs conceded and wicket share. | Wicket share split and comparison table → keep the share bar and a compact aligned matrix. Explain that economy counts wides and no-balls and excludes byes and leg byes. |
| Venue attribution and data state — judge reliability | Ground facts, historical ball data and bowling style sources, both historic ground names, licences where supplied, and a firm cutoff before this final. Static data loads on entry and is independent of replay. Missing venue, zero historical sample, and request error have distinct states. | Sources links and small print → concise source section and a single prominent “Historical · before 31 May 2026” label near the figures. Preserve denominators. |

### Info — fixture and starting XIs

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Match details — confirm the fixture context | Series, venue/city, date, start-time-known flag, toss and umpires. Use the selected time zone when a start time is supplied. For this final show “31 May 2026” and “Start time not in data.” | Label/value rows → concise fixture facts. Show the replay’s eventual result in the shared match status. |
| Playing XIs — identify the starting players | Two team sheets, team marks, ordered names with IDs, captain C and wicketkeeper WK. The starter remains in the XI if replaced, with “Subbed out” once the swap happens. Names open Player Card. | Two numbered XI lists → balanced columns on desktop and stacked sheets on phones, with labelled role tags and tappable names. |
| Impact player — understand a substitution in context | Each team has a distinct slot. Show “Not used yet” until the actual delivery is replayed, then incoming player, who went out, innings ordinal and one-based over number. Show “Not used” for a finished match without an impact sub. Both the incoming name and relevant XI names open Player Card. | Highlighted Impact player row → keep the changed player and timing legible without changing the displayed starting XI. |

Use a details skeleton until the match loads. Date and static teams are known from the toss. Reveal substitution data on sequence, including while this tab is open.

### Player Card — in-match and earlier form

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Profile and entry — identify the player without losing context | Triggers on current batters and bowler, Live feed names, batting/bowling scorecard rows, Info names and Report turning points/leaders/best partnership. Player ID, team/monogram, full name if present, scorecard alias where different, initials avatar, role, batting hand or LHB/RHB, bowling style, and captain/keeper flags. | Slide-over / bottom sheet → strong team-colored identity header, compact fact list and a close affordance. Profile gaps read “Not in data.” Tap close or backdrop, or press Escape. |
| This match — see what the player has done so far | By innings. Batting runs and balls, fours, sixes, SR, dismissal and not-out status. Bowling wickets/runs, overs, maidens and economy. Figures refresh when balls arrive. | Batting and bowling lines in one panel → use familiar scorecard notation and align the key figures. “Has not batted/bowled yet” while the match is live becomes “Did not bat/bowl” at finish. |
| Before this match — compare against earlier form | Same-season label, number of appearances and 19 earlier matches in the local sample. Batting innings, runs, highest with not-out suffix, average, SR, 50s/100s, fours, sixes, not-outs. Balls faced also available. Bowling innings, overs, maidens, runs, wickets, economy, average and best figures. Nullable ratios use a dash. | Compact metric grids → tightly grouped batting and bowling figures with obvious sample wording, “X of the 19 earlier IPL 2026 matches in our data.” Cover no appearances and no batting/bowling in the sample independently. |
| Card feedback — keep context during requests | A new player request shows loading skeleton. A request can fail, e.g. player unavailable, or player data can have optional fields missing. | Skeleton or inline text → preserve the sheet and close control while showing the appropriate state. |

### Match Settings and live-ball Field pop-up

| Feature and fan need | Data and behavior | Current → design |
| --- | --- | --- |
| Settings — control interruptions | Gear in the score strip opens a dialog. Follow this match is on by default. Field pop-up choices are Every ball (default), Alert balls and Off. All alert types start enabled. Follow off disables match-specific pop-ups and notifications. | Settings sheet with switches and segmented choices → group by match, pop-up, alerts, notifications and display. Close via close button, backdrop or Escape. Persist choices in this browser. |
| Event switches — select what counts as noteworthy | Toggle Wickets, Fours, Sixes, Fifties, Hundreds, Five-wicket hauls and Pressure High or Extreme. Alerts are tied to a delivery and carry type, title and detail. Milestones fire at the crossing and pressure fires on transition into High or Extreme. Disabled types have no badge and do not qualify a delivery for Alert balls mode. | Labelled switch list → preserve readable labels and short help about Alert balls mode. |
| Browser notifications — catch an event while away | Optional, default off. Only for enabled alert events on a followed match while the tab is hidden, with browser permission and an eligible live ball under the pop-up setting. Offer permission feedback and disabled handling when unsupported. | Native notification opt-in → current mode and denied state are clear in Settings, with no parallel in-app alert stack. |
| Display settings — control theme and time format | Theme Light/Dark/System, and Info time zone choices This device, India (IST), UTC, London, Dubai, Sydney, New York. Theme syncs with the global quick toggle. The time zone can only affect a known start time. | Segmented theme and timezone select → compact, immediately applied controls with durable state. |
| Live-ball pop-up — see one delivery without leaving the active tab | At most one card. The new eligible live delivery replaces the previous card. It closes manually or after six seconds, with a drain indicator. Mini read-only ground for that ball, LHB/RHB, delivery label, outcome and zone if known. Wide can say “No shot.” For an unplaced wicket show a wicket cross at the stumps, labelled “At the stumps,” as a schematic fallback. No trajectory for other unplaced shots. | Small floating card → concentrate attention on the single line, outcome and handedness. Do not obscure transport or critical content. Give its close control a clear target. |
| Alerts on the same pop-up — explain why an event matters | One badge per enabled alert on that delivery. Wickets, milestones and five-fors include detail. High/Extreme pressure includes the named band and driver sentence. Four and six use the outcome/badge. Only fresh live deliveries can show it. Snapshot, REST gap recovery and correction do not replay old alerts. Restart allows events to be seen again during a new run. | Badges and brief detail within the single pop-up → use a restrained outcome system with one combined card. Keep the card absent if the mode or follow state excludes the delivery. |

## Real sample states for the design

Use the examples below verbatim for scores and statistics. An over label in a delivery description and legal overs completed are different displays. For example, the final ball is labelled 17.6 and the innings finishes at 18.0 overs.

### Toss, opening over and mid-chase

- **Toss / Ball 0 of 233.** Royal Challengers Bengaluru won the toss and chose to field. Both teams have yet to bat. GT 50% / RCB 50%. No PI reading, chart, report or deliveries yet. The replay starts idle at 10×. Umpires are KN Ananthapadmanabhan and Nitin Menon.
- **Opening pressure / Ball 2.** GT 0/0 after 0.2, JA Duffy to B Sai Sudharsan, dot. PI **56 High**. Reason “Pressure High: run rate 10.3 below par, 2 dot balls in a row.” Drivers show dots 67%, drought 17%, rate 100%, wickets 0%. Use the pressure alert pop-up and LHB indicator on this frame.
- **Opening boundary / Ball 3.** GT 4/0 after 0.3, CRR 8.00. B Sai Sudharsan hits JA Duffy for four to fine leg (approximate, LHB). This over shows dot, dot, four. B Sai Sudharsan is on strike with 4 off 3, one four and no sixes. Shubman Gill has 0 off 0. Duffy has 0.3–0–4–0 and Econ 8.00. Stand 4 (3). PI **20 Low**, latest reason “Pressure Low: run rate 2.3 below par.” The raw win chance is GT 49.5% and RCB 50.5%. The header’s whole-percent split shows GT 50% and RCB 50%.
- **Extras / Balls 5 and 6.** Both deliveries are labelled 0.5 and are wides. After the second wide GT is 10/0 at 0.4 legal overs. Outcome line “0.5 Wide · No shot.” The replay count advances and PI remains at its prior legal-ball value. End-of-over example for the completed first over is **13 runs, 0 wickets, GT 13/0**, Shubman Gill 1 (1), B Sai Sudharsan 9 (5), JA Duffy 1.0–0–13–0.
- **Wicket / Ball 17, feed label 2.2.** GT 22/1. Shubman Gill c RM Patidar b JR Hazlewood, 10 (8). This is also the first fall-of-wicket entry. For a fifty alert use Washington Sundar reaching 50 off 37 balls at 19.5, GT 153/8. Controls for hundreds and five-fors exist, and neither event occurs in this final.
- **Innings break / Ball 124.** GT **155/8 (20.0)**, RR 7.75, extras 5 (b 0, lb 1, w 4, nb 0, p 0). RCB need 156 to win. The GT report is available. Its last Pressure reading is 48 Building after 20.0.
- **Chase / Ball 180.** RCB **95/4 (9.1)**, GT 155/8 (20.0), CRR 10.36, target 156, need **61 from 65**, RRR 5.63. V Kohli on strike 44 (19), 6 fours, 2 sixes. TH David 0 (1), 0 fours, 0 sixes. JO Holder 1.1–0–11–0, Econ 9.43. This over [4], partnership 4 (2). Header split GT 18% / RCB 82% from 17.7% / 82.3%. Pressure **15 Low** with “4 wickets in the last 30 balls.” For the component block show 0% dots, 0% drought, 0% rate gap and 100% recent wickets.
- **Result / Ball 233.** RCB **161/5 (18.0)**, RR 8.94, extras 2 (b 0, lb 1, w 1, nb 0, p 0), win by **5 wickets**. GT 0% / RCB 100%. Last PI **5 Low**. V Kohli hits Arshad Khan for six at 17.6 and ends 75* (42). Co-batter JM Sharma 11* (14). Both reports can be selected. Restart remains available.

### Scorecard, plots and Field examples

- **GT report/scorecard.** Washington Sundar 50* (37), 5 fours, 0 sixes, SR 135.14. Rasikh Salam 4.0–0–27–3, Econ 6.75, 8 dots, 0 wides, 0 no-balls. Best stand is the third wicket, N Sindhu and JC Buttler **29 (26)**, RR 6.69, with 19 (16) and 10 (10) respectively. A separate example with extras is the opening stand, 22 (14) at RR 9.43, with Sai Sudharsan 9 (6), Gill 10 (8), 3 extras and batter shares 47.4% / 52.6%.
- **RCB report/scorecard.** V Kohli 75* (42), 9 fours, 3 sixes, SR 178.57. Rashid Khan 4.0–0–25–2, Econ 6.25, 9 dots, 0 wides and 0 no-balls. Best stand is VR Iyer and V Kohli **62 (27)** at RR 13.78, with 32 (16), 29 (11) and 1 extra. Example unbroken stand at completion is the sixth wicket, **29 (24)**.
- **Over-based plots.** Manhattan over 1 shows GT 13 and RCB 5, both with no wickets. Over 2 shows GT 5 and RCB 18. Worm at over 2 is GT 18 and RCB 23. Corresponding CRRs are 9.00 and 11.50, chase RRR 7.39. Over 20 is GT 10 runs and 1 wicket, with a cumulative 155/8. RCB reaches 161/5 at over 18 after a 13-run final over.
- **GT pressure curve.** Peaks at **91 Extreme after 8.1**, with 3 consecutive dots, 14 legal balls without a boundary, CRR 6.73 vs 10.3 par and two recent wickets. Overall, 37% of legal balls were High or Extreme. RCB peaks at **54 Building after 0.4**, with 0% of its legal balls at High or Extreme.
- **Field.** Use the early fine-leg four for the shot link, and the RCB completed innings for zone analytics. **87 of 108 balls placed**, with **14** unplaced batter runs. Long-on 39 runs, 18 balls, 6 boundaries, 26.9% of placed runs. Square leg 20 runs, 7 balls, 4 boundaries, 13.8%. Mid-wicket 16 runs, 11 balls, 2 boundaries, 11.0%. GT’s top sectors are Cover 29 runs (4 boundaries, 21.2%), Long-on 15 (1, 10.9%) and Point 13 (0, 9.5%).

### Report phase values and turning points

| Innings | Phase | Actual overs | Runs/wickets | RR | Dots | 4s/6s |
| --- | --- | --- | --- | --- | --- | --- |
| GT | Powerplay (1–6) | 6.0 | 45/2 | 7.50 | 53% | 8/0 |
| GT | Middle (7–15) | 9.0 | 60/3 | 6.67 | 24% | 2/2 |
| GT | Death (16–20) | 5.0 | 50/3 | 10.00 | 20% | 5/1 |
| RCB | Powerplay (1–6) | 6.0 | 70/2 | 11.67 | 39% | 9/4 |
| RCB | Middle (7–15) | 9.0 | 69/3 | 7.67 | 39% | 7/2 |
| RCB | Death (16–20) | 3.0 | 22/0 | 7.33 | 39% | 2/1 |

| Batting side | Ball | Factual event summary | Score | Modeled chance before → after | Swing | Field |
| --- | --- | --- | --- | --- | --- | --- |
| GT | 2.2 | Hazlewood dismisses Shubman Gill | 22/1 | 50.1% → 41.5% | −8.6 pp | Yes |
| GT | 3.4 | B Kumar dismisses Sai Sudharsan | 26/2 | 35.7% → 28.0% | −7.7 pp | Yes |
| GT | 7.6 | Rasikh Salam dismisses N Sindhu | 55/3 | 20.7% → 15.8% | −4.9 pp | Yes |
| GT | 12.1 | KH Pandya dismisses JC Buttler | 73/4 | 7.5% → 5.6% | −1.9 pp | — |
| GT | 19.1 | Rashid Khan hits Rasikh Salam for six | 151/7 | 7.6% → 9.6% | +2.0 pp | Yes |
| RCB | 8.2 | Rashid Khan dismisses RM Patidar | 89/3 | 92.8% → 88.0% | −4.8 pp | Yes |
| RCB | 8.5 | Rashid Khan dismisses KH Pandya | 91/4 | 87.7% → 80.7% | −7.0 pp | — |
| RCB | 13.6 | Arshad Khan dismisses TH David | 132/5 | 87.7% → 82.2% | −5.5 pp | Yes |
| RCB | 17.5 | V Kohli hits Arshad Khan for four | 155/5 | 79.5% → 84.9% | +5.4 pp | Yes |
| RCB | 17.6 | V Kohli hits Arshad Khan for the winning six | 161/5 | 84.9% → 100.0% | +15.1 pp | Yes |

### XIs, substitution and Player Card examples

- **GT starting XI in the order supplied.** B Sai Sudharsan, Shubman Gill (C), N Sindhu, JC Buttler (WK), Washington Sundar, Arshad Khan, R Tewatia, JO Holder, Rashid Khan, K Rabada, Mohammed Siraj.
- **RCB starting XI in the order supplied.** JA Duffy, V Kohli, D Padikkal, RM Patidar (C), KH Pandya, TH David, JM Sharma (WK), R Shepherd, B Kumar, JR Hazlewood, Rasikh Salam.
- **Impact substitutions.** Reveal VR Iyer in for JA Duffy in the first innings, over 15, then M Prasidh Krishna in for R Tewatia in the second innings, over 1.
- **Example Player Card.** Sai Sudharsan (B Sai Sudharsan on scorecard), GT, LHB, Top-order batter, Legbreak. At completion, this match shows 12 (12), 2 fours, 0 sixes, SR 100.00, c JM Sharma b B Kumar. Did not bowl. Earlier IPL 2026 local sample shows 5 of 19 matches, 5 batting innings, 270 runs (166 balls available), 1 not-out, HS 84, Avg 67.50, SR 162.65, 29 fours, 10 sixes, 4 fifties, 0 hundreds, and no earlier bowling figures. At Ball 3 the same player’s this-match section shows 4* (3). Historical metrics use the same sample during replay.

### Venue examples

Use **Narendra Modi Stadium, Ahmedabad, India · 132,000 capacity · rebuilt in 2020 at the Sardar Patel Stadium, Motera site · Adani Pavilion End and Jio End · Bermuda grass · 11 pitches in the centre square**. The configured stadium image is [Narendra Modi Stadium view from the gallery](https://commons.wikimedia.org/wiki/File:Narendra_Modi_Stadium_view_from_the_gallery.jpg), credited to **A Cricket Premi (copyright Sunny R) via Wikimedia Commons, CC BY-SA 4.0**. Ground facts are credited to [Wikipedia](https://en.wikipedia.org/wiki/Narendra_Modi_Stadium). Ball data is [Cricsheet IPL](https://cricsheet.org/downloads/), ODC-By 1.0. Bowling styles are sourced from ESPNcricinfo player profiles.

- **Historical sample.** 52 IPL matches, seasons 2009/10–2026, before 31 May 2026. Includes historic Motera records. Score averages cover 51 full-length matches with one rain-affected match excluded. One super-over tie is outside the win split. Every match in the sample had a result.
- **Scoring profile.** 180.5 average first innings, 162.1 second innings, 51.2 runs and 1.5 wickets on average in overs 1–6. Highest successful chase **207/5**, Punjab Kings v Mumbai Indians, 1 June 2025.
- **Win split.** 26 batting-first wins (51%) and 25 chasing wins (49%).

| Historical bowling type | Overs | Wickets | Econ | Bowling SR | Dots | Boundaries | Bowlers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pace | 1314.3 | 412 (69%) | 8.98 | 19.1 | 38% | 21% | 133 |
| Spin | 679.4 | 184 (31%) | 8.46 | 22.2 | 30% | 15% | 74 |

Style coverage is **100%** in the configured data.

## Data and progression contract

Use this model to keep linked screens internally consistent. It describes the current data contract and interactions.

| Prototype source | What it drives |
| --- | --- |
| GET /api/v1/matches | One fixture card and its poll-driven status, date, teams and scores. |
| GET /api/v1/matches/{id} | Match summary, crease and chase, Info, latest win/pressure, and last sequence. The Info read model also carries a stored result; use only the replay-gated summary result in the UI. |
| GET /api/v1/matches/{id}/balls with since_seq and optional innings | Delivery text, outcomes, alerts, placement availability and end-of-over summaries. A sequence cursor supports recovery. |
| GET /api/v1/matches/{id}/scorecard and /charts | Ordered innings tables and stands, plus per-over runs, wickets, cumulative values, CRR and RRR. |
| GET /api/v1/matches/{id}/fieldview | Started innings, filters, player options, ground geometry, faced deliveries and placed/unplaced zone breakdown. Accepts innings, batter, bowler, phase, outcome and inclusive from_over/to_over. Over-range parameters are API-only today. |
| GET /api/v1/matches/{id}/pressure and /win-probability | Per-legal-ball Pressure Index and drivers, named bands, latest reason and version/profile, plus modeled win chance from a 50% base and selected observations across the match. Header win chance reflects current replay state. Report swings use the stored observation series. |
| GET /api/v1/matches/{id}/report with optional innings | Depends on scorecard, phase aggregation, pressure, win series and Field View. 409 until the requested innings is ready. A missing innings is a different state. |
| GET /api/v1/players/{player_id}?match_id={id} | Match-derived player figures, optional identity enrichment and static earlier form. |
| GET /api/v1/matches/{id}/venue | Fixed venue config and history with a cutoff before the final. Independent of replay progress. |
| GET and POST /api/v1/matches/{id}/replay | State, position, total, speed/interval, and play, pause, speed, step, finish and reset commands. |
| WebSocket /ws/matches/{id} | Snapshot, ordered ball, legal-ball pressure, replay status, heartbeat and correction messages. Scorecard/charts and feature panels refresh on sequence changes. Snapshot history and recovered balls update the view without firing fresh alerts. |
| GET /health and /api/v1/ws-messages | Service health and message documentation. No fan-facing screen. |

The replay backend uses the Cricsheet delivery fixture enriched with optional local commentary and player metadata, an in-memory event stream and deterministic cricket scoring. A delivery has a sequence/version, innings, over/ball, player identities, batting runs, extras, legality, dismissals and optional placement. From it come the score, active players, over/partnership state, charts, alerts and model readings. Use cricket score notation and preserve zeros versus unavailable values. An absent innings, unknown rate, missing player fact or unlocated shot should read as such.

The current analytical features are transparent formulas, rules, parsing and statistical rankings. Present provenance at point of use with terms such as **Formula estimate**, **Pressure Index · IPL profile**, **Approximate · from commentary**, and **Historical · before this match**. Use the supplied numbers and reasons to explain the match. Keep insight interactions within the score strip, Charts, Field and completed-innings Report.

## Visual direction, accessibility and interaction frames

Use an original GameSense identity. Anchor dark mode in charcoal/ink and use a clean cool-white light mode. Team colors come from this match’s palette. **GT** ink navy #1B2133 and gold #DBBE6E. **RCB** red #EC1C24 and charcoal #2B2A29. On dark backgrounds use a contrast-adjusted GT accent or gold outline plus a visible team code. Keep team, wicket and Pressure meanings visually distinguishable through text and marks. Use a neutral or restrained teal accent for the product and field geometry. Deliver a genuinely useful light and dark treatment.

Use a compact, precise sans serif such as Inter, with optional Barlow Semi Condensed for the scoreboard. Use tabular numerals. Make total and chase equation dominant, then key insights and chosen context, then supporting numbers. Favor over strips, tables, split bars, timelines and cricket plot geometry. Combine related information into panels with subtle borders and quiet dividers. Avoid rows of repeated statistic cards and empty decorative labels. Use the stadium photograph primarily on Venue and original typographic team marks in the match shell.

Pair color with shape, labels, direct series identification and patterns. Use a wicket cross on the Field ground, for example, alongside a textual outcome. Make chart and shot tooltips discoverable with touch and keyboard. Use semantic tables, sufficient contrast, visible focus, generous hit areas, accessible names for icons, and labelled state messages. For sheets show a clear close control, keyboard dismissal, focus containment and return focus to the source on close.

Use restrained, cricket-specific motion. Add the newest outcome chip with a short pulse, slide a fresh feed row in, and draw one new Field path from the crease. Let position, win split, and Pressure pointer move smoothly across new readings and avoid reanimating the entire chart. Use distinct break and result treatments. At high playback speeds favor legibility over motion. Honor reduced motion and preserve simple outcome cues in that mode.

Deliver desktop and mobile frames for every screen. Include at minimum toss/idle, opening pressure and boundary examples, playing and paused, the chase, innings break and report availability, completed replay and PNG share, loading and reconnecting states, Field zone/list/linked-shot states, missing/filtered-empty states, player-sheet and settings interactions, and permitted/denied/unsupported notification states. Design with progressive disclosure so supporting details remain within reach on a small viewport.

## Planned roadmap — context only

These items are outside this design deliverable. The current Report can carry its informational Coming later note as specified.

- Venue & Conditions follow-on for this final (PA.8–PA.19). Match pitch report with source/time, historical weather and replay-linked weather timeline, dew-risk interpretation, venue-specific boundary/orientation and wind visualization, deeper bowling trends by phase, venue phase benchmarks against the live replay, individual venue records, rule-based tactical insights and rain-risk indicator. Venue polish and replay/accuracy sign-off are also pending.
- Advanced analysis (A1–A3). Decision explainer, captain tendencies/plans, and shot or next-ball predictions with performance tracking. A4’s report and share image are already in the prototype.
- Multi-match Home and replay, durable full-MVP data infrastructure, external live feeds and deployment are outside the single-final scope.

Generate polished, connected GameSense design concepts with screens and interaction states grounded in the one match and the data above.
