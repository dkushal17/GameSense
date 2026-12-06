import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { CreaseCard, ScoreHeader, ScoreStrip } from "@/features/score-header";
import { initialMatchState, useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

import { GT, RCB, detail, header } from "./fixtures";

afterEach(cleanup);

const chase = header({
  innings_no: 2,
  batting_team: RCB,
  bowling_team: GT,
  runs: 142,
  wickets: 4,
  overs: "16.3",
  current_run_rate: "8.61",
  target: 156,
  runs_needed: 14,
  balls_left: 21,
  required_run_rate: "4.00",
  first_innings: { innings_no: 1, team_id: GT.id, runs: 155, wickets: 8, overs: "20.0", is_complete: true },
  this_over: ["1", "•", "4", "W", "wd", "6", "2nb", "1lb"],
});

describe("ScoreStrip", () => {
  it("shows score, overs and rates for a chase", () => {
    render(<ScoreStrip detail={detail(90, { header: chase })} />);
    expect(screen.getByTestId("score").textContent).toBe("142/4");
    expect(screen.getByTestId("overs").textContent).toBe("(16.3)");
    expect(screen.getByTestId("crr").textContent).toBe("8.61");
    expect(screen.getByTestId("target").textContent).toBe("156");
    expect(screen.getByTestId("rrr").textContent).toBe("4.00");
    expect(screen.getByTestId("first-innings").textContent).toBe("GT 155/8 (20.0)");
  });

  it("hides chase figures in the first innings", () => {
    render(<ScoreStrip detail={detail(10)} />);
    expect(screen.getByTestId("crr").textContent).toBe("7.88");
    expect(screen.queryByTestId("target")).toBeNull();
    expect(screen.queryByTestId("rrr")).toBeNull();
    expect(screen.queryByTestId("first-innings")).toBeNull();
  });

  it("shows both teams before the first ball", () => {
    render(<ScoreStrip detail={detail(0, { header: null })} />);
    expect(screen.getByText(/Gujarat Titans/)).toBeTruthy();
    expect(screen.queryByTestId("score")).toBeNull();
    expect(screen.getByTestId("status-text").textContent).toContain("won the toss");
  });

  it("places the batters, bowler and dew slot above the tab navigation", () => {
    render(
      <ScoreStrip
        detail={detail(90, { header: chase })}
        dewSlot={<div data-testid="dew-slot">Dew guide</div>}
        navigation={<nav data-testid="tabs-nav">Tabs</nav>}
      />,
    );
    const board = screen.getByRole("region", { name: "Match scoreboard" });
    expect(within(board).getAllByTestId("batter")).toHaveLength(2);
    expect(within(board).getByTestId("bowler-figures").textContent).toContain("2.2-0-18-1");
    expect(within(board).getByTestId("dew-slot")).toBeTruthy();
    expect(within(board).getByTestId("tabs-nav")).toBeTruthy();
  });
});

describe("CreaseCard", () => {
  it("states the chase equation", () => {
    render(<CreaseCard header={chase} />);
    expect(screen.getByTestId("chase").textContent).toContain("Need 14 runs from 21 balls");
  });

  it("uses singular words for one run off one ball", () => {
    render(<CreaseCard header={{ ...chase, runs_needed: 1, balls_left: 1 }} />);
    expect(screen.getByTestId("chase").textContent).toContain("Need 1 run from 1 ball");
  });

  it("marks the striker and lists batter figures", () => {
    render(<CreaseCard header={chase} />);
    const rows = screen.getAllByTestId("batter");
    expect(rows).toHaveLength(2);
    expect(rows[0].textContent).toContain("Shubman Gill*");
    expect(within(rows[0]).getByLabelText("on strike")).toBeTruthy();
    expect(rows[1].textContent).not.toContain("*");
    expect(screen.getByTestId("bowler-figures").textContent).toContain("2.2-0-18-1");
    expect(screen.getByTestId("partnership").textContent).toContain("25");
  });

  it("renders a chip per delivery with an accessible tone", () => {
    render(<CreaseCard header={chase} />);
    const chips = within(screen.getByTestId("this-over")).getAllByRole("listitem");
    expect(chips.map((c) => c.textContent)).toEqual(["1", "•", "4", "W", "wd", "6", "2nb", "1lb"]);
    const tones = chips.map((c) => c.querySelector("[data-tone]")?.getAttribute("data-tone"));
    expect(tones).toEqual(["run", "dot", "four", "wicket", "extra", "six", "extra", "extra"]);
    expect(screen.getByLabelText("0 (dot ball)")).toBeTruthy();
  });

  it("handles the gap between a wicket and the next batter", () => {
    render(<CreaseCard header={{ ...chase, batters: [], bowler: null, partnership: null, target: null }} />);
    expect(screen.getByText(/New batters coming in/)).toBeTruthy();
    expect(screen.queryByTestId("chase")).toBeNull();
    expect(screen.queryByTestId("bowler-figures")).toBeNull();
  });
});

describe("ScoreHeader (store-connected)", () => {
  beforeEach(() => useMatchStore.setState(initialMatchState));

  it("shows a skeleton until the snapshot arrives", () => {
    render(<ScoreHeader />);
    expect(screen.getByLabelText("Loading match")).toBeTruthy();
  });

  it("renders the live header from the store", () => {
    useMatchStore.setState({ detail: detail(5) });
    render(<ScoreHeader />);
    expect(screen.getByTestId("score").textContent).toBe("42/1");
  });

  it("invites the user to start the replay before the first ball", () => {
    useMatchStore.setState({ detail: detail(0, { header: null }) });
    render(<ScoreHeader />);
    expect(screen.getByText(/hasn.t started yet/)).toBeTruthy();
  });
});

describe("Player Card triggers (B10)", () => {
  it("opens the batters' and bowler's cards from the header", async () => {
    const { fireEvent } = await import("@testing-library/react");
    render(<CreaseCard header={chase} />);
    fireEvent.click(screen.getByRole("button", { name: "Player card: JC Buttler" }));
    expect(usePlayerCard.getState().playerId).toBe("p2");
    fireEvent.click(screen.getByRole("button", { name: "Player card: B Kumar" }));
    expect(usePlayerCard.getState().playerId).toBe("b1");
    usePlayerCard.getState().close();
  });
});
