import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { backoffDelay, connectMatchSocket, type ConnectionState } from "@/shared/api/ws";

import { FakeSocket } from "./fakeSocket";

describe("backoffDelay", () => {
  it("doubles up to the cap", () => {
    expect([0, 1, 2, 3, 4, 5].map((n) => backoffDelay(n, 500, 10_000))).toEqual([
      500, 1000, 2000, 4000, 8000, 10_000,
    ]);
    expect(backoffDelay(-1, 500, 10_000)).toBe(500);
  });
});

describe("connectMatchSocket", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    FakeSocket.instances = [];
  });
  afterEach(() => vi.useRealTimers());

  function connect() {
    const states: ConnectionState[] = [];
    const messages: unknown[] = [];
    const conn = connectMatchSocket(
      "m1",
      { onMessage: (m) => messages.push(m), onState: (s) => states.push(s) },
      { url: "ws://test/ws/matches/m1", createSocket: FakeSocket.create, backoffBaseMs: 100, backoffMaxMs: 400, staleAfterMs: 1000 },
    );
    return { conn, states, messages };
  }

  it("delivers parsed messages and reports state", () => {
    const { states, messages } = connect();
    FakeSocket.last.open();
    FakeSocket.last.send({ type: "heartbeat", last_seq: 0 });
    FakeSocket.last.send("not json");
    expect(states).toEqual(["connecting", "open"]);
    expect(messages).toEqual([{ type: "heartbeat", last_seq: 0 }]);
  });

  it("reconnects with exponential backoff and resets after success", () => {
    const { states } = connect();
    FakeSocket.last.close(); // attempt 0 fails
    expect(states.at(-1)).toBe("reconnecting");
    vi.advanceTimersByTime(99);
    expect(FakeSocket.instances).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(FakeSocket.instances).toHaveLength(2);
    FakeSocket.last.error(); // second failure waits 200 ms
    vi.advanceTimersByTime(199);
    expect(FakeSocket.instances).toHaveLength(2);
    vi.advanceTimersByTime(1);
    expect(FakeSocket.instances).toHaveLength(3);
    FakeSocket.last.open();
    expect(states.at(-1)).toBe("open");
    FakeSocket.last.close(); // after success, back to base delay
    vi.advanceTimersByTime(100);
    expect(FakeSocket.instances).toHaveLength(4);
  });

  it("treats a silent connection as dropped", () => {
    connect();
    FakeSocket.last.open();
    vi.advanceTimersByTime(999);
    FakeSocket.last.send({ type: "heartbeat", last_seq: 0 }); // re-arms the watchdog
    vi.advanceTimersByTime(999);
    expect(FakeSocket.last.closed).toBe(false);
    vi.advanceTimersByTime(1);
    expect(FakeSocket.instances[0].closed).toBe(true);
    vi.advanceTimersByTime(100);
    expect(FakeSocket.instances).toHaveLength(2);
  });

  it("stops for good when closed by the caller", () => {
    const { conn, states } = connect();
    FakeSocket.last.open();
    conn.close();
    vi.advanceTimersByTime(5000);
    expect(FakeSocket.instances).toHaveLength(1);
    expect(states.at(-1)).toBe("closed");
  });

  it("can be closed while waiting to reconnect", () => {
    const { conn } = connect();
    FakeSocket.last.close();
    conn.close();
    vi.advanceTimersByTime(5000);
    expect(FakeSocket.instances).toHaveLength(1);
  });
});
