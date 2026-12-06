import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import type { LiveInsights } from "@/entities";
import { InsightStrip } from "@/features/score-header";
import { teamColors, teamGradient } from "@/shared/lib/teamColors";
import { PressureMeter } from "@/shared/ui/PressureMeter";
import { TeamMark } from "@/shared/ui/TeamMark";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";

import { GT, RCB } from "./fixtures";

beforeEach(() => useMatchStore.setState(initialMatchState));
afterEach(cleanup);

const BANDS = [
  { name: "Low", min: 0, max: 30 },
  { name: "Building", min: 31, max: 55 },
  { name: "High", min: 56, max: 75 },
  { name: "Extreme", min: 76, max: 100 },
];

const insights: LiveInsights = {
  pressure: {
    seq: 9,
    innings_no: 2,
    legal_ball: 8,
    overs: "1.2",
    pi: 62,
    band: "High",
    d: 0.5,
    b: 0.4,
    r: 0.8,
    w: 0,
    dot_streak: 3,
    balls_since_boundary: 7,
    recent_wickets: 0,
    run_rate: 6,
    required_run_rate: 9,
    par_run_rate: null,
    wicket: false,
    reason: null,
  },
  pressure_reason: "Pressure High: RRR 3.0 above CRR, 3 dot balls in a row.",
  pressure_reason_overs: "1.1",
  pressure_profile: "IPL",
  pressure_bands: BANDS,
  win: {
    first_team: GT,
    second_team: RCB,
    first_team_pct: 37.5,
    second_team_pct: 62.5,
  },
};

describe("team colours", () => {
  it("uses IPL jersey colours, including former team names", () => {
    expect(teamColors(RCB)).toEqual({
      primary: "#EC1C24",
      secondary: "#2B2A29",
    });
    expect(teamColors(GT).primary).toBe("#1B2133");
    expect(
      teamColors({ id: "x", name: "Royal Challengers Bangalore" }).primary,
    ).toBe("#EC1C24");
    expect(
      teamColors({ id: "y", name: "  Chennai Super Kings " }).primary,
    ).toBe("#F9CD05");
  });

  it("falls back to a stable hashed colour for other teams", () => {
    const a = teamColors({ id: "t9", name: "Somerset" });
    expect(a.primary).toMatch(/^hsl\(/);
    expect(teamColors({ id: "t9", name: "Somerset" })).toEqual(a);
  });

  it("paints team marks with the jersey gradient", () => {
    render(<TeamMark team={RCB} />);
    expect(screen.getByText("RCB").style.background).toContain(
      "linear-gradient",
    );
    expect(teamGradient(RCB)).toBe(
      "linear-gradient(135deg, #EC1C24 0%, #EC1C24 45%, #2B2A29 100%)",
    );
  });
});

describe("PressureMeter", () => {
  it("shows the value and band, with the reason as a tooltip", () => {
    render(<PressureMeter value={62} band="High" bands={BANDS} reason="why" />);
    const meter = screen.getByRole("meter", {
      name: "Pressure Index 62 of 100, High",
    });
    expect(meter.getAttribute("aria-valuenow")).toBe("62");
    expect(meter.getAttribute("title")).toBe("why");
    expect(screen.getByTestId("pressure-value").textContent).toBe("62");
    expect(screen.getByTestId("pressure-band").textContent).toBe(
      "Pressure · High",
    );
    expect(screen.getByTestId("pressure-band").style.color).toBe(
      "var(--band-2)",
    );
  });
});

describe("InsightStrip (score header)", () => {
  it("shows the win split in team colours and the pressure meter", () => {
    render(<InsightStrip insights={insights} />);
    expect(
      screen.getByRole("img", { name: "Win chance: GT 38%, RCB 62%" }),
    ).toBeTruthy();
    expect(screen.getByTestId("win-first").textContent).toBe("GT 38%");
    expect(screen.getByTestId("win-second").textContent).toBe("62% RCB");
    expect(screen.getByTestId("win-bar-first").style.width).toBe("38%");
    expect(screen.getByTestId("win-bar-second").style.background).toContain(
      "rgb(236, 28, 36)", // RCB red, as the browser normalises it
    );
    expect(screen.getByTestId("pressure-meter").getAttribute("title")).toBe(
      insights.pressure_reason,
    );
  });

  it("shows only the win split before the first ball", () => {
    render(
      <InsightStrip
        insights={{ ...insights, pressure: null, pressure_reason: null }}
      />,
    );
    expect(screen.queryByTestId("pressure-meter")).toBeNull();
    expect(screen.getByText("Win chance")).toBeTruthy();
  });

  it("toggles pressure between batting and bowling teams via pressure-team-toggle", () => {
    render(<InsightStrip insights={insights} battingTeamId={RCB.id} />);
    const toggle = screen.getByTestId("pressure-team-toggle");
    expect(toggle.textContent).toContain("On RCB");
    expect(screen.getByTestId("pressure-value").textContent).toBe("62");
    expect(screen.getByTestId("pressure-band").textContent).toBe("Pressure · High");
    expect(screen.getByTestId("pressure-meter").getAttribute("title")).toBe(
      insights.pressure_reason,
    );

    fireEvent.click(toggle);
    expect(useMatchStore.getState().pressureTeamId).toBe(GT.id);
    expect(toggle.textContent).toContain("On GT");
    expect(screen.getByTestId("pressure-value").textContent).toBe("38");
    expect(screen.getByTestId("pressure-band").textContent).toBe("Pressure · Building");
    expect(screen.getByTestId("pressure-meter").getAttribute("title")).toContain("62");

    fireEvent.click(toggle);
    expect(useMatchStore.getState().pressureTeamId).toBe(RCB.id);
    expect(toggle.textContent).toContain("On RCB");
    expect(screen.getByTestId("pressure-value").textContent).toBe("62");
    expect(screen.getByTestId("pressure-band").textContent).toBe("Pressure · High");
  });
});
