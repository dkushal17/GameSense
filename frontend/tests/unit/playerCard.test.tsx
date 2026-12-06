import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { PlayerCard as CardData } from "@/entities";
import { PlayerCard } from "@/features/player-card";
import { initials } from "@/features/player-card/PlayerCard";
import { ApiError, type RestClient } from "@/shared/api/rest";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

import { RCB, ballMessage, detail, snapshot } from "./fixtures";

function card(o: Partial<CardData> = {}): CardData {
  return {
    id: "k", name: "V Kohli", full_name: null, team: RCB, batting_hand: "right", role: null, bowling_style: null,
    is_captain: false, is_keeper: false,
    batting: [{ innings_no: 2, runs: 75, balls: 42, fours: 9, sixes: 3, strike_rate: "178.57", dismissal: "not out", is_out: false }],
    bowling: [],
    before: {
      label: "Indian Premier League 2026", matches: 4, matches_in_data: 19,
      batting: { innings: 4, not_outs: 1, runs: 221, balls: 133, highest: "105*", average: "73.67", strike_rate: "166.17", fours: 22, sixes: 7, fifties: 1, hundreds: 1 },
      bowling: null,
    },
    ...o,
  };
}

function client(data: CardData | (() => CardData) | Error) {
  const getPlayerCard = vi.fn(async () => {
    if (data instanceof Error) throw data;
    return typeof data === "function" ? data() : data;
  });
  return { getPlayerCard, client: { getPlayerCard } as unknown as RestClient };
}

const settle = () => act(async () => { await new Promise((r) => setTimeout(r, 5)); });
const open = (id = "k") => act(() => usePlayerCard.getState().open(id));

beforeEach(() => {
  useMatchStore.setState(initialMatchState);
  usePlayerCard.setState({ playerId: null });
});
afterEach(cleanup);

