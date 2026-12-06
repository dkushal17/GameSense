import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import type { Pressure, PressurePoint } from "@/entities";
import { PressurePanel } from "@/features/pressure";
import { componentRows, pressureRows, withoutBand } from "@/features/pressure/PressurePanel";
import { ApiError, type RestClient } from "@/shared/api/rest";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";

import { GT, RCB, ballMessage, snapshot } from "./fixtures";

beforeAll(() => {
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});
beforeEach(() => useMatchStore.setState(initialMatchState));
afterEach(cleanup);

const BANDS = [
  { name: "Low", min: 0, max: 30 },
  { name: "Building", min: 31, max: 55 },
  { name: "High", min: 56, max: 75 },
  { name: "Extreme", min: 76, max: 100 },
];

function pt(legal: number, o: Partial<PressurePoint> = {}): PressurePoint {
  return {
    seq: legal, innings_no: 1, legal_ball: legal, overs: `${Math.floor(legal / 6)}.${legal % 6}`, pi: 20, band: "Low",
    d: 0.5, b: 0.25, r: 0, w: 0, dot_streak: 3, balls_since_boundary: 4, recent_wickets: 0,
    run_rate: 7.5, required_run_rate: null, par_run_rate: 8.5, wicket: false, reason: null, ...o,
  };
}

function pressure(o: Partial<Pressure> = {}): Pressure {
  return {
    match_id: "m1", last_seq: 14, config_version: "pressure_v2", profile: "IPL", bands: BANDS,
    innings: [
      { innings_no: 1, team: GT, latest_reason: "Pressure High: 3 dot balls in a row.", points: [pt(1), pt(2, { pi: 40, band: "Building" }), pt(3, { pi: 62, band: "High", wicket: true, reason: "Pressure High: a wicket." })] },
    ],
    ...o,
  };
}

function client(data: Pressure | (() => Pressure) | Error) {
  const getPressure = vi.fn(async () => {
    if (data instanceof Error) throw data;
    return typeof data === "function" ? data() : data;
  });
  return { getPressure, client: { getPressure } as unknown as RestClient };
}

const settle = () => act(async () => { await new Promise((r) => setTimeout(r, 5)); });

