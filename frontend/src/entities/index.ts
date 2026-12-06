// Friendly names for the generated API types. Regenerate api.ts with `npm run gen:api`.
// Never hand-write these shapes: they come from docs/api/openapi.yaml.
import type { components } from "./api";

type S = components["schemas"];

export type Team = S["TeamOut"];
export type InningsScore = S["InningsScoreOut"];
export type MatchSummary = S["MatchSummaryOut"];
export type MatchStatus = MatchSummary["status"];
export type LiveHeader = S["LiveHeaderOut"];
export type BatterNow = S["BatterNowOut"];
export type BowlerNow = S["BowlerNowOut"];
export type MatchInfo = S["MatchInfoOut"];
export type TeamSheet = S["TeamSheetOut"];
export type Player = S["PlayerOut"];
export type MatchDetail = S["MatchDetailOut"];

export type Ball = S["BallOut"];
export type Alert = S["AlertOut"];
export type OverEnd = S["OverEndOut"];
export type Balls = S["BallsOut"];

export type Scorecard = S["ScorecardOut"];
export type InningsScorecard = S["InningsScorecardOut"];
export type BattingRow = S["BattingRowOut"];
export type BowlingRow = S["BowlingRowOut"];
export type Extras = S["ExtrasOut"];
export type FallOfWicket = S["FallOfWicketOut"];
export type Partnership = S["PartnershipOut"];

export type Charts = S["ChartsOut"];
export type InningsChart = S["InningsChartOut"];
export type ChartPoint = S["ChartPointOut"];

export type Pressure = S["PressureOut"];
export type InningsPressure = S["InningsPressureOut"];
export type PressurePoint = S["PressurePointOut"];
export type PressureBand = S["PressureBandOut"];

export type WinProbability = S["WinProbabilityOut"];
export type WinPoint = S["WinPointOut"];
export type WinNow = S["WinNowOut"];
export type LiveInsights = S["LiveInsightsOut"];

export type FieldView = S["FieldViewOut"];
export type BoundaryDimensions = S["BoundaryDimensionsOut"];
export type FieldBall = S["FieldBallOut"];
export type FieldZone = S["FieldZoneOut"];
export type FieldPlayer = S["FieldPlayerOut"];
export type ZoneTotal = S["ZoneTotalOut"];

export type PlayerCard = S["PlayerCardOut"];
export type InningsReport = S["InningsReportOut"];
export type ReportPhase = S["ReportPhaseOut"];
export type TurningPoint = S["TurningPointOut"];
export type ReportZone = S["ReportZoneOut"];
export type Venue = S["VenueOut"];
export type PitchReport = S["PitchReportOut"];
export type Source = S["SourceOut"];
export type VenueHistory = S["VenueHistoryOut"];
export type BowlerTypeLine = S["BowlerTypeOut"];
export type Decisions = S["DecisionsOut"];
export type Decision = S["DecisionOut"];
export type DecisionBrief = S["DecisionBriefOut"];
export type DecisionFactor = S["DecisionFactorOut"];
export type DecisionContext = S["DecisionContextOut"];
export type DecisionZone = S["DecisionZoneOut"];
export type DecisionRole = Decision["role"];
export type DewImpact = S["DewImpactOut"];
export type DewPointInTime = S["DewPointInTimeOut"];
export type DewInningsSummary = S["DewInningsSummaryOut"];
export type DewFactor = S["DewFactorOut"];
export type DewTacticalNote = S["DewTacticalNoteOut"];
export type DewObservation = S["DewObservationOut"];
export type DewCheckedSource = S["DewCheckedSourceOut"];
export type DewMetadata = S["DewMetadataOut"];
export type PlayerBatting = S["PlayerBattingOut"];
export type PlayerBowling = S["PlayerBowlingOut"];
export type PlayerHistory = S["PlayerHistoryOut"];

export type ReplayStatus = S["ReplayStatusOut"];
export type ReplayCommand = S["ReplayCommand"];
export type ReplayAction = ReplayCommand["action"];

export type SnapshotMessage = S["SnapshotMessage"];
export type CorrectionMessage = S["CorrectionMessage"];
export type BallMessage = S["BallMessage"];
export type PressureMessage = S["PressureMessage"];
export type ReplayMessage = S["ReplayMessage"];
export type HeartbeatMessage = S["HeartbeatMessage"];
export type WsMessage =
  | SnapshotMessage
  | CorrectionMessage
  | BallMessage
  | PressureMessage
  | ReplayMessage
  | HeartbeatMessage;
