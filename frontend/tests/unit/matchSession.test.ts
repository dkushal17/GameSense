import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, type RestClient } from "@/shared/api/rest";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";
import { startMatchSession } from "@/stores/matchSession";

import { FakeSocket } from "./fakeSocket";
import { ball, ballMessage, ballsSince, correction, detail, snapshot } from "./fixtures";

function fakeClient(overrides: Partial<RestClient> = {}): RestClient {
  return {
    getMatches: vi.fn(),
    getMatch: vi.fn(async () => detail(5)),
    getScorecard: vi.fn(async () => ({ match_id: "m1", last_seq: 5, innings: [] })),
    getCharts: vi.fn(async () => ({ match_id: "m1", last_seq: 5, innings: [] })),
    getBalls: vi.fn(async (_id: string, since = 0) => ballsSince(since, 5)),
    getReplay: vi.fn(),
    sendReplay: vi.fn(),
    ...overrides,
  } as RestClient;
}

const socket = { url: "ws://test", createSocket: FakeSocket.create, staleAfterMs: 60_000 };

describe("startMatchSession", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    FakeSocket.instances = [];
    useMatchStore.setState(initialMatchState);
  });
  afterEach(() => vi.useRealTimers());

  it("streams balls into the store and refreshes derived views", async () => {
    const client = fakeClient();
    const stop = startMatchSession("m1", { client, socket, refreshMs: 50 });
    expect(useMatchStore.getState().matchId).toBe("m1");
    FakeSocket.last.open();
    expect(useMatchStore.getState().connection).toBe("open");
    FakeSocket.last.send(snapshot(2));
    FakeSocket.last.send(ballMessage(3));
    expect(useMatchStore.getState().lastSeq).toBe(3);
    await vi.advanceTimersByTimeAsync(60);
    expect(client.getScorecard).toHaveBeenCalledTimes(1);
    expect(useMatchStore.getState().scorecard?.last_seq).toBe(5);
    expect(useMatchStore.getState().charts).not.toBeNull();
    stop();
    expect(FakeSocket.last.closed).toBe(true);
  });

  it("fetches missed balls over REST when a seq gap appears", async () => {
    const client = fakeClient();
    const stop = startMatchSession("m1", { client, socket, refreshMs: 50 });
    FakeSocket.last.open();
    FakeSocket.last.send(snapshot(2));
    FakeSocket.last.send(ballMessage(5)); // 3 and 4 were missed
    await vi.advanceTimersByTimeAsync(0);
    expect(client.getBalls).toHaveBeenCalledWith("m1", 2);
    const state = useMatchStore.getState();
    expect(state.balls.map((b) => b.seq)).toEqual([1, 2, 3, 4, 5]);
    expect(state.needsResync).toBe(false);
    stop();
  });

  it("reports API errors", async () => {
    const client = fakeClient({
      getScorecard: vi.fn(async () => {
        throw new ApiError(500, "scorecard exploded");
      }),
      getBalls: vi.fn(async () => {
        throw new Error("network");
      }),
    });
    const stop = startMatchSession("m1", { client, socket, refreshMs: 10 });
    FakeSocket.last.open();
    FakeSocket.last.send(snapshot(1));
    await vi.advanceTimersByTimeAsync(20);
    expect(useMatchStore.getState().error).toBe("scorecard exploded");
    FakeSocket.last.send(ballMessage(4));
    await vi.advanceTimersByTimeAsync(0);
    expect(useMatchStore.getState().error).toBe("Something went wrong.");
    stop();
  });

  it("refetches once more when balls arrive while a refresh is in flight", async () => {
    let calls = 0;
    const client = fakeClient({
      getScorecard: vi.fn(async () => {
        calls += 1;
        const seq = calls === 1 ? 2 : 3;
        if (calls === 1) await new Promise((r) => setTimeout(r, 100)); // slow first response
        return { match_id: "m1", last_seq: seq, innings: [] };
      }),
    });
    const stop = startMatchSession("m1", { client, socket, refreshMs: 10 });
    FakeSocket.last.open();
    FakeSocket.last.send(snapshot(2));
    await vi.advanceTimersByTimeAsync(20); // first refresh is now in flight
    FakeSocket.last.send(ballMessage(3));
    await vi.advanceTimersByTimeAsync(200);
    expect(client.getScorecard).toHaveBeenCalledTimes(2);
    expect(useMatchStore.getState().scorecard?.last_seq).toBe(3); // newest data wins
    stop();
  });

  it("does not refetch when nothing changed", async () => {
    const client = fakeClient();
    const stop = startMatchSession("m1", { client, socket, refreshMs: 10 });
    FakeSocket.last.open();
    FakeSocket.last.send(snapshot(2));
    await vi.advanceTimersByTimeAsync(20);
    FakeSocket.last.send({ type: "replay", replay: { state: "paused", speed: 10, position: 2, total: 9, seconds_per_ball: 4 } });
    await vi.advanceTimersByTimeAsync(20);
    expect(client.getScorecard).toHaveBeenCalledTimes(1);
    stop();
  });

  it("a correction replaces the ball in place and refreshes scorecard and charts (PT.47)", async () => {
    const client = fakeClient();
    const stop = startMatchSession("m1", { client, socket, refreshMs: 10 });
    FakeSocket.last.open();
    FakeSocket.last.send(snapshot(3));
    await vi.advanceTimersByTimeAsync(20);
    expect(client.getScorecard).toHaveBeenCalledTimes(1);

    const amended = [ball(1), ball(2, { runs: 4, chip: "4", is_four: true }), ball(3)];
    FakeSocket.last.send(correction(4, amended));
    FakeSocket.last.send(correction(4, amended)); // the same correction twice
    const state = useMatchStore.getState();
    expect(state.balls.map((b) => [b.seq, b.runs])).toEqual([[1, 1], [2, 4], [3, 1]]);
    expect(state.latest).toBeNull(); // a correction never pops up as a new ball
    await vi.advanceTimersByTimeAsync(20);
    expect(client.getScorecard).toHaveBeenCalledTimes(2);
    expect(client.getCharts).toHaveBeenCalledTimes(2);

    FakeSocket.last.send(ballMessage(5)); // live balls continue after it
    expect(useMatchStore.getState().balls.map((b) => b.seq)).toEqual([1, 2, 3, 5]);
    stop();
  });
});