describe("PressurePanel (B8)", () => {
  it("shows the index now, its band and reason", async () => {
    render(<PressurePanel matchId="m1" client={client(pressure()).client} />);
    await settle();
    expect(screen.getByTestId("pressure-now").textContent).toBe("62High· after 0.3 overs3 dot balls in a row.");
    expect(screen.getByText("IPL profile")).toBeTruthy();
  });

  it("breaks the index into its four components", async () => {
    render(<PressurePanel matchId="m1" client={client(pressure()).client} />);
    await settle();
    const rows = screen.getAllByTestId("pressure-component");
    expect(rows.map((r) => r.dataset.key)).toEqual(["d", "b", "r", "w"]);
    expect(rows[0].textContent).toBe("Dot balls3 in a row · 50%");
    expect(screen.getByRole("meter", { name: "Boundary drought" }).getAttribute("aria-valuenow")).toBe("25");
    expect(rows[2].textContent).toContain("Run rate vs par7.50 vs par 8.50");
  });

  it("drops the band from the reason", () => {
    expect(withoutBand("Pressure Extreme: run rate 3.2 below par.")).toBe("Run rate 3.2 below par.");
    expect(withoutBand("runs flowing freely")).toBe("Runs flowing freely");
  });

  it("describes the chase rate and other components", () => {
    const rows = componentRows(pt(7, { required_run_rate: 9.25, run_rate: 6.1, r: 0.53, w: 0.67, recent_wickets: 2 }));
    expect(rows[2]).toEqual({ key: "r", label: "Required rate", value: 53, fact: "needs 9.25, going at 6.10" });
    expect(rows[3].fact).toBe("2 in the recent window");
    expect(componentRows(pt(1, { par_run_rate: null }))[2].fact).toBe("run rate 7.50");
  });

  it("plots every legal ball with wicket markers", async () => {
    render(<PressurePanel matchId="m1" client={client(pressure()).client} />);
    await settle();
    const chart = screen.getByTestId("pressure-chart");
    expect(chart.dataset.points).toBe("3");
    expect(chart.dataset.wickets).toBe("1");
    expect(pressureRows(pressure().innings[0]).map((r) => [r.over, r.pi, r.wicket])).toEqual([
      [0.17, 20, false],
      [0.33, 40, false],
      [0.5, 62, true],
    ]);
  });

  it("switches innings and defaults to the latest", async () => {
    const two = pressure({
      innings: [
        ...pressure().innings,
        { innings_no: 2, team: RCB, latest_reason: null, points: [pt(1, { innings_no: 2, pi: 81, band: "Extreme" })] },
      ],
    });
    render(<PressurePanel matchId="m1" client={client(two).client} />);
    await settle();
    expect(screen.getByTestId("pressure-now").textContent).toContain("81Extreme");
    fireEvent.click(screen.getByRole("tab", { name: /GT batting/ }));
    expect(screen.getByTestId("pressure-now").textContent).toContain("62High");
  });

  it("refreshes as balls arrive", async () => {
    vi.useFakeTimers();
    let pi = 20;
    const fake = client(() => pressure({ innings: [{ ...pressure().innings[0], points: [pt(1, { pi })] }] }));
    render(<PressurePanel matchId="m1" client={fake.client} />);
    act(() => useMatchStore.getState().receive(snapshot(1)));
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(screen.getByTestId("pressure-now").textContent).toContain("20Low");
    pi = 45;
    act(() => useMatchStore.getState().receive(ballMessage(2)));
    await act(async () => { await vi.advanceTimersByTimeAsync(700); });
    expect(fake.getPressure.mock.calls.length).toBeGreaterThanOrEqual(2);
    expect(screen.getByTestId("pressure-now").textContent).toContain("45");
    vi.useRealTimers();
  });

  it("shows empty, loading and error states", async () => {
    const { container } = render(<PressurePanel matchId="m1" client={client(pressure({ innings: [] })).client} />);
    expect(container.querySelector(".animate-pulse")).toBeTruthy();
    await settle();
    expect(screen.getByText("No Pressure Index yet")).toBeTruthy();
    cleanup();
    render(<PressurePanel matchId="m1" client={client(new ApiError(404, "match not found")).client} />);
    await settle();
    expect(screen.getByText("match not found")).toBeTruthy();
    cleanup();
    render(<PressurePanel matchId="m1" client={client(new Error("x")).client} />);
    await settle();
    expect(screen.getByText("Something went wrong.")).toBeTruthy();
  });

  it("toggles pressure breakdown and chart between batting and bowling teams", async () => {
    useMatchStore.setState({ ...initialMatchState, detail: snapshot(14).match });
    render(<PressurePanel matchId="m1" client={client(pressure()).client} />);
    await settle();

    const toggle = screen.getByTestId("pressure-team-toggle");
    expect(toggle.textContent).toContain("On GT");
    expect(screen.getByTestId("pressure-now").textContent).toContain("62High");
    expect(screen.getByTestId("pressure-now").textContent).toContain("on GT");
    expect(screen.getAllByTestId("pressure-component").map((el) => el.textContent)).toEqual([
      expect.stringContaining("Dot balls"),
      expect.stringContaining("Boundary drought"),
      expect.stringContaining("Run rate vs par"),
      expect.stringContaining("Recent wickets"),
    ]);

    fireEvent.click(toggle);
    expect(toggle.textContent).toContain("On RCB");
    expect(screen.getByTestId("pressure-now").textContent).toContain("38Building");
    expect(screen.getByTestId("pressure-now").textContent).toContain("on RCB");
    const flippedRows = screen.getAllByTestId("pressure-component").map((el) => el.textContent ?? "");
    expect(flippedRows[0]).toContain("Scoring flow");
    expect(flippedRows[0]).toContain("50%");
    expect(flippedRows[1]).toContain("Boundaries conceded");
    expect(flippedRows[1]).toContain("75%");
    expect(flippedRows[2]).toContain("Rate vs par");
    expect(flippedRows[2]).toContain("100%");
    expect(flippedRows[3]).toContain("Wicket drought");
    expect(flippedRows[3]).toContain("100%");
    expect(screen.getByTestId("pressure-chart").getAttribute("data-points")).toBe("3");
  });
});
