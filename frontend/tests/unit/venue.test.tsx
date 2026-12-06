import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { BowlerTypeLine, Venue } from "@/entities";
import { VenueOverview, VenueOverviewPanel } from "@/features/venue";
import { longDate } from "@/features/venue/VenueOverview";
import { ApiError, type RestClient } from "@/shared/api/rest";

afterEach(cleanup);

const src = (label: string, licence: string | null = null) => ({ label, url: `https://example.org/${label}`, licence });

function line(type: BowlerTypeLine["type"], o: Partial<BowlerTypeLine> = {}): BowlerTypeLine {
  return {
    type, bowlers: 10, legal_balls: 600, overs: "100.0", conceded: 850, wickets: 30, economy: "8.50", strike_rate: "20.0",
    dot_pct: 35, boundary_pct: 18, wicket_share_pct: 50, small_sample: false, ...o,
  };
}

function venue(o: Partial<Venue["history"]> = {}, top: Partial<Venue> = {}): Venue {
  return {
    match_id: "m1", name: "Narendra Modi Stadium", city: "Ahmedabad", country: "India", latitude: 23.09, longitude: 72.6,
    capacity: 132000, opened: "2020", ends: ["Adani Pavilion End", "Jio End"], surface: "Bermuda grass", centre_pitches: 11,
    facts_source: src("Wikipedia", "CC BY-SA 4.0"),
    pitch_report: null,
    photo: { path: "/venues/x.jpg", caption: "View from the gallery", credit: "A Photographer", licence: "CC BY-SA 4.0", url: "https://commons.example/x" },
    names_in_history: ["Narendra Modi Stadium, Ahmedabad", "Sardar Patel Stadium, Motera, Ahmedabad"],
    history: {
      before: "2026-05-31", matches: 52, first_season: "2009/10", last_season: "2026", no_result: 0, ties: 1, rain_affected: 1,
      score_matches: 51, first_innings_avg: 180.5, second_innings_avg: 162.1,
      highest_chase: { team: "Punjab Kings", opponent: "Mumbai Indians", runs: 207, wickets: 5, season: "2025", date: "2025-06-01" },
      batting_first_wins: 26, chasing_wins: 25, batting_first_pct: 51, powerplay_avg: 51.2, powerplay_wickets_avg: 1.5,
      by_type: [line("pace", { wickets: 412 }), line("spin", { wickets: 184 }), line("unknown", { legal_balls: 0, bowlers: 0, wickets: 0 })],
      styles_known_pct: 100, source: src("Cricsheet", "ODC-By 1.0"), styles_source: src("ESPNcricinfo"),
      ...o,
    },
    ...top,
  };
}

const client = (getVenue: RestClient["getVenue"]) => ({ getVenue }) as unknown as RestClient;

