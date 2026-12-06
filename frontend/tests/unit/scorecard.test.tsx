import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import type { InningsScorecard, Partnership } from "@/entities";
import { PartnershipBar, Partnerships } from "@/features/partnerships";
import { InningsScorecardView, Scorecard } from "@/features/scorecard";
import { initialMatchState, pickInnings, useMatchStore } from "@/stores/matchStore";
import { usePlayerCard } from "@/stores/playerCardStore";

import { GT, RCB } from "./fixtures";

afterEach(cleanup);

const partnership = (n: number, a: number, b: number, unbroken = false): Partnership => ({
  wicket_number: n,
  runs: a + b + 1,
  balls: 20,
  run_rate: "9.00",
  extras: 1,
  batter_a: { id: "a", name: "Gill", runs: a, balls: 10, share_pct: a + b ? (a / (a + b)) * 100 : 50 },
  batter_b: { id: "b", name: "Buttler", runs: b, balls: 10, share_pct: a + b ? (b / (a + b)) * 100 : 50 },
  is_unbroken: unbroken,
});

function innings(no: number, overrides: Partial<InningsScorecard> = {}): InningsScorecard {
  return {
    innings_no: no,
    batting_team: no === 1 ? GT : RCB,
    bowling_team: no === 1 ? RCB : GT,
    runs: 155,
    wickets: 8,
    overs: "20.0",
    run_rate: "7.75",
    batting: [
      { id: "a", name: "Shubman Gill", dismissal: "c Kohli b Hazlewood", is_out: true, runs: 45, balls: 30, fours: 5, sixes: 1, strike_rate: "150.00" },
      { id: "b", name: "JC Buttler", dismissal: "not out", is_out: false, runs: 12, balls: 0, fours: 0, sixes: 0, strike_rate: "-" },
    ],
    yet_to_bat: ["Rashid Khan", "K Rabada"],
    bowling: [
      { id: "h", name: "JR Hazlewood", overs: "4.0", maidens: 1, runs: 24, wickets: 2, economy: "6.00", dots: 12, wides: 1, noballs: 0 },
    ],
    extras: { byes: 1, legbyes: 4, wides: 7, noballs: 1, penalty: 0, total: 13 },
    fall_of_wickets: [{ wicket_number: 1, runs: 23, name: "Shubman Gill", overs: "3.4" }],
    partnerships: [partnership(1, 15, 5), partnership(2, 30, 30, true)],
    ...overrides,
  };
}

describe("InningsScorecardView", () => {
  it("has every batting and bowling column", () => {
    render(<InningsScorecardView innings={innings(1)} />);
    const batting = screen.getByRole("table", { name: "Batting" });
    expect(within(batting).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
      "Batter", "R", "B", "4s", "6s", "SR",
    ]);
    const bowling = screen.getByRole("table", { name: "Bowling" });
    expect(within(bowling).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
      "Bowler", "O", "M", "R", "W", "Econ", "Dots", "Wd", "Nb",
    ]);
  });

  it("renders batting, bowling, extras, total, fall of wickets and yet to bat", () => {
    render(<InningsScorecardView innings={innings(1)} />);
    const [gill, buttler] = screen.getAllByTestId("batting-row");
    expect(within(gill).getAllByRole("cell").map((c) => c.textContent)).toEqual([
      "Shubman Gillc Kohli b Hazlewood", "45", "30", "5", "1", "150.00",
    ]);
    expect(buttler.textContent).toContain("not out");
    expect(within(screen.getByTestId("bowling-row")).getAllByRole("cell").map((c) => c.textContent)).toEqual([
      "JR Hazlewood", "4.0", "1", "24", "2", "6.00", "12", "1", "0",
    ]);
    expect(screen.getByTestId("extras").textContent).toContain("13 (b 1, lb 4, w 7, nb 1, p 0)");
    expect(screen.getByTestId("total").textContent).toContain("155/8 (20.0 ov, RR 7.75)");
    expect(screen.getByTestId("fall-of-wickets").textContent).toContain("23-1 (Shubman Gill, 3.4 ov)");
    expect(screen.getByTestId("yet-to-bat").textContent).toBe("Yet to bat: Rashid Khan, K Rabada");
  });

  it("omits empty sections", () => {
    render(<InningsScorecardView innings={innings(1, { yet_to_bat: [], fall_of_wickets: [] })} />);
    expect(screen.queryByTestId("yet-to-bat")).toBeNull();
    expect(screen.queryByTestId("fall-of-wickets")).toBeNull();
  });
});

