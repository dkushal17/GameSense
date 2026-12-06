import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import type { DewImpact } from "@/entities";
import { DewImpactPanel, DewImpactView, DewLiveCard } from "@/features/venue";
import type { RestClient } from "@/shared/api/rest";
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

function dewData(overrides: Partial<DewImpact> = {}): DewImpact {
  return {
    match_id: "m1",
    last_seq: 233,
    store_last_seq: 233,
    total_deliveries: 233,
    current_innings_no: 2,
    current_over_label: "18.1",
    match_timestamp: "2026-05-31T23:26:00+05:30",
    timestamp_is_estimated: true,
    timestamp_label: "Estimated delivery time (interpolated between verified innings milestones)",
    timeline_note: "Interpolated between verified innings milestones.",
    observation_timestamp: "2026-05-31T23:00:00+05:30",
    status: "ok",
    category: "Moderate",
    score: 3,
    max_score: 5,
    dew_point_depression_c: 5.0,
    temperature_c: 30.7,
    dew_point_c: 25.7,
    relative_humidity_pct: 75,
    wind_speed_kmh: 6.9,
    cloud_cover_pct: 0,
    precipitation_mm: 0,
    is_day: false,
    contributing_factors: [
      {
        key: "dew_point_depression",
        label: "Temperature-dew point spread",
        points: 2,
        max_points: 3,
        triggered: true,
        detail: "Spread 5.0°C within 2.0-5.0°C band",
      },
      {
        key: "wind_speed",
        label: "Surface wind speed",
        points: 0,
        max_points: 1,
        triggered: false,
        detail: "Wind 6.9 km/h >= 5.0 km/h",
      },
      {
        key: "daylight",
        label: "Nighttime cooling",
        points: 1,
        max_points: 1,
        triggered: true,
        detail: "Nighttime radiative cooling conditions (is_day = 0)",
      },
    ],
    limitations: [
      "Historical model-based weather data (reanalysis/grid), not direct measurements inside the stadium.",
      "Illustrative, unvalidated heuristic score (0-5) rather than a scientific prediction model or exact dew probability.",
    ],
    anomalies: [],
    tactical_implications: [
      { area: "Spinner grip and control", guidance: "Moderate spread may introduce late seam moisture." },
      { area: "Pace bowling variations", guidance: "Keep hard lengths and yorkers ready if cutters skid." },
      { area: "Fielding and catching", guidance: "Keep drying towels handy in the ring." },
      { area: "Outfield behaviour", guidance: "Turf can quicken slightly as surface film forms." },
      { area: "Bowling changes", guidance: "Reassess spin matchups over by over." },
      { area: "Chasing conditions", guidance: "Moderate risk near threshold; on-field confirmation remains absent." },
      { area: "Captaincy decisions", guidance: "Monitor towel usage before rotating spin early." },
    ],
    timeline_series: [
      {
        timestamp: "2026-05-31T19:00:00+05:30",
        status: "ok",
        category: "Low",
        score: 1,
        max_score: 5,
        temperature_c: 33.7,
        dew_point_c: 23.5,
        dew_point_depression_c: 10.2,
        relative_humidity_pct: 55,
        wind_speed_kmh: 11.4,
        cloud_cover_pct: 12,
        precipitation_mm: 0,
        is_day: false,
      },
      {
        timestamp: "2026-05-31T23:00:00+05:30",
        status: "ok",
        category: "Moderate",
        score: 3,
        max_score: 5,
        temperature_c: 30.7,
        dew_point_c: 25.7,
        dew_point_depression_c: 5.0,
        relative_humidity_pct: 75,
        wind_speed_kmh: 6.9,
        cloud_cover_pct: 0,
        precipitation_mm: 0,
        is_day: false,
      },
    ],
    innings_summaries: [
      {
        innings_no: 1,
        batting_team: GT,
        bowling_team: RCB,
        status: "completed",
        started_at: "2026-05-31T19:32:00+05:30",
        elapsed_until: "2026-05-31T21:18:00+05:30",
        records_count: 3,
        peak_category: "Low",
        peak_score: 1,
        latest_category: "Low",
        latest_score: 1,
        min_depression_c: 7.6,
        max_humidity_pct: 64,
        note: "Computed from 3 hourly record(s).",
      },
      {
        innings_no: 2,
        batting_team: RCB,
        bowling_team: GT,
        status: "completed",
        started_at: "2026-05-31T21:45:00+05:30",
        elapsed_until: "2026-05-31T23:26:00+05:30",
        records_count: 3,
        peak_category: "Moderate",
        peak_score: 3,
        latest_category: "Moderate",
        latest_score: 3,
        min_depression_c: 5.0,
        max_humidity_pct: 75,
        note: "Computed from 3 hourly record(s).",
      },
    ],
    observations_status: "On-field dew not confirmed.",
    observations: [],
    checked_sources: [],
    weather_metadata: {
      source: "Open-Meteo Historical Weather API",
      source_url: "https://archive-api.open-meteo.com/v1/archive?latitude=23.0919",
      documentation_url: "https://open-meteo.com/en/docs/historical-weather-api",
      retrieved_at: "2026-12-06T10:02:42Z",
      requested_latitude: 23.0919,
      requested_longitude: 72.5975,
      returned_latitude: 23.093145,
      returned_longitude: 72.58368,
      elevation_m: 54,
      timezone: "Asia/Kolkata",
      model: "best_match",
      data_type_label: "Historical model-based weather data, not direct measurements inside the stadium.",
    },
    ...overrides,
  };
}