describe("PlayerCard (B10)", () => {
  it("renders nothing until a player is opened, then loads their card", async () => {
    const fake = client(card());
    render(<PlayerCard matchId="m1" client={fake.client} />);
    expect(screen.queryByTestId("player-card")).toBeNull();
    open();
    expect(screen.getByTestId("player-card-loading")).toBeTruthy();
    await settle();
    expect(fake.getPlayerCard).toHaveBeenCalledWith("k", "m1");
    const dialog = screen.getByRole("dialog", { name: "V Kohli" });
    expect(within(dialog).getByText("Royal Challengers Bengaluru")).toBeTruthy();
    expect(screen.getByTestId("player-avatar").textContent).toBe("VK");
    expect(within(dialog).getByText("RHB")).toBeTruthy();
    expect(screen.getByTestId("player-facts").textContent).toBe("RoleNot in dataBatsRight-handedBowlsNot in data");
    expect(screen.getByTestId("match-batting").textContent).toContain("75* (42)");
    expect(screen.getByTestId("match-batting").textContent).toContain("9×4 · 3×6 · SR 178.57");
    expect(screen.getByTestId("this-match").textContent).toContain("Has not bowled yet");
    expect(screen.getByTestId("history-count").textContent).toBe("4 of the 19 earlier matches in our data. Not career figures.");
    expect(screen.getByText("Indian Premier League 2026 before this match")).toBeTruthy();
    const bat = screen.getByTestId("history-batting").textContent;
    expect(bat).toContain("Runs221");
    expect(bat).toContain("HS105*");
    expect(bat).toContain("Avg73.67");
    expect(bat).toContain("50s/100s1/1");
    expect(screen.getByText("Did not bowl in these matches")).toBeTruthy();
  });

  it("shows bowling, captain/keeper tags and finished-match wording", async () => {
    const bowler = card({
      name: "JR Hazlewood", batting_hand: null, is_captain: true, is_keeper: true, batting: [],
      bowling: [{ innings_no: 1, overs: "4.0", maidens: 1, runs: 37, wickets: 2, economy: "9.25" }],
      before: { label: "IPL", matches: 4, matches_in_data: 19, batting: null,
        bowling: { innings: 4, overs: "16.0", maidens: 0, runs: 165, wickets: 3, economy: "10.31", average: "55.00", best: "1/35" } },
    });
    useMatchStore.setState({ detail: detail(5, { summary: { ...detail(5).summary, status: "completed" } }) });
    render(<PlayerCard matchId="m1" client={client(bowler).client} />);
    open("h");
    await settle();
    expect(screen.getByTestId("match-bowling").textContent).toBe("2/37 (4.0 ov)1 maiden · Econ 9.25");
    expect(screen.getByTestId("this-match").textContent).toContain("Did not bat");
    expect(screen.getByText("Captain")).toBeTruthy();
    expect(screen.getByText("Wicketkeeper")).toBeTruthy();
    expect(screen.getByTestId("player-facts").textContent).toContain("BatsNot in data");
    expect(screen.getByTestId("history-bowling").textContent).toContain("Best1/35");
    expect(screen.getByText("Did not bat in these matches")).toBeTruthy();
  });

  it("shows the profile: full name, role and bowling style", async () => {
    render(<PlayerCard matchId="m1" client={client(card({ full_name: "Virat Kohli", role: "Top-order batter", bowling_style: "Right-arm medium" })).client} />);
    open();
    await settle();
    expect(screen.getByRole("dialog", { name: "Virat Kohli" })).toBeTruthy();
    expect(screen.getByText(/V Kohli on the scorecard/)).toBeTruthy();
    expect(screen.getByTestId("player-facts").textContent).toBe("RoleTop-order batterBatsRight-handedBowlsRight-arm medium");
  });

  it("says when the player is in no earlier match", async () => {
    render(<PlayerCard matchId="m1" client={client(card({ batting_hand: "left", before: { label: "IPL", matches: 0, matches_in_data: 19, batting: null, bowling: null } })).client} />);
    open();
    await settle();
    expect(screen.getByText("Not in any earlier match in our data")).toBeTruthy();
    expect(screen.getByText("LHB")).toBeTruthy();
  });

  it("closes with the button, the backdrop and Escape", async () => {
    render(<PlayerCard matchId="m1" client={client(card()).client} />);
    open();
    await settle();
    expect(document.activeElement?.getAttribute("aria-label")).toBe("Close player card");
    fireEvent.click(screen.getByRole("button", { name: "Close player card" }));
    expect(screen.queryByTestId("player-card")).toBeNull();
    open();
    await settle();
    fireEvent.click(screen.getByTestId("player-card-backdrop"));
    expect(screen.queryByTestId("player-card")).toBeNull();
    open();
    await settle();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByTestId("player-card")).toBeNull();
  });

  it("refreshes as balls are bowled", async () => {
    vi.useFakeTimers();
    let runs = 10;
    const fake = client(() => card({ batting: [{ ...card().batting[0], runs }] }));
    render(<PlayerCard matchId="m1" client={fake.client} />);
    act(() => useMatchStore.getState().receive(snapshot(1)));
    act(() => usePlayerCard.getState().open("k"));
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(screen.getByTestId("match-batting").textContent).toContain("10* (42)");
    runs = 14;
    act(() => useMatchStore.getState().receive(ballMessage(2)));
    await act(async () => { await vi.advanceTimersByTimeAsync(700); });
    expect(fake.getPlayerCard).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId("match-batting").textContent).toContain("14* (42)");
    vi.useRealTimers();
  });

  it("shows API errors", async () => {
    render(<PlayerCard matchId="m1" client={client(new ApiError(404, "player not found in this match")).client} />);
    open();
    await settle();
    expect(screen.getByRole("alert").textContent).toBe("player not found in this match");
    cleanup();
    render(<PlayerCard matchId="m1" client={client(new Error("boom")).client} />);
    await settle();
    expect(screen.getByRole("alert").textContent).toBe("Something went wrong.");
  });

  it("makes initials", () => {
    expect(initials("V Kohli")).toBe("VK");
    expect(initials("M Prasidh Krishna")).toBe("MK");
    expect(initials("Rashid")).toBe("R");
    expect(initials("  ")).toBe("?");
  });
});
