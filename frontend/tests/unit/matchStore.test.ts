import { beforeEach, describe, expect, it } from "vitest";

import {
  applyBall,
  applyCorrection,
  applyMessage,
  applyResync,
  applySnapshot,
  initialMatchState,
  useMatchStore,
} from "@/stores/matchStore";

import { ball, ballMessage, ballsSince, correction, detail, replay, snapshot } from "./fixtures";

describe("match store reducers", () => {
  it("applies a snapshot as the full authoritative state", () => {
    const s = applySnapshot(
      { ...initialMatchState, needsResync: true },
      snapshot(3),
    );
    expect(s.lastSeq).toBe(3);
    expect(s.balls.map((b) => b.seq)).toEqual([1, 2, 3]);
    expect(s.needsResync).toBe(false);
    expect(s.detail?.last_seq).toBe(3);
  });

  it("sorts snapshot balls by seq", () => {
    const msg = snapshot(3);
    msg.balls.reverse();
    expect(
      applySnapshot(initialMatchState, msg).balls.map((b) => b.seq),
    ).toEqual([1, 2, 3]);
  });

  it("appends the next ball in order", () => {
    const s = applyBall(
      applySnapshot(initialMatchState, snapshot(2)),
      ballMessage(3),
    );
    expect(s.lastSeq).toBe(3);
    expect(s.balls.map((b) => b.seq)).toEqual([1, 2, 3]);
    expect(s.latest?.seq).toBe(3);
    expect(s.replay?.position).toBe(3);
  });

  it("ignores duplicate and already-applied seq", () => {
    const base = applySnapshot(initialMatchState, snapshot(3));
    expect(applyBall(base, ballMessage(3))).toBe(base);
    expect(applyBall(base, ballMessage(1))).toBe(base);
  });

  it("flags a resync on a seq gap without applying the ball", () => {
    const base = applySnapshot(initialMatchState, snapshot(2));
    const s = applyBall(base, ballMessage(5));
    expect(s.needsResync).toBe(true);
    expect(s.lastSeq).toBe(2);
    expect(s.balls).toHaveLength(2);
  });

  it("keeps waiting for resync even if the next contiguous ball arrives", () => {
    const gap = applyBall(
      applySnapshot(initialMatchState, snapshot(2)),
      ballMessage(5),
    );
    const s = applyBall(gap, ballMessage(3));
    expect(s.needsResync).toBe(true);
    expect(s.lastSeq).toBe(2);
  });

  it("merges missed balls on resync without duplicates", () => {
    const gap = applyBall(
      applySnapshot(initialMatchState, snapshot(2)),
      ballMessage(5),
    );
    const s = applyResync(gap, ballsSince(1, 5), detail(5));
    expect(s.balls.map((b) => b.seq)).toEqual([1, 2, 3, 4, 5]);
    expect(s.lastSeq).toBe(5);
    expect(s.needsResync).toBe(false);
    expect(s.detail?.last_seq).toBe(5);
  });

  it("replaces corrected balls in place and ignores duplicate or stale corrections", () => {
    const base = applySnapshot(initialMatchState, snapshot(3));
    const amended = [ball(1, { runs: 4, chip: "4", is_four: true }), ball(2), ball(3)];
    const updated = applyMessage(base, correction(4, amended));
    expect(updated.lastSeq).toBe(4);
    expect(updated.balls.map((b) => [b.seq, b.runs])).toEqual([
      [1, 4],
      [2, 1],
      [3, 1],
    ]);
    expect(updated.latest).toBeNull();
    expect(applyCorrection(updated, correction(4, amended))).toBe(updated);
    expect(applyCorrection(updated, correction(3, amended))).toBe(updated);
  });

  it("handles replay and heartbeat messages", () => {
    const base = applySnapshot(initialMatchState, snapshot(2));
    expect(
      applyMessage(base, {
        type: "replay",
        replay: replay({ state: "paused" }),
      }).replay?.state,
    ).toBe("paused");
    expect(applyMessage(base, { type: "heartbeat", last_seq: 2 })).toBe(base);
    expect(
      applyMessage(base, { type: "heartbeat", last_seq: 4 }).needsResync,
    ).toBe(true);
    expect(applyMessage(base, ballMessage(3)).lastSeq).toBe(3);
    expect(applyMessage(initialMatchState, snapshot(1)).lastSeq).toBe(1);
  });
});

describe("useMatchStore", () => {
  beforeEach(() => useMatchStore.setState(initialMatchState));

  it("runs actions through the reducers", () => {
    const store = useMatchStore.getState();
    store.start("m1");
    expect(useMatchStore.getState()).toMatchObject({
      matchId: "m1",
      connection: "connecting",
    });
    store.receive(snapshot(1));
    store.receive(ballMessage(2));
    expect(useMatchStore.getState().lastSeq).toBe(2);
    store.receive(ballMessage(4));
    store.resync(ballsSince(2, 4), detail(4));
    expect(useMatchStore.getState().balls).toHaveLength(4);
    store.setConnection("open");
    store.setReplay(replay({ state: "finished" }));
    store.setError("boom");
    store.setDerived({
      scorecard: { match_id: "m1", last_seq: 4, innings: [] },
    });
    expect(useMatchStore.getState()).toMatchObject({
      connection: "open",
      error: "boom",
      replay: { state: "finished" },
      scorecard: { last_seq: 4 },
    });
  });
});

describe("pressure messages", () => {
  it("are ignored: the header reads pressure from each ball's match detail", () => {
    const state = { ...initialMatchState, lastSeq: 3 };
    const point = {
      seq: 3,
      innings_no: 1,
      legal_ball: 3,
      overs: "0.3",
      pi: 40,
      band: "Building",
      d: 0,
      b: 0,
      r: 1,
      w: 0,
      dot_streak: 0,
      balls_since_boundary: 0,
      recent_wickets: 0,
      run_rate: 6,
      required_run_rate: null,
      par_run_rate: 8,
      wicket: false,
      reason: null,
    };
    expect(applyMessage(state, { type: "pressure", seq: 3, point })).toBe(
      state,
    );
  });

  it("stores and resets the selected pressure team perspective", () => {
    useMatchStore.setState(initialMatchState);
    expect(useMatchStore.getState().pressureTeamId).toBeNull();
    useMatchStore.getState().setPressureTeam("rcb");
    expect(useMatchStore.getState().pressureTeamId).toBe("rcb");
    useMatchStore.getState().setPressureTeam("gt");
    expect(useMatchStore.getState().pressureTeamId).toBe("gt");
    useMatchStore.getState().start("m2");
    expect(useMatchStore.getState().pressureTeamId).toBeNull();
  });
});