describe("DewImpactView (PA.11 MT.5)", () => {
  it("renders indicator, context metrics, explainable factors, innings comparison, chart, unconfirmed observations and limitations", () => {
    render(<DewImpactView dew={dewData()} />);

    expect(screen.getByTestId("dew-risk-category").textContent).toBe("Moderate");
    expect(screen.getByTestId("dew-risk-indicator").dataset.category).toBe("Moderate");
    expect(screen.getByTestId("dew-score").textContent).toBe("Heuristic score 3 / 5");
    expect(screen.getByTestId("dew-timestamp-badge").textContent).toContain("Estimated time");
    expect(screen.getByTestId("dew-humidity").textContent).toContain("75%");
    expect(screen.getByTestId("dew-wind").textContent).toContain("6.9 km/h");
    expect(screen.getByTestId("dew-cloud").textContent).toContain("0%");
    expect(screen.getAllByTestId("dew-factor")).toHaveLength(3);
    expect(screen.getByTestId("dew-innings-1").textContent).toContain("Peak Low (1/5)");
    expect(screen.getByTestId("dew-innings-2").textContent).toContain("Peak Moderate (3/5)");
    expect(screen.getByTestId("dew-temp-chart").dataset.points).toBe("2");
    expect(screen.getAllByTestId("dew-timeline-step")).toHaveLength(2);
    expect(screen.getByTestId("dew-tactical-insights").textContent).toContain("Innings 2 · RCB vs GT (18.1 ov)");
    expect(screen.getAllByTestId("dew-tactical-card")).toHaveLength(7);
    expect(screen.getByTestId("dew-observations-status").textContent).toBe("On-field dew not confirmed.");
    expect(screen.getByTestId("dew-attribution").textContent).toContain(
      "Historical model-based weather data, not direct measurements inside the stadium.",
    );
    // The showcase names no data source; it still says the weather is an estimate.
    const attribution = screen.getByTestId("dew-attribution");
    expect(attribution.textContent).toContain("Historical weather estimate");
    expect(attribution.textContent).not.toMatch(/open-meteo|source:/i);
    expect(attribution.querySelector("a")).toBeNull();
    expect(screen.getByTestId("dew-risk-indicator").textContent).not.toMatch(/60%/);
  });

  it("shows verified timestamped observations separately when present", () => {
    render(
      <DewImpactView
        dew={dewData({
          observations_status: "Verified on-field observation recorded.",
          observations: [
            {
              timestamp: "2026-05-31T22:15:00+05:30",
              source_label: "Cricbuzz commentary",
              source_url: "https://example.org/cricbuzz",
              innings_no: 2,
              over_ref: "8.2",
              summary: "Bowler wiping the ball between deliveries.",
            },
          ],
        })}
      />,
    );
    expect(screen.getByTestId("dew-observations-list").textContent).toContain("Innings 2 (Over 8.2)");
    expect(screen.getByTestId("dew-observations-list").textContent).toContain("Bowler wiping the ball");
  });

  it("refetches when replay advances and lets user inspect an earlier ball", async () => {
    const getDewImpact = vi.fn(async (_id: string, seq?: number) => {
      const current = seq ?? useMatchStore.getState().lastSeq;
      return dewData({
        last_seq: current,
        store_last_seq: useMatchStore.getState().lastSeq,
        category: current >= 6 ? "Moderate" : "Low",
        score: current >= 6 ? 3 : 1,
      });
    });
    const client = { getDewImpact } as unknown as RestClient;
    useMatchStore.setState({ ...initialMatchState, lastSeq: 5 });

    render(<DewImpactPanel matchId="m1" client={client} />);
    await waitFor(() => expect(screen.getByTestId("dew-risk-category").textContent).toBe("Low"));

    act(() => useMatchStore.getState().receive(snapshot(5)));
    act(() => useMatchStore.getState().receive(ballMessage(6)));
    await waitFor(() => expect(screen.getByTestId("dew-risk-category").textContent).toBe("Moderate"));

    fireEvent.change(screen.getByTestId("dew-seq-slider"), { target: { value: "4" } });
    await waitFor(() => expect(screen.getByTestId("dew-risk-category").textContent).toBe("Low"));
    expect(getDewImpact).toHaveBeenCalledWith("m1", 4);
  });

  it("renders main-screen DewLiveCard with Low/Moderate/High scenario guide", async () => {
    const client = {
      getDewImpact: vi.fn(async () => dewData({ category: "Low", score: 1, dew_point_depression_c: 10.2 })),
    } as unknown as RestClient;

    render(<DewLiveCard matchId="m1" client={client} />);
    await waitFor(() => expect(screen.getByTestId("dew-live-card")).toBeTruthy());

    expect(screen.getByTestId("dew-live-category").textContent).toContain("Low");
    expect(screen.getByTestId("dew-scenario-body").dataset.level).toBe("Low");
    expect(screen.getByTestId("dew-scenario-body").textContent).toContain("Dry ball & outfield");
    expect(screen.getByTestId("dew-full-analysis-btn").getAttribute("href")).toBe("/matches/m1/venue#dew-impact");

    fireEvent.click(screen.getByTestId("dew-level-tab-high"));
    expect(screen.getByTestId("dew-scenario-body").dataset.level).toBe("High");
    expect(screen.getByTestId("dew-scenario-body").textContent).toContain("slick ball favours batters");

    fireEvent.click(screen.getByTestId("dew-level-tab-medium"));
    expect(screen.getByTestId("dew-scenario-body").dataset.level).toBe("Medium");
    expect(screen.getByTestId("dew-scenario-body").textContent).toContain("early dampness possible late");
  });
});

afterAll(() => vi.restoreAllMocks());
