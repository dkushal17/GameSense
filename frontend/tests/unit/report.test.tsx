import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import type { InningsReport } from "@/entities";
import { InningsReportPanel, InningsReportView } from "@/features/report";
import { phaseLabel, swingText } from "@/features/report/InningsReport";
import { type ShareDeps, cardContent, drawCard, fileName, shareReport } from "@/features/report/shareCard";
import { ApiError, type RestClient } from "@/shared/api/rest";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

import { GT, RCB, ballMessage, snapshot } from "./fixtures";

beforeAll(() => {
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver;
});
beforeEach(() => {
  useMatchStore.setState(initialMatchState);
  usePlayerCard.getState().close();
});
afterEach(cleanup);

const BANDS = [
  { name: "Low", min: 0, max: 39 },
  { name: "Medium", min: 40, max: 59 },
  { name: "High", min: 60, max: 79 },
  { name: "Extreme", min: 80, max: 100 },
];

function report(o: Partial<InningsReport> = {}): InningsReport {
  return {
    match_id: "m1",
    last_seq: 130,
    config_version: "report_v1",
    innings_no: 1,
    ready_innings: [1],
    summary: { batting_team: GT, bowling_team: RCB, runs: 155, wickets: 8, overs: "20.0", run_rate: "7.75", extras: 5, outcome: "Target 156" },
    phases: [
      { name: "powerplay", first_over: 1, last_over: 6, runs: 45, wickets: 2, overs: "6.0", run_rate: "7.50", dot_pct: 53, fours: 8, sixes: 0 },
      { name: "middle", first_over: 7, last_over: 15, runs: 60, wickets: 3, overs: "9.0", run_rate: "6.67", dot_pct: 24, fours: 2, sixes: 2 },
      { name: "death", first_over: 16, last_over: 20, runs: 0, wickets: 0, overs: "0.0", run_rate: null, dot_pct: null, fours: 0, sixes: 0 },
    ],
    pressure: {
      bands: BANDS,
      points: [
        { legal_ball: 1, overs: "0.1", pi: 20, band: "Low", wicket: false },
        { legal_ball: 2, overs: "0.2", pi: 91, band: "Extreme", wicket: true },
      ],
      peak: {
        seq: 2, innings_no: 1, legal_ball: 2, overs: "0.2", pi: 91, band: "Extreme", d: 1, b: 1, r: 1, w: 1, dot_streak: 2,
        balls_since_boundary: 2, recent_wickets: 1, run_rate: 0, required_run_rate: null, par_run_rate: 8, wicket: true, reason: null,
      },
      high_bands: ["High", "Extreme"],
      high_pct: 50,
    },
    turning_points: [
      {
        seq: 14, label: "2.2", text: "Hazlewood to Gill, OUT.", score: "22/1", batter: "Shubman Gill", batter_id: "p1",
        bowler: "JR Hazlewood", bowler_id: "b2", placed: true, before_pct: 52.3, after_pct: 43.7, change_pct: -8.6,
      },
      {
        seq: 120, label: "19.1", text: "Rasikh to Rashid, SIX.", score: "150/7", batter: "Rashid Khan", batter_id: "p9",
        bowler: "Rasikh Salam", bowler_id: "b5", placed: false, before_pct: 30, after_pct: 32, change_pct: 2,
      },
    ],
    top_batters: [
      { id: "p4", name: "Washington Sundar", dismissal: "not out", is_out: false, runs: 50, balls: 37, fours: 3, sixes: 2, strike_rate: "135.14" },
    ],
    top_bowlers: [
      { id: "b5", name: "Rasikh Salam", overs: "4.0", maidens: 0, runs: 27, wickets: 3, economy: "6.75", dots: 10, wides: 0, noballs: 0 },
    ],
    best_partnership: {
      wicket_number: 4, runs: 29, balls: 22, run_rate: "7.90", extras: 1, is_unbroken: false,
      batter_a: { id: "p5", name: "N Sindhu", runs: 15, balls: 12, share_pct: 52 },
      batter_b: { id: "p6", name: "JC Buttler", runs: 13, balls: 10, share_pct: 48 },
    },
    has_placement: true,
    top_zones: [
      { zone: 4, name: "Cover", runs: 29, balls: 12, boundaries: 1, runs_pct: 25 },
      { zone: 16, name: "Long-on", runs: 15, balls: 4, boundaries: 2, runs_pct: 13 },
    ],
    coming_later: ["Top decisions explained (A1)", "The captain's plan (A2)", "Predictions (A3)"],
    ...o,
  };
}

