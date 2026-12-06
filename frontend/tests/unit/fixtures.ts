import type {
  Ball,
  BallMessage,
  Balls,
  CorrectionMessage,
  LiveHeader,
  MatchDetail,
  ReplayStatus,
  SnapshotMessage,
  Team,
} from "@/entities";

export const GT: Team = { id: "t1", name: "Gujarat Titans", short_name: "GT" };
export const RCB: Team = { id: "t2", name: "Royal Challengers Bengaluru", short_name: "RCB" };

export function replay(overrides: Partial<ReplayStatus> = {}): ReplayStatus {
  return { state: "playing", speed: 10, position: 0, total: 233, seconds_per_ball: 4, ...overrides };
}

export function ball(seq: number, overrides: Partial<Ball> = {}): Ball {
  return {
    seq,
    innings_no: 1,
    over_no: 0,
    label: `0.${seq}`,
    bowler: "B Kumar",
    batter: "Shubman Gill",
    bowler_id: "b1",
    batter_id: "p1",
    chip: "1",
    runs: 1,
    is_four: false,
    is_six: false,
    is_wicket: false,
    is_extra: false,
    text: "B Kumar to Shubman Gill, 1 run",
    score: `${seq}/0`,
    end_of_over: null,
    alerts: [],
    placed: false,
    ...overrides,
  };
}

export function header(overrides: Partial<LiveHeader> = {}): LiveHeader {
  return {
    innings_no: 1,
    batting_team: GT,
    bowling_team: RCB,
    runs: 42,
    wickets: 1,
    overs: "5.2",
    current_run_rate: "7.88",
    target: null,
    runs_needed: null,
    balls_left: null,
    required_run_rate: null,
    batters: [
      { id: "p1", name: "Shubman Gill", runs: 20, balls: 15, fours: 2, sixes: 1, on_strike: true },
      { id: "p2", name: "JC Buttler", runs: 12, balls: 9, fours: 1, sixes: 0, on_strike: false },
    ],
    bowler: {
      id: "b1",
      name: "B Kumar",
      overs: "2.2",
      maidens: 0,
      runs: 18,
      wickets: 1,
      economy: "7.71",
    },
    this_over: ["1", "•", "4"],
    partnership: { runs: 25, balls: 18 },
    first_innings: null,
    ...overrides,
  };
}

export function detail(lastSeq: number, overrides: Partial<MatchDetail> = {}): MatchDetail {
  return {
    summary: {
      id: "m1",
      series_name: "Indian Premier League, Final",
      status: "live",
      status_text: "Royal Challengers Bengaluru won the toss and chose to field",
      home: GT,
      away: RCB,
      scores: [],
      venue: "Narendra Modi Stadium, Ahmedabad",
      start_date: "2026-05-31",
    },
    header: header(),
    info: {
      venue: "Narendra Modi Stadium, Ahmedabad",
      city: "Ahmedabad",
      start_time: "2026-05-31T12:00:00+00:00",
      start_time_known: false,
      toss: "Royal Challengers Bengaluru won the toss and chose to field",
      umpires: ["Nitin Menon"],
      result: null,
      teams: [],
    },
    last_seq: lastSeq,
    ...overrides,
  };
}

export function ballMessage(seq: number): BallMessage {
  return { type: "ball", seq, ball: ball(seq), match: detail(seq), replay: replay({ position: seq }) };
}

export function snapshot(lastSeq: number): SnapshotMessage {
  const balls = Array.from({ length: lastSeq }, (_, i) => ball(i + 1));
  return { type: "snapshot", last_seq: lastSeq, match: detail(lastSeq), balls, replay: replay() };
}

export function correction(lastSeq: number, balls: Ball[]): CorrectionMessage {
  return { type: "correction", last_seq: lastSeq, match: detail(lastSeq), balls, replay: replay() };
}

export function ballsSince(since: number, last: number): Balls {
  const balls = Array.from({ length: last - since }, (_, i) => ball(since + i + 1));
  return { match_id: "m1", last_seq: last, balls };
}
