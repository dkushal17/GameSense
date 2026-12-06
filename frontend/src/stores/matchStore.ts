import { create } from "zustand";

import type {
  Ball,
  BallMessage,
  Balls,
  Charts,
  CorrectionMessage,
  MatchDetail,
  ReplayStatus,
  Scorecard,
  SnapshotMessage,
  WsMessage,
} from "@/entities";
import type { ConnectionState } from "@/shared/api/ws";

export interface MatchState {
  matchId: string | null;
  detail: MatchDetail | null;
  /** Deliveries in ascending `seq` order. */
  balls: Ball[];
  lastSeq: number;
  replay: ReplayStatus | null;
  scorecard: Scorecard | null;
  charts: Charts | null;
  connection: ConnectionState;
  /** A `seq` gap was seen: missed balls must be fetched over REST before continuing. */
  needsResync: boolean;
  /** The most recent live ball (drives arrival animations). */
  latest: Ball | null;
  error: string | null;
  /** Innings picked on the Scorecard tab; `null` follows the latest innings. */
  selectedInnings: number | null;
  /** Team whose pressure perspective is shown (`null` follows the batting side). */
  pressureTeamId: string | null;
}

export const initialMatchState: MatchState = {
  matchId: null,
  detail: null,
  balls: [],
  lastSeq: 0,
  replay: null,
  scorecard: null,
  charts: null,
  connection: "closed",
  needsResync: false,
  latest: null,
  error: null,
  selectedInnings: null,
  pressureTeamId: null,
};

// --- pure reducers -------------------------------------------------------------------

function replaceAuthoritative(
  state: MatchState,
  msg: SnapshotMessage | CorrectionMessage,
): MatchState {
  return {
    ...state,
    detail: msg.match,
    balls: [...msg.balls].sort((a, b) => a.seq - b.seq),
    lastSeq: msg.last_seq,
    replay: msg.replay,
    needsResync: false,
    latest: null,
    error: null,
  };
}

export function applySnapshot(state: MatchState, msg: SnapshotMessage): MatchState {
  return replaceAuthoritative(state, msg);
}

/** Apply an amended match state idempotently, ignoring stale or duplicate corrections. */
export function applyCorrection(state: MatchState, msg: CorrectionMessage): MatchState {
  if (msg.last_seq <= state.lastSeq) return state;
  return replaceAuthoritative(state, msg);
}

/** Apply a live ball idempotently and strictly in `seq` order. */
export function applyBall(state: MatchState, msg: BallMessage): MatchState {
  if (msg.seq <= state.lastSeq) return state; // duplicate or already resynced
  if (msg.seq !== state.lastSeq + 1 || state.needsResync) {
    return { ...state, needsResync: true, replay: msg.replay };
  }
  return {
    ...state,
    balls: [...state.balls, msg.ball],
    detail: msg.match,
    lastSeq: msg.seq,
    replay: msg.replay,
    latest: msg.ball,
  };
}

/** Merge balls fetched with `/balls?since_seq=` after a gap. */
export function applyResync(state: MatchState, missed: Balls, detail: MatchDetail): MatchState {
  const known = new Set(state.balls.map((b) => b.seq));
  const merged = [...state.balls, ...missed.balls.filter((b) => !known.has(b.seq))].sort(
    (a, b) => a.seq - b.seq,
  );
  return {
    ...state,
    balls: merged,
    detail,
    lastSeq: Math.max(state.lastSeq, missed.last_seq),
    needsResync: false,
  };
}

export function applyMessage(state: MatchState, msg: WsMessage): MatchState {
  switch (msg.type) {
    case "snapshot":
      return applySnapshot(state, msg);
    case "correction":
      return applyCorrection(state, msg);
    case "ball":
      return applyBall(state, msg);
    case "pressure":
      return state; // the header reads pressure from each ball's match detail (ADR 0007)
    case "replay":
      return { ...state, replay: msg.replay };
    case "heartbeat":
      return msg.last_seq > state.lastSeq ? { ...state, needsResync: true } : state;
  }
}

// --- store ---------------------------------------------------------------------------

export interface MatchActions {
  start: (matchId: string) => void;
  receive: (msg: WsMessage) => void;
  resync: (missed: Balls, detail: MatchDetail) => void;
  setConnection: (connection: ConnectionState) => void;
  setDerived: (derived: { scorecard?: Scorecard; charts?: Charts }) => void;
  setReplay: (replay: ReplayStatus) => void;
  setError: (error: string | null) => void;
  selectInnings: (inningsNo: number | null) => void;
  setPressureTeam: (teamId: string | null) => void;
}

export type MatchStore = MatchState & MatchActions;

export const useMatchStore = create<MatchStore>()((set) => ({
  ...initialMatchState,
  start: (matchId) => set({ ...initialMatchState, matchId, connection: "connecting" }),
  receive: (msg) => set((s) => applyMessage(s, msg)),
  resync: (missed, detail) => set((s) => applyResync(s, missed, detail)),
  setConnection: (connection) => set({ connection }),
  setDerived: (derived) => set(derived),
  setReplay: (replay) => set({ replay }),
  setError: (error) => set({ error }),
  selectInnings: (selectedInnings) => set({ selectedInnings }),
  setPressureTeam: (pressureTeamId) => set({ pressureTeamId }),
}));

/** The innings to show: the user's pick if it exists, otherwise the latest one. */
export function pickInnings<T extends { innings_no: number }>(innings: T[], selected: number | null): T | null {
  return innings.find((i) => i.innings_no === selected) ?? innings.at(-1) ?? null;
}