describe("InningsReportView (PA.4)", () => {
  it("shows the summary and outcome", () => {
    render(<InningsReportView report={report()} matchId="m1" />);
    const summary = screen.getByTestId("report-summary");
    expect(summary.textContent).toContain("1st innings report");
    expect(summary.textContent).toContain("155/8");
    expect(summary.textContent).toContain("(20.0 ov · RR 7.75 · extras 5)");
    expect(screen.getByTestId("report-outcome").textContent).toBe("Target 156");
  });

  it("lists the phases, with one not reached", () => {
    render(<InningsReportView report={report()} matchId="m1" />);
    const rows = screen.getAllByTestId("report-phase");
    expect(rows.map((r) => r.dataset.phase)).toEqual(["powerplay", "middle", "death"]);
    expect(rows[0].textContent).toBe("Powerplayovers 1–64527.5053%8/0");
    expect(rows[2].textContent).toContain("Not reached");
    expect(phaseLabel({ name: "middle", first_over: 7, last_over: 15 })).toBe("Middle overs (7–15)");
    expect(phaseLabel({ name: "super", first_over: 1, last_over: 1 })).toBe("super (1–1)");
  });

  it("shows the pressure peak, the share in high bands and the curve", () => {
    render(<InningsReportView report={report()} matchId="m1" />);
    expect(screen.getByTestId("report-pressure-facts").textContent).toBe(
      "Peak 91 (Extreme) after 0.2 overs · 50% of balls in High or Extreme",
    );
    expect(screen.getByTestId("report-pressure-chart").dataset.points).toBe("2");
    cleanup();
    const none = report();
    none.pressure = { ...none.pressure, points: [], peak: null, high_pct: null };
    render(<InningsReportView report={none} matchId="m1" />);
    expect(screen.queryByTestId("report-pressure")).toBeNull();
  });

  it("lists turning points with the swing, a Field link when placed, and player names", () => {
    render(<InningsReportView report={report()} matchId="m1" />);
    const points = screen.getAllByTestId("turning-point");
    expect(points.map((p) => p.dataset.seq)).toEqual(["14", "120"]);
    expect(screen.getAllByTestId("turning-swing").map((s) => s.textContent)).toEqual(["−8.6 pp", "+2.0 pp"]);
    expect(points[0].textContent).toContain("22/1 · 52% → 44%");
    const links = screen.getAllByTestId("turning-field-link");
    expect(links).toHaveLength(1);
    expect(links[0].getAttribute("href")).toBe("/matches/m1/field?ball=14");
    fireEvent.click(within(points[0]).getByRole("button", { name: "Player card: JR Hazlewood" }));
    expect(usePlayerCard.getState().playerId).toBe("b2");
    expect(swingText(15.06)).toBe("+15.1 pp");
  });

  it("shows top performers, the best partnership and zones; names open the Player Card", () => {
    render(<InningsReportView report={report()} matchId="m1" />);
    expect(screen.getByTestId("report-batters").textContent).toBe("Washington Sundar50* (37) · SR 135.14");
    expect(screen.getByTestId("report-bowlers").textContent).toBe("Rasikh Salam3/27 (4.0) · Econ 6.75");
    expect(screen.getByTestId("report-partnership").textContent).toContain("29(22 balls)N SindhuandJC Buttler");
    fireEvent.click(within(screen.getByTestId("report-partnership")).getByRole("button", { name: "Player card: JC Buttler" }));
    expect(usePlayerCard.getState().playerId).toBe("p6");
    const zones = screen.getByTestId("report-zones");
    expect(zones.textContent).toContain("Cover29 runs · 1 boundary");
    expect(zones.textContent).toContain("Long-on15 runs · 2 boundaries");
    expect(screen.getByTestId("report-coming-later").textContent).toContain("Top decisions explained (A1)");
  });

  it("says when there is no placement, partnership or turning point", () => {
    render(
      <InningsReportView
        report={report({ has_placement: false, top_zones: [], best_partnership: null, turning_points: [], coming_later: [] })}
        matchId="m1"
      />,
    );
    expect(screen.getByText("No shot placement in the data for this innings.")).toBeTruthy();
    expect(screen.queryByTestId("report-partnership")).toBeNull();
    expect(screen.queryByTestId("turning-points")).toBeNull();
    expect(screen.queryByTestId("report-coming-later")).toBeNull();
  });

  it("switches between finished innings", () => {
    const onPick = vi.fn();
    render(<InningsReportView report={report({ ready_innings: [1, 2] })} matchId="m1" onPick={onPick} />);
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(["1st innings155/8", "2nd inningsReport"]);
    fireEvent.click(tabs[1]);
    expect(onPick).toHaveBeenCalledWith(2);
  });
});