describe("Venue overview (A0, PA.7)", () => {
  it("shows the ground and facts without external source attributions", () => {
    render(<VenueOverview venue={venue()} />);
    expect(screen.getByTestId("venue-name").textContent).toContain("Narendra Modi Stadium");
    expect(screen.getByRole("img", { name: /Narendra Modi Stadium: view from the gallery/ }).getAttribute("src")).toBe("/venues/x.jpg");
    expect(screen.queryByTestId("photo-credit")).toBeNull();
    expect(screen.queryByTestId("venue-sources")).toBeNull();
    expect(screen.getByText("1,32,000")).toBeTruthy();
    expect(screen.getByText("Adani Pavilion End · Jio End")).toBeTruthy();
  });

  it("labels the record as historical, with the match count and cut-off", () => {
    render(<VenueOverview venue={venue()} />);
    expect(screen.getByTestId("history-label").textContent).toContain("Historical · 52 IPL matches · 2009/10–2026");
    const tags = screen.getAllByTestId("data-tag");
    expect(tags.map((t) => t.textContent)).toEqual(["Before 31 May 2026", "52 matches"]);
    expect(tags.every((t) => t.dataset.kind === "historical")).toBe(true);
  });

  it("shows averages, highest chase and the win split", () => {
    render(<VenueOverview venue={venue()} />);
    expect(screen.getByTestId("avg-first").textContent).toContain("180.5");
    expect(screen.getByTestId("avg-second").textContent).toContain("162.1");
    expect(screen.getByTestId("avg-powerplay").textContent).toContain("51.2");
    expect(screen.getByTestId("avg-powerplay").textContent).toContain("1.5 wkts · overs 1–6");
    expect(screen.getByTestId("highest-chase").textContent).toContain("207/5");
    expect(screen.getByTestId("highest-chase").textContent).toContain("Punjab Kings v Mumbai Indians, 1 Jun 2025");
    const split = screen.getByTestId("win-split");
    expect(within(split).getByRole("img").getAttribute("aria-label")).toBe("Batting first 26 wins (51%), Chasing 25 wins (49%)");
    expect(screen.getByTestId("history-note").textContent).toContain("51 full-length matches (1 rain-affected left out)");
    expect(screen.getByTestId("history-note").textContent).toContain("1 tie decided by a super over is not in the win split");
  });

  it("compares pace and spin, hiding an empty unknown column", () => {
    render(<VenueOverview venue={venue()} />);
    expect(screen.getAllByTestId("type-head").map((h) => h.dataset.type)).toEqual(["pace", "spin"]);
    expect(screen.getAllByTestId("type-pace")[2].textContent).toContain("8.50");
    expect(within(screen.getByTestId("wicket-split")).getByRole("img").getAttribute("aria-label")).toBe(
      "Pace 412 wkts (69%), Spin 184 wkts (31%)",
    );
    expect(screen.queryByText("(small sample)")).toBeNull();
  });

  it("flags a small sample and an unknown style", () => {
    const h = { by_type: [line("pace"), line("spin", { small_sample: true, legal_balls: 60 }), line("unknown", { legal_balls: 12 })], styles_known_pct: 98 };
    render(<VenueOverview venue={venue(h)} />);
    expect(screen.getAllByTestId("type-head").map((x) => x.dataset.type)).toEqual(["pace", "spin", "unknown"]);
    expect(screen.getByText("(small sample)")).toBeTruthy();
    expect(screen.getByText(/known for 98% of balls/)).toBeTruthy();
  });

  it("says so when the ground has no earlier matches, and copes without a photo", () => {
    render(<VenueOverview venue={venue({ matches: 0, highest_chase: null }, { photo: null })} />);
    expect(screen.getByText("No earlier matches at this ground")).toBeTruthy();
    expect(screen.queryByTestId("venue-record")).toBeNull();
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("does not display a sources list", () => {
    render(<VenueOverview venue={venue()} />);
    expect(screen.queryByTestId("venue-sources")).toBeNull();
    expect(screen.queryByText(/Wikipedia|Cricsheet|ESPNcricinfo/)).toBeNull();
  });

  it("formats dates without a time-zone shift", () => {
    expect(longDate("2026-05-31")).toBe("31 May 2026");
  });
});

describe("Match pitch report (PA.8)", () => {
  it("shows the report, local time and team notes without hypothetical labels or source attributions", () => {
    render(<VenueOverview venue={venue({}, { pitch_report: {
      number: 6, soil: "Mixed red and black soil", appearance: "Flat and even",
      grass_cover: "Light, sparse grass (rolled flat)", moisture: "Low surface moisture, dry underneath",
      expected_pace: "Slightly slow", expected_spin: "Little assistance expected",
      reported_at: "2026-05-31T13:22:00Z", reporters: "Ian Bishop and Aaron Finch",
      source: src("Publication"), quote: "It may play slow.", quote_source: src("Transcript"),
      team_notes: [
        { team: { id: "gt", name: "Gujarat Titans", short_name: "GT" }, role: "batting_first", text: "Rotate the strike." },
        { team: { id: "rcb", name: "Royal Challengers Bengaluru", short_name: "RCB" }, role: "chasing", text: "Use hard lengths." },
      ],
      is_hypothetical: false,
      hypothetical_fields: ["grass_cover", "moisture"],
    } })} />);
    const report = within(screen.getByRole("region", { name: "Match pitch report" }));
    expect(report.getByText("6")).toBeTruthy();
    expect(report.getByText("Mixed red and black soil")).toBeTruthy();
    expect(report.getByText("Light, sparse grass (rolled flat)")).toBeTruthy();
    expect(report.getByText("Low surface moisture, dry underneath")).toBeTruthy();
    expect(report.queryByTestId("hypothetical-tag")).toBeNull();
    expect(report.queryByText(/hypothetical/i)).toBeNull();
    expect(report.queryByText("Not reported")).toBeNull();
    expect(report.queryByRole("link")).toBeNull();
    expect(report.getByText(/31 May 2026.*18:52 IST/)).toBeTruthy();
    expect(report.getByText(/It may play slow/)).toBeTruthy();
    const [gt, rcb] = report.getAllByRole("listitem");
    expect(gt.textContent).toContain("Gujarat TitansBatting firstRotate the strike.");
    expect(rcb.textContent).toContain("Royal Challengers BengaluruChasingUse hard lengths.");
  });

  it("renders fallback report cleanly without hypothetical badges or source links", () => {
    render(<VenueOverview venue={venue({}, { pitch_report: {
      number: 6, soil: "Mixed red and black soil", appearance: "Flat and even",
      grass_cover: "Light, sparse grass (rolled flat)", moisture: "Low surface moisture, dry underneath",
      expected_pace: "Even bounce", expected_spin: "Moderate grip",
      reported_at: "2026-05-31T13:30:00Z", reporters: "Pre-match inspection",
      source: { label: "Ground report", url: "", licence: null },
      quote: "Even surface.", quote_source: { label: "Pre-match report", url: "", licence: null },
      team_notes: [
        { team: { id: "gt", name: "Gujarat Titans", short_name: "GT" }, role: "batting_first", text: "Get set early." },
        { team: { id: "rcb", name: "Royal Challengers Bengaluru", short_name: "RCB" }, role: "chasing", text: "Hit hard lengths." },
      ],
      is_hypothetical: true,
      hypothetical_fields: ["number", "soil", "appearance", "grass_cover", "moisture", "expected_pace", "expected_spin"],
    } })} />);
    const report = within(screen.getByRole("region", { name: "Match pitch report" }));
    expect(report.queryByTestId("pitch-hypothetical-badge")).toBeNull();
    expect(report.queryByText(/hypothetical/i)).toBeNull();
    expect(report.queryByRole("link")).toBeNull();
    expect(report.getByText("Even surface.", { exact: false })).toBeTruthy();
  });
});

describe("VenueOverviewPanel", () => {
  it("loads the venue once", async () => {
    const getVenue = vi.fn().mockResolvedValue(venue());
    render(<VenueOverviewPanel matchId="m1" client={client(getVenue)} />);
    expect(await screen.findByTestId("venue-overview")).toBeTruthy();
    expect(getVenue).toHaveBeenCalledExactlyOnceWith("m1");
  });

  it("shows a message for a match without venue data", async () => {
    render(<VenueOverviewPanel matchId="m1" client={client(vi.fn().mockRejectedValue(new ApiError(404, "match not found")))} />);
    expect(await screen.findByText("No venue data for this match")).toBeTruthy();
  });

  it("shows an error", async () => {
    render(<VenueOverviewPanel matchId="m1" client={client(vi.fn().mockRejectedValue(new ApiError(500, "boom")))} />);
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("boom"));
  });
});
