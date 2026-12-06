import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it } from "vitest";

import type { Charts } from "@/entities";
import { MatchCharts, MatchChartsView, overRows, wormRows } from "@/features/charts";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";

import { GT, RCB } from "./fixtures";

afterEach(cleanup);

beforeAll(() => {
  // Recharts' ResponsiveContainer needs ResizeObserver, which jsdom lacks.
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});

const point = (over: number, runs: number, cum: number, wickets = 0, rrr: number | null = null) => ({
  over,
  runs,
  wickets,
  cumulative_runs: cum,
  cumulative_wickets: wickets,
  run_rate: cum / over,
  required_run_rate: rrr,
});

const charts: Charts = {
  match_id: "m1",
  last_seq: 30,
  innings: [
    { innings_no: 1, team: GT, points: [point(1, 8, 8), point(2, 12, 20, 1), point(3, 6, 26, 2)] },
    { innings_no: 2, team: RCB, points: [point(1, 10, 10, 0, 8.0)] },
  ],
};

describe("chart series", () => {
  it("lines up both innings by over and pads to 20 overs", () => {
    const rows = overRows(charts);
    expect(rows).toHaveLength(20);
    expect(rows[0]).toMatchObject({ over: 1, runs1: 8, runs2: 10, total1: 8, total2: 10, rrr2: 8 });
    expect(rows[1]).toMatchObject({ over: 2, runs1: 12, runs2: null, wkts1: 1, total2: null });
    expect(rows[2].wkts1).toBe(2);
    expect(rows[19]).toMatchObject({ runs1: null, runs2: null, wkts1: 0 });
  });

  it("starts the worm at the origin", () => {
    const worm = wormRows(overRows(charts), 2);
    expect(worm[0]).toEqual({ over: 0, total1: 0, total2: 0, wkts1: 0, wkts2: 0 });
    expect(wormRows(overRows({ ...charts, innings: [charts.innings[0]] }), 1)[0].total2).toBeNull();
  });

  it("extends past 20 overs if ever needed", () => {
    const long = { ...charts, innings: [{ ...charts.innings[0], points: [point(21, 1, 1)] }] };
    expect(overRows(long)).toHaveLength(21);
  });
});

describe("MatchChartsView", () => {
  it("renders the three chart cards with live data", () => {
    render(<MatchChartsView charts={charts} />);
    expect(screen.getByTestId("charts")).toBeTruthy();
    expect(screen.getByText("Manhattan · runs per over")).toBeTruthy();
    expect(screen.getByText("Worm · cumulative runs")).toBeTruthy();
    expect(screen.getByText("Run rate")).toBeTruthy();
  });

  it("renders a single innings and the empty state", () => {
    const { unmount } = render(<MatchChartsView charts={{ ...charts, innings: [charts.innings[0]] }} />);
    expect(screen.getByTestId("charts")).toBeTruthy();
    unmount();
    render(<MatchChartsView charts={{ ...charts, innings: [] }} />);
    expect(screen.getByText("No overs bowled yet")).toBeTruthy();
  });

  it("shows a skeleton until charts arrive", () => {
    useMatchStore.setState(initialMatchState);
    render(<MatchCharts />);
    expect(document.querySelector("[aria-busy='true']")).toBeTruthy();
  });
});