describe("InningsReportPanel", () => {
  const settle = () => act(async () => { await new Promise((r) => setTimeout(r, 5)); });

  it("says the report waits for the innings, then shows it once ready", async () => {
    let ready = false;
    const getReport = vi.fn(async (_id: string, innings?: number) => {
      if (!ready) throw new ApiError(409, "innings 1 has not finished yet");
      return report({ innings_no: innings ?? 2, ready_innings: [1, 2] });
    });
    useMatchStore.getState().start("m1");
    act(() => useMatchStore.getState().receive(snapshot(1)));
    render(<InningsReportPanel matchId="m1" client={{ getReport } as unknown as RestClient} />);
    await settle();
    expect(screen.getByText("The report is ready when the innings ends")).toBeTruthy();
    expect(getReport).toHaveBeenLastCalledWith("m1", undefined);

    ready = true;
    act(() => useMatchStore.getState().receive(ballMessage(2)));
    await act(async () => { await new Promise((r) => setTimeout(r, 700)); });
    expect(screen.getByTestId("innings-report").dataset.innings).toBe("2");
    fireEvent.click(screen.getAllByRole("tab")[0]);
    await settle();
    expect(getReport).toHaveBeenLastCalledWith("m1", 1);
    expect(screen.getByTestId("innings-report").dataset.innings).toBe("1");
  });

  it("shows errors", async () => {
    const getReport = vi.fn(async () => {
      throw new ApiError(500, "Server down");
    });
    render(<InningsReportPanel matchId="m1" client={{ getReport } as unknown as RestClient} />);
    await settle();
    expect(screen.getByText("Report unavailable")).toBeTruthy();
    expect(screen.getByText("Server down")).toBeTruthy();
    cleanup();
    const broken = vi.fn(async () => {
      throw new Error("x");
    });
    render(<InningsReportPanel matchId="m1" client={{ getReport: broken } as unknown as RestClient} />);
    await settle();
    expect(screen.getByText("Something went wrong.")).toBeTruthy();
  });
});

