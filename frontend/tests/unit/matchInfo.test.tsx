import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { MatchInfo, MatchInfoView } from "@/features/match-info";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";
import { formatStart } from "@/shared/lib/format";
import { usePlayerCard } from "@/stores/playerCardStore";
import { defaultSettings, useSettings } from "@/stores/settingsStore";

import { GT, RCB, detail } from "./fixtures";

afterEach(cleanup);

const withSquads = detail(0, {
  info: {
    ...detail(0).info,
    start_time: "2026-05-31T14:00:00+00:00",
    start_time_known: true,
    result: "Royal Challengers Bengaluru won by 5 wickets",
    teams: [
      {
        team: GT,
        players: [
          { id: "g1", name: "Shubman Gill", batting_order: 1, is_captain: true, is_keeper: false },
          { id: "g2", name: "JC Buttler", batting_order: 2, is_captain: false, is_keeper: true },
        ],
      },
      {
        team: RCB,
        players: [
          { id: "r1", name: "V Kohli", batting_order: 1, is_captain: false, is_keeper: false },
          { id: "r2", name: "JA Duffy", batting_order: 3, is_captain: false, is_keeper: false },
        ],
        impact_player: {
          player: { id: "r9", name: "VR Iyer", batting_order: 12, is_captain: false, is_keeper: false },
          replaced_id: "r2",
          replaced: "JA Duffy",
          innings_no: 1,
          over: 15,
        },
      },
    ],
  },
});

describe("MatchInfoView", () => {
  it("formats the start time in the viewer's time zone", () => {
    render(<MatchInfoView detail={withSquads} locale="en-GB" timeZone="Asia/Kolkata" />);
    expect(screen.getByTestId("start-time").textContent).toBe("31 May 2026, 19:30");
    cleanup();
    render(<MatchInfoView detail={withSquads} locale="en-GB" timeZone="Europe/London" />);
    expect(screen.getByTestId("start-time").textContent).toBe("31 May 2026, 15:00");
  });

  it("says when the data has only a date", () => {
    render(<MatchInfoView detail={detail(0)} locale="en-GB" timeZone="Asia/Kolkata" />);
    expect(screen.getByTestId("start-time").textContent).toBe("31 May 2026(start time not in data)");
  });

  it("renders both playing XIs with roles", () => {
    render(<MatchInfoView detail={withSquads} />);
    const [gt, rcb] = screen.getAllByTestId("squad");
    expect(within(gt).getByText("Gujarat Titans")).toBeTruthy();
    const players = within(gt).getAllByTestId("player");
    expect(players.map((p) => p.textContent)).toEqual(["1Shubman GillC", "2JC ButtlerWK"]);
    expect(within(gt).getByTitle("Captain")).toBeTruthy();
    expect(within(gt).getByTitle("Wicketkeeper")).toBeTruthy();
    expect(within(rcb).getAllByTestId("player").map((p) => p.textContent)).toEqual(["1V Kohli", "2JA DuffySubbed out"]);
    expect(within(gt).getByText("Playing XI")).toBeTruthy();
  });

  it("shows the impact player once used, else not used (yet)", () => {
    render(<MatchInfoView detail={withSquads} />);
    const [gt, rcb] = screen.getAllByTestId("impact-player");
    expect(rcb.textContent).toBe("VR Iyer in for JA Duffy · 1st innings, over 15");
    expect(gt.textContent).toBe("Not used yet");
    expect(within(screen.getAllByTestId("squad")[1]).getByTitle("Replaced by impact player VR Iyer")).toBeTruthy();
    cleanup();
    render(<MatchInfoView detail={{ ...withSquads, summary: { ...withSquads.summary, status: "completed" } }} />);
    expect(screen.getAllByTestId("impact-player")[0].textContent).toBe("Not used");
  });

  it("shows venue, toss and umpires, but never the result", () => {
    render(<MatchInfoView detail={withSquads} />);
    expect(screen.getByText("Narendra Modi Stadium, Ahmedabad")).toBeTruthy();
    expect(screen.getByText(/won the toss and chose to field/)).toBeTruthy();
    expect(screen.getByText("Nitin Menon")).toBeTruthy();
    expect(screen.queryByTestId("result")).toBeNull();
    expect(screen.queryByText(/won by/)).toBeNull();
  });

  it("falls back gracefully when fields are missing", () => {
    const sparse = detail(0, {
      summary: { ...detail(0).summary, series_name: null },
      info: { ...detail(0).info, city: null, toss: null, umpires: [] },
    });
    render(<MatchInfoView detail={sparse} />);
    expect(screen.getAllByText("—")).toHaveLength(3);
    expect(screen.queryByTestId("result")).toBeNull();
  });

  it("shows a skeleton before data", () => {
    useMatchStore.setState(initialMatchState);
    const { container } = render(<MatchInfo />);
    expect(container.querySelector(".animate-pulse")).toBeTruthy();
  });
});

describe("Player Card triggers (B10)", () => {
  it("opens cards from the XI and the impact player", async () => {
    const { fireEvent } = await import("@testing-library/react");
    render(<MatchInfoView detail={withSquads} />);
    fireEvent.click(screen.getByRole("button", { name: "Player card: V Kohli" }));
    expect(usePlayerCard.getState().playerId).toBe("r1");
    fireEvent.click(screen.getByRole("button", { name: "Player card: VR Iyer" }));
    expect(usePlayerCard.getState().playerId).toBe("r9");
    usePlayerCard.getState().close();
  });
});

describe("MatchInfo time zone (PT.46)", () => {
  it("uses the zone picked in Settings, or the device's", () => {
    useMatchStore.setState({ ...initialMatchState, detail: withSquads });
    const iso = withSquads.info.start_time;
    useSettings.setState({ ...defaultSettings, timeZone: "Asia/Kolkata" });
    render(<MatchInfo />);
    expect(screen.getByTestId("start-time").textContent).toBe(formatStart(iso, true, undefined, "Asia/Kolkata"));
    cleanup();
    useSettings.setState({ timeZone: "America/New_York" });
    render(<MatchInfo />);
    expect(screen.getByTestId("start-time").textContent).toBe(formatStart(iso, true, undefined, "America/New_York"));
    cleanup();
    useSettings.setState({ timeZone: "auto" });
    render(<MatchInfo />);
    expect(screen.getByTestId("start-time").textContent).toBe(formatStart(iso, true));
    useSettings.setState(defaultSettings);
  });
});