describe("PartnershipBar", () => {
  it("splits the bar by each batter's share and scales to the longest stand", () => {
    render(<ol><PartnershipBar p={partnership(1, 15, 5)} longest={42} /></ol>);
    expect(screen.getByTestId("share-a").style.width).toBe("75%");
    expect(screen.getByTestId("share-b").style.width).toBe("25%");
    const bar = screen.getByRole("img");
    expect(bar.style.width).toBe(`${(21 / 42) * 100}%`);
    expect(bar.getAttribute("aria-label")).toBe("Gill 15 runs, Buttler 5 runs");
  });

  it("keeps tiny partnerships visible and marks unbroken stands", () => {
    render(<ol><PartnershipBar p={partnership(3, 0, 0, true)} longest={100} /></ol>);
    expect(screen.getByRole("img").style.width).toBe("6%");
    expect(screen.getByTestId("share-a").style.width).toBe("50%");
    expect(screen.getByText("*unbroken")).toBeTruthy();
    expect(screen.getByText(/3rd wicket/)).toBeTruthy();
  });
});

describe("store-connected scorecard", () => {
  beforeEach(() => useMatchStore.setState(initialMatchState));

  it("picks the selected innings or the latest", () => {
    const list = [innings(1), innings(2)];
    expect(pickInnings(list, null)?.innings_no).toBe(2);
    expect(pickInnings(list, 1)?.innings_no).toBe(1);
    expect(pickInnings(list, 7)?.innings_no).toBe(2);
    expect(pickInnings([], null)).toBeNull();
  });

  it("switches innings with the segmented control", () => {
    useMatchStore.setState({
      scorecard: { match_id: "m1", last_seq: 9, innings: [innings(1), innings(2, { runs: 161, wickets: 5, overs: "18.0" })] },
    });
    render(
      <>
        <Scorecard />
        <Partnerships />
      </>,
    );
    expect(screen.getByRole("tab", { selected: true }).textContent).toContain("161/5 (18.0)");
    fireEvent.click(screen.getByRole("tab", { name: /Gujarat Titans/ }));
    expect(useMatchStore.getState().selectedInnings).toBe(1);
    expect(screen.getByText("Gujarat Titans batting")).toBeTruthy();
    expect(screen.getAllByTestId("partnership")).toHaveLength(2);
  });

  it("shows loading and empty states", () => {
    const { unmount } = render(<Scorecard />);
    expect(document.querySelector("[aria-busy='true']")).toBeTruthy();
    unmount();
    useMatchStore.setState({ scorecard: { match_id: "m1", last_seq: 0, innings: [] } });
    render(<><Scorecard /><Partnerships /></>);
    expect(screen.getByText("No scorecard yet")).toBeTruthy();
    expect(screen.queryByTestId("partnership")).toBeNull();
  });
});

describe("Player Card triggers (B10)", () => {
  afterEach(cleanup);
  it("opens a batter's and a bowler's card from the scorecard", () => {
    render(<InningsScorecardView innings={innings(1)} />);
    fireEvent.click(screen.getByRole("button", { name: "Player card: JC Buttler" }));
    expect(usePlayerCard.getState().playerId).toBe("b");
    fireEvent.click(screen.getByRole("button", { name: "Player card: JR Hazlewood" }));
    expect(usePlayerCard.getState().playerId).toBe("h");
    usePlayerCard.getState().close();
  });
});