describe("share as image (PA.5)", () => {
  /** A canvas whose 2D context records what is written. */
  function fakeCanvas(blob: Blob | null = new Blob(["png"], { type: "image/png" })) {
    const texts: string[] = [];
    const ctx = { fillStyle: "", font: "", fillRect: vi.fn(), fillText: (t: string) => texts.push(t) };
    const canvas = {
      width: 0,
      height: 0,
      getContext: () => ctx,
      toBlob: (cb: (b: Blob | null) => void) => cb(blob),
    } as unknown as HTMLCanvasElement;
    return { canvas, texts };
  }

  function deps(o: Partial<ShareDeps> = {}, canvas = fakeCanvas()) {
    const download = vi.fn();
    return { deps: { makeCanvas: () => canvas.canvas, navigator: undefined, download, ...o }, download, texts: canvas.texts };
  }

  it("says the innings in scorecard facts only, never the commentary", () => {
    const content = cardContent(report());
    expect(content).toEqual({
      heading: "1st innings report",
      team: "Gujarat Titans",
      total: "155/8 (20.0 ov)",
      outcome: "Target 156",
      phases: ["Powerplay: 45/2 · RR 7.50", "Middle overs: 60/3 · RR 6.67"],
      batter: "Top batter: Washington Sundar 50* (37)",
      bowler: "Top bowler: Rasikh Salam 3/27 (4.0)",
      turningPoint: { line: "Turning point 2.2: JR Hazlewood to Shubman Gill, 22/1", change: -8.6 },
      pressure: "Pressure peak 91 (Extreme) after 0.2 ov · 50% of balls in High/Extreme",
      footer: "GameSense · Match replay",
    });
    expect(JSON.stringify(content)).not.toContain("Hazlewood to Gill, OUT");
    const bare = report({ top_batters: [], top_bowlers: [], turning_points: [] });
    bare.pressure = { ...bare.pressure, peak: null };
    expect(cardContent(bare)).toMatchObject({ batter: null, bowler: null, turningPoint: null, pressure: null });
    const noShare = report();
    noShare.pressure = { ...noShare.pressure, high_pct: null };
    expect(cardContent(noShare).pressure).toBe("Pressure peak 91 (Extreme) after 0.2 ov");
    expect(fileName(report())).toBe("innings-1-gt-report.png");
  });

  it("draws every line on a 1080x1350 card", () => {
    const { canvas, texts } = fakeCanvas();
    drawCard(cardContent(report()), canvas);
    expect([canvas.width, canvas.height]).toEqual([1080, 1350]);
    expect(texts).toEqual([
      "1ST INNINGS REPORT",
      "Gujarat Titans",
      "155/8 (20.0 ov)",
      "Target 156",
      "Powerplay: 45/2 · RR 7.50",
      "Middle overs: 60/3 · RR 6.67",
      "Top batter: Washington Sundar 50* (37)",
      "Top bowler: Rasikh Salam 3/27 (4.0)",
      "Pressure peak 91 (Extreme) after 0.2 ov · 50% of balls in High/Extreme",
      "Turning point 2.2: JR Hazlewood to Shubman Gill, 22/1",
      "Win chance −8.6 pp",
      "GameSense · Match replay",
    ]);
    const up = fakeCanvas();
    drawCard({ ...cardContent(report()), turningPoint: { line: "x", change: 15.06 }, pressure: null, batter: null }, up.canvas);
    expect(up.texts).toContain("Win chance +15.1 pp");
    const blind = { getContext: () => null } as unknown as HTMLCanvasElement;
    expect(() => drawCard(cardContent(report()), blind)).toThrow("cannot draw");
  });

  it("shares the PNG where the device can share files, otherwise downloads it", async () => {
    const share = vi.fn(async () => undefined);
    const sharing = deps({ navigator: { share, canShare: () => true } });
    expect(await shareReport(report(), sharing.deps)).toBe("shared");
    const [data] = share.mock.calls[0] as unknown as [ShareData];
    expect(data.files?.[0].name).toBe("innings-1-gt-report.png");
    expect(data.files?.[0].type).toBe("image/png");
    expect(data.title).toBe("Gujarat Titans 155/8 (20.0 ov)");
    expect(sharing.download).not.toHaveBeenCalled();

    const noFiles = deps({ navigator: { share, canShare: () => false } });
    expect(await shareReport(report(), noFiles.deps)).toBe("downloaded");
    expect(noFiles.download).toHaveBeenCalledWith(expect.any(Blob), "innings-1-gt-report.png");
    const old = deps({ navigator: {} as ShareDeps["navigator"] });
    expect(await shareReport(report(), old.deps)).toBe("downloaded");
    await expect(shareReport(report(), deps({}, fakeCanvas(null)).deps)).rejects.toThrow("Could not make");
  });

  it("the Share button reports the result, and a closed share sheet is quiet", async () => {
    const d = deps();
    render(<InningsReportView report={report()} matchId="m1" shareDeps={d.deps} />);
    await act(async () => fireEvent.click(screen.getByTestId("report-share")));
    expect(screen.getByRole("status").textContent).toBe("Image saved");
    cleanup();

    const cancel = vi.fn(async () => {
      throw new DOMException("closed", "AbortError");
    });
    render(<InningsReportView report={report()} matchId="m1" shareDeps={deps({ navigator: { share: cancel, canShare: () => true } }).deps} />);
    await act(async () => fireEvent.click(screen.getByTestId("report-share")));
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByTestId("report-share").textContent).toBe("Share");
    cleanup();

    render(<InningsReportView report={report()} matchId="m1" shareDeps={deps({}, fakeCanvas(null)).deps} />);
    await act(async () => fireEvent.click(screen.getByTestId("report-share")));
    expect(screen.getByRole("status").textContent).toBe("Could not make the image");
    cleanup();

    const shared = deps({ navigator: { share: vi.fn(async () => undefined), canShare: () => true } });
    render(<InningsReportView report={report()} matchId="m1" shareDeps={shared.deps} />);
    await act(async () => fireEvent.click(screen.getByTestId("report-share")));
    expect(screen.getByRole("status").textContent).toBe("Shared");
  });
});
